"""Eén bronidentiteit en ankerbasis voor API en agent; geen modelbeslissingen.

De importer levert eigen tekst per node. Nummers/labels worden bewust niet in die
tekst geplakt: offsets zijn Unicode-codepoints binnen het exacte tekstliteral.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from typing import Any, Callable

# Herexport: api en graph-qa importeren deze uit `bronmodel` zelf.
from .corpus import CorpusMap as CorpusMap, CorpusSegment as CorpusSegment, Span as Span, SpanFout as SpanFout
from .taal import BRON_IRI

RELATIES = ("heeftHoofdstuk", "heeftTiteldeel", "heeftAfdeling", "heeftParagraaf",
            "heeftArtikel", "heeftLid", "heeftOnderdeel", "heeftDivisie", "heeftBijlage")
TYPEN = ("Regeling", "Hoofdstuk", "Titeldeel", "Afdeling", "Paragraaf", "Artikel",
         "Lid", "Onderdeel", "Divisie", "Bijlage")
PAD = "(" + "|".join("bwb:" + r for r in RELATIES) + ")"
_BWB = re.compile(r"^BWB[RV]\d+$")
_IRI = BRON_IRI  # alleen met fullmatch gebruikt


class BronFout(ValueError):
    """Een bron ontbreekt, is dubbelzinnig of heeft geen consistente boom."""


class BronKeuze(BronFout):
    """De vraag wijst niet één bronnode aan, maar de graaf kent wel de opties.

    Een dubbelzinnig artikelnummer of een lid dat niet bestaat is geen doodlopende fout: de jurist
    kiest uit `opties` (zie `_optie`), allemaal nodes uit de brongraaf. `ouder` is het label van de
    bepaling waaronder ze hangen, leeg als ze nergens onder samenkomen. Wie alleen `BronFout` kent,
    ziet de oude fout.
    """

    def __init__(self, melding: str, opties: list[dict], ouder: str = ""):
        super().__init__(melding)
        self.opties, self.ouder = opties, ouder


# Het niveau waarop de jurist kiest: onder een artikel de leden, onder een divisie (een beleidsregel
# als Leidraad 9) de subbepalingen 9.1, 9.2 … Dieper (onderdelen a, 1°) gaat mee binnen de keuze.
_KIESBAAR = {"Artikel": {"Lid"}, "Divisie": {"Divisie", "Artikel"}}
_FRAGMENT = 160


def _optie(by_id: dict[str, dict], node: dict, ordered: list[dict], *, met_pad: bool = False) -> dict:
    """Een keuze-optie: de node met artikel/lid zoals de agent ze als doel kent en het begin van
    de eerste eigen tekst in de subtree, letterlijk (de weergave kort hem zelf in)."""
    keten, iri = [], node["bron_iri"]
    while iri:
        keten.append(by_id[iri])
        iri = by_id[iri]["parent_iri"]
    artikel = next((n["nummer"] for n in keten if n["type"] in {"Artikel", "Divisie"}), "")
    lid = next((n["nummer"] for n in keten if n["type"] == "Lid"), "")
    tekst = next((n["tekst"] for n in subtree(ordered, node["bron_iri"]) if n["tekst"].strip()), "")
    label = node["label"]
    if met_pad:
        # Bij twee keer "artikel 1" zegt het label alleen niets; het pad (hoofdstuk, bijlage) wel.
        label = ", ".join(n["label"] for n in reversed(keten) if n["type"] != "Regeling")
    return {"bron_iri": node["bron_iri"], "type": node["type"], "nummer": node["nummer"],
            "label": label, "artikel": artikel, "lid": lid, "fragment": tekst.strip()[:_FRAGMENT]}


def _kiesbare_kinderen(ordered: list[dict], node: dict) -> list[dict]:
    soorten = _KIESBAAR.get(node["type"], set())
    return [n for n in ordered if n["parent_iri"] == node["bron_iri"] and n["type"] in soorten]


def gedeelde_bepaling(nodes: list[dict], iris: list[str]) -> dict:
    """De ene bepaling waaronder alle `iris` als kiesbare onderdelen hangen – of een `BronFout`.

    Een reeks annoteert leden (of subbepalingen) van één artikel; meer artikelen samen is een
    werkgebied, en dat is een andere functie. Dezelfde regel als de keuzekaart: alleen wat
    `onderdelen_om_te_kiezen` zou aanbieden, en elk hooguit één keer.
    """
    by_id = {n["bron_iri"]: n for n in nodes}
    if len(set(iris)) != len(iris):
        raise BronFout("Een onderdeel staat dubbel in de reeks")
    onbekend = [i for i in iris if i not in by_id]
    if onbekend:
        raise BronFout("Een onderdeel van de reeks bestaat niet in de bron")
    ouders = {by_id[i]["parent_iri"] for i in iris}
    ouder = by_id.get(next(iter(ouders))) if len(ouders) == 1 else None
    if ouder is None or any(by_id[i]["type"] not in _KIESBAAR.get(ouder["type"], set()) for i in iris):
        raise BronFout("Een reeks gaat over de leden of subbepalingen van één artikel")
    return ouder


_BEPALING = {"Artikel", "Divisie"}


def annotatie_eenheden(nodes: list[dict], bron_iri: str, *, onderliggend: bool = True) -> list[str]:
    """De bronnodes waarin het werk onder `bron_iri` uiteenvalt, in documentvolgorde.

    Dezelfde regel als de keuzekaart: een artikel (of divisie) met meer dan één kiesbaar onderdeel
    gaat per lid (of subbepaling), anders is hij zelf de eenheid; een lid of onderdeel blijft zichzelf.
    Een structuurdeel (regeling, hoofdstuk, afdeling …) levert met `onderliggend` de bepalingen die er
    direct onder vallen, zonder `onderliggend` alleen zichzelf – en dan alleen als het eigen tekst heeft.
    """
    by_id = {n["bron_iri"]: n for n in nodes}
    if bron_iri not in by_id:
        raise BronFout("De gevraagde bronnode bestaat niet")

    def uitgesplitst(node: dict) -> list[str]:
        kinderen = _kiesbare_kinderen(nodes, node)
        return [k["bron_iri"] for k in kinderen] if len(kinderen) > 1 else [node["bron_iri"]]

    node = by_id[bron_iri]
    if node["type"] in _BEPALING:
        return uitgesplitst(node)
    if node["type"] in {"Lid", "Onderdeel"}:
        return [bron_iri]
    if not onderliggend:
        return [bron_iri] if (node.get("tekst") or "").strip() else []
    uit: list[str] = []
    for n in subtree(nodes, bron_iri):
        ouder = by_id.get(n.get("parent_iri") or "")
        if n["type"] in _BEPALING and not (ouder and ouder["type"] in _BEPALING):
            uit.extend(uitgesplitst(n))
    return uit


def onderdelen_om_te_kiezen(snapshot: dict) -> list[dict]:
    """De leden of subbepalingen waartussen de jurist kiest vóór er geannoteerd wordt.

    Leeg als het doel al één werkeenheid is: een lid, een onderdeel, een artikel zonder leden of
    met één lid. Eén laag per bronnode is ook de eenheid van werk – een heel artikel in één
    analyse is groot en laat de jurist niet kiezen wat de werkvoorraad in gaat.
    """
    ordered = snapshot["nodes"]
    by_id = {n["bron_iri"]: n for n in ordered}
    doel = by_id.get(snapshot["doel"]["bron_iri"])
    kinderen = _kiesbare_kinderen(ordered, doel) if doel else []
    return [_optie(by_id, n, ordered) for n in kinderen] if len(kinderen) > 1 else []


def tekst_hash(tekst: str) -> str:
    return hashlib.sha256(tekst.encode("utf-8")).hexdigest()


def bron_query(bwb_id: str, *, limit: int | None = None, offset: int = 0) -> str:
    if not _BWB.fullmatch(bwb_id):
        raise BronFout("Ongeldig BWB-id")
    types = " ".join("bwb:" + t for t in TYPEN)
    query = f'''PREFIX bwb: <urn:bwb-ns:>
SELECT DISTINCT ?node ?type ?parent ?nummer ?label ?titel ?tekst ?vorige ?jci ?url ?bron_url ?toestand ?citeertitel ?vindplaats ?bepaling ?status ?volgnummer WHERE {{
 GRAPH <urn:bwb:graph:{bwb_id}> {{
  VALUES ?type {{ {types} }}
  ?node a ?type .
  OPTIONAL {{ ?parent {PAD} ?node }}
  OPTIONAL {{ ?node bwb:nummer ?nummer }}
  OPTIONAL {{ ?node bwb:label ?label }}
  OPTIONAL {{ ?node bwb:titel ?titel }}
  OPTIONAL {{ ?node bwb:tekst ?tekst }}
  OPTIONAL {{ ?node bwb:volgtOp ?vorige }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{ ?node <http://www.w3.org/2002/07/owl#sameAs> ?url }}
  OPTIONAL {{ ?node bwb:bronUrl ?bron_url }}
  OPTIONAL {{ ?node bwb:vindplaats ?vindplaats }}
  OPTIONAL {{ ?node bwb:inBepaling ?bepaling }}
  OPTIONAL {{ ?node bwb:status ?status }}
  OPTIONAL {{ ?node bwb:volgnummer ?volgnummer }}
  OPTIONAL {{ <urn:bwb:{bwb_id}> bwb:toestandUrl ?toestand }}
  OPTIONAL {{ <urn:bwb:{bwb_id}> bwb:citeertitel ?citeertitel }}
 }}
}} ORDER BY ?node'''
    if limit is not None:
        if not 1 <= limit <= 100 or offset < 0:
            raise BronFout("Ongeldige bronpagina")
        query += f" LIMIT {int(limit)} OFFSET {int(offset)}"
    return query


def parse_rows(result: Any) -> list[dict[str, str]]:
    """GraphDB JSON en de SPARQL-TSV uit de bestaande MCP-poort."""
    if isinstance(result, str):
        try:
            decoded = json.loads(result)
            result = decoded
        except json.JSONDecodeError:
            pass
    if isinstance(result, dict):
        if "results" not in result:
            raise BronFout("Geen SPARQL SELECT-resultaat")
        return [{k: v.get("value", "") for k, v in row.items()}
                for row in result["results"].get("bindings", [])]
    if isinstance(result, list):
        return result
    if not isinstance(result, str):
        raise BronFout("Onbekend bronresultaat")
    lines = result.splitlines()
    if not lines or not lines[0].startswith("?"):
        raise BronFout("Ongeldig SPARQL-TSV-resultaat")
    keys = [k.lstrip("?") for k in lines[0].split("\t")]

    def decode(term: str) -> str:
        if term.startswith("<") and term.endswith(">"):
            return term[1:-1]
        if term.startswith('"'):
            try:
                return json.JSONDecoder().raw_decode(term)[0]
            except ValueError as exc:
                raise BronFout("Ongeldig tekstliteral") from exc
        return term
    rijen = []
    for line in lines[1:]:
        if not line.strip():
            continue
        velden = line.split("\t")
        # Te weinig velden: de lege staart van een rij (ongebonden variabelen achteraan) valt weg als de transport de
        # uitvoer bijsnijdt, zoals de MCP-poort bij de laatste rij doet. Tabs scheiden de velden, dus wat ontbreekt
        # zit altijd achteraan en is leeg. Te veel velden is geen SPARQL-TSV: zip zou ze stil laten vallen.
        if len(velden) > len(keys):
            raise BronFout("Ongeldige SPARQL-TSV-rij: het aantal velden past niet bij de kop")
        velden += [""] * (len(keys) - len(velden))
        rijen.append({k: decode(v) for k, v in zip(keys, velden, strict=True)})
    return rijen


#: Rangtelwoorden als nummer ("Titeldeel Eerste" in Rv): op hun getal sorteren, niet op het alfabet.
_RANGTELWOORD = {w: i for i, w in enumerate(
    "eerste tweede derde vierde vijfde zesde zevende achtste negende tiende elfde twaalfde dertiende veertiende "
    "vijftiende zestiende zeventiende achttiende negentiende twintigste".split(), start=1)}
#: Een Romeins nummer met een toevoeging: "VIIIA", "IVbis", "IIb", "IAa". De toevoeging is kort, zodat een woord als
#: "Derde" geen D met staart wordt.
_ROMEINS = re.compile(r"([IVXLCDM]+)([A-Z]|[A-Z]?[a-z]{1,2}|bis|ter|quater)?")


def _romeins(waarde: str) -> int:
    roman = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total, previous = 0, 0
    for character in reversed(waarde):
        number = roman[character]
        total += -number if number < previous else number
        previous = max(previous, number)
    return total


def _delen(waarde: str) -> tuple:
    return tuple((0, int(x)) if x.isdigit() else (1, x.casefold())
                 for x in re.findall(r"\d+|\D+", waarde))


def _sort(waarde: str) -> tuple:
    """Sorteersleutel van een nummer. Structuurdelen hebben geen `volgtOp`, dus hun volgorde komt alleen hieruit:
    "IV" < "IVA" < "IVbis" < "V", en "Tweede" < "Tiende" < "Tiende A"."""
    woorden = waarde.split(maxsplit=1)
    if woorden and woorden[0].casefold() in _RANGTELWOORD:
        return ((0, _RANGTELWOORD[woorden[0].casefold()]),) + _delen(woorden[1] if len(woorden) > 1 else "")
    if match := _ROMEINS.fullmatch(waarde):
        return ((0, _romeins(match[1])),) + _delen(match[2] or "")
    return _delen(waarde)


def subtree(nodes: list[dict], bron_iri: str) -> list[dict]:
    by_id = {n["bron_iri"]: n for n in nodes}
    if bron_iri not in by_id:
        raise BronFout("De gevraagde bronnode bestaat niet")
    selected = {bron_iri}
    # Canonieke nodes zijn pre-order, maar deze functie accepteert ook test/inputlijsten.
    while True:
        newer = selected | {n["bron_iri"] for n in nodes if n.get("parent_iri") in selected}
        if newer == selected:
            break
        selected = newer
    return [n for n in nodes if n["bron_iri"] in selected]


def eigenaar(nodes: list[dict], iris: list[str]) -> str:
    """Diepste gezamenlijke bestaande ouder; geen verzonnen lid- of artikelnode."""
    by_id = {n["bron_iri"]: n for n in nodes}
    if not iris or any(i not in by_id for i in iris):
        raise BronFout("Anker heeft geen bekende bronnode")
    paths = []
    for iri in iris:
        path = []
        while iri:
            if iri in path or iri not in by_id:
                raise BronFout("Bronboom is onvolledig of cyclisch")
            path.append(iri)
            iri = by_id[iri].get("parent_iri", "")
        paths.append(path)
    for iri in paths[0]:
        if all(iri in p for p in paths[1:]):
            return iri
    raise BronFout("Ankers horen niet bij dezelfde bronboom")


def anker_actueel(anker: dict, nodes: dict[str, dict]) -> bool:
    """Staat dit anker nog op de tekst van nu? De bronnode bestaat nog, zijn tekst is dezelfde, en de passage staat
    er op de plek van het anker. Een verdwenen node is dus verouderd, niet actueel."""
    node = nodes.get(anker["bron_iri"])
    return (node is not None and node.get("bron_hash") == anker["bron_hash"]
            and node.get("tekst", "")[anker["start"]:anker["eind"]] == anker["tekst"])


def element_actueel(element: dict, nodes: dict[str, dict]) -> bool:
    """Een element is actueel zolang het niet als verouderd is vastgelegd en al zijn ankers actueel zijn."""
    return not element.get("verouderd") and all(anker_actueel(a, nodes) for a in element.get("ankers") or [])


def valideer_ankers(snapshot: dict, ankers: list[dict]) -> str:
    nodes = {n["bron_iri"]: n for n in snapshot["nodes"]}
    if not ankers:
        raise BronFout("Een annotatie vereist minimaal één bronanker")
    last = None
    for a in ankers:
        node = nodes.get(a.get("bron_iri"))
        if node is None:
            raise BronFout("Ankerbron bestaat niet in deze snapshot")
        start, eind = a.get("start"), a.get("eind")
        if type(start) is not int or type(eind) is not int or not 0 <= start < eind <= len(node["tekst"]):
            raise BronFout("Ongeldige lokale ankerposities")
        if a.get("bron_hash") != node["bron_hash"] or a.get("tekst") != node["tekst"][start:eind]:
            raise BronFout("Anker komt niet overeen met de letterlijke bron")
        if a.get("snapshot_id", snapshot["snapshot_id"]) != snapshot["snapshot_id"]:
            raise BronFout("Ankers combineren verschillende snapshots")
        key = (node["volgorde"], start, eind)
        if last and (key < last or (key[0] == last[0] and start < last[2])):
            raise BronFout("Ankers staan niet in bronvolgorde of overlappen")
        last = key
    return eigenaar(snapshot["nodes"], [a["bron_iri"] for a in ankers])


def _kies_lid(nodes: dict[str, dict], ordered: list[dict], children: dict[str, list[dict]],
              bepaling: dict, lid: str, titel: str) -> str:
    """Het lid onder `bepaling`; nooit stil het hele artikel.

    Een beleidsregel kent geen leden: "artikel 9 lid 1" van de Leidraad is subbepaling 9.1. Die
    vertaling is deterministisch en alleen als 9.1 echt bestaat. Een lid dat niet bestaat levert de
    leden die er wél zijn als keuze op.
    """
    leden = [n for n in children[bepaling["bron_iri"]] if n["type"] == "Lid"]
    if not leden and bepaling["type"] == "Divisie":
        sub = [n for n in children[bepaling["bron_iri"]] if n["type"] in {"Divisie", "Artikel"}
               and n["nummer"].strip() == f"{bepaling['nummer'].strip()}.{lid.strip()}"]
        if len(sub) == 1:
            return sub[0]["bron_iri"]
    gevonden = [n for n in leden if n["nummer"].strip().lstrip("0") == lid.strip().lstrip("0")]
    if len(gevonden) == 1:
        return gevonden[0]["bron_iri"]
    opties = _kiesbare_kinderen(ordered, bepaling)
    if opties and len(gevonden) == 0:
        wat = "leden" if opties[0]["type"] == "Lid" else "onderdelen"
        raise BronKeuze(f"Het gevraagde lid {lid} bestaat niet; {bepaling['label']} heeft {len(opties)} {wat}",
                        [_optie(nodes, n, ordered) for n in opties], ouder=f"{titel} – {bepaling['label']}")
    raise BronFout("Het gevraagde lid bestaat niet of is dubbelzinnig")


def _kaal(n: dict) -> bool:
    """De importer schrijft bij een structuurdeel alleen het woord als label ("Hoofdstuk", "Afdeling");
    het nummer en het opschrift staan apart. Een artikel draagt zijn nummer al ("Artikel 22bis.5")."""
    return bool(n["nummer"]) and n["label"] == n["type"]


def _kop(n: dict) -> str:
    """Het leesbare label van een node in de detailkop: "Hoofdstuk V" in plaats van "Hoofdstuk". Alleen
    voor de kop; de nodes zelf (en daarmee de snapshot-id) blijven ongewijzigd."""
    return f"{n['label']} {n['nummer']}" if _kaal(n) else n["label"]


# Velden die de importer als naam bij een node schrijft (`bwb:vindplaats`, `bwb:inBepaling`). Ze staan op
# de node, maar tellen niet mee in de snapshot-id.
# Wat een node draagt zonder dat het zijn identiteit is. De bron schrijft de status op artikel en divisie, en een
# wijziging ervan (een artikel treedt in werking) verandert de tekst niet.
# Het opschrift (`bwb:titel`, "Definities") hoort hier ook: het kwam er pas later bij, en een node die het krijgt mag zijn
# snapshot niet veranderen (L-2-6). De keten leest het als kop van de ouder.
# De vindplaats-URL (`bwb:bronUrl`, het anker op de toestandspagina) hoort hier ook: bij een node zonder jci (een
# Leidraad-divisie) is dat de enige weg naar de wettekst, en ze kwam er pas later bij (regels herleidbaar, 20 nov 2026).
# Het volgnummer (`bwb:volgnummer`, de plek van een node in het document) hoort hier ook: het legt alleen de volgorde vast,
# en die telt via `volgorde` al mee in de snapshot-id. Zo krijgt alleen een regeling waarvan de volgorde echt verandert een
# nieuwe snapshot.
PLEK = ("vindplaats", "bepaling", "status", "titel", "bron_url", "volgnummer")

#: `bwb:status` van een bepaling die al in de regeling staat maar nog niet geldt. `vervallen` hoeft geen eigen stand:
#: daar zegt de tekst het zelf.
NOG_NIET = "nogniet"


def _vast(n: dict) -> dict:
    return {k: v for k, v in n.items() if k not in PLEK}


def _lees_nodes(rows: list[dict], bwb_id: str) -> tuple[dict[str, dict], set[str]]:
    """De nodes uit de SPARQL-rijen, ontdubbeld op IRI, met de bronstanden die ze noemen."""
    nodes: dict[str, dict] = {}
    toestanden = set()
    for row in rows:
        iri, kind = row.get("node", ""), row.get("type", "").removeprefix("urn:bwb-ns:")
        if kind not in TYPEN or not _IRI.fullmatch(iri) or _IRI.fullmatch(iri).group(1) != bwb_id:
            raise BronFout("Onbekende of bronvreemde node")
        item = {"bron_iri": iri, "parent_iri": row.get("parent", ""), "type": kind,
                "nummer": row.get("nummer", ""),
                # Een artikel zonder eigen label heet naar zijn nummer, niet naar zijn opschrift (`bwb:titel`): dat
                # opschrift kwam er pas later bij, en de naam van een node hoort bij zijn identiteit.
                "label": row.get("label") or (row.get("titel") if kind != "Artikel" else "")
                or f"{kind} {row.get('nummer', '')}".strip(), "tekst": row.get("tekst", ""),
                "bwb_id": bwb_id, "vorige": row.get("vorige", ""), "url": row.get("url", ""),
                "jci": row.get("jci", "")}
        item["bron_hash"] = tekst_hash(item["tekst"])
        plek = {k: row.get(k, "") for k in PLEK}
        if iri in nodes:
            if _vast(nodes[iri]) != item:
                raise BronFout(f"Dubbelzinnige bronnode: {iri}")
            continue
        nodes[iri] = {**item, **plek}
        if row.get("toestand"):
            toestanden.add(row["toestand"])
    if not nodes or f"urn:bwb:{bwb_id}" not in nodes:
        raise BronFout("Regeling niet gevonden in de brongraaf")
    if len(toestanden) > 1:
        raise BronFout("Meerdere bronstanden in één regeling")
    return nodes, toestanden


def _volgorde(n: dict) -> tuple:
    """Sorteersleutel van broers en zussen; `volgtOp` beslist daarna binnen een soort.

    Een bronnode draagt zijn plek in het document (`bwb:volgnummer`). Zijn nummer zegt die niet: in de AWR staat
    hoofdstuk IVbis vóór IVA, de Wet LB heeft een hoofdstuk IIC (Romeins gelezen 98), de Faillissementswet een afdeling A
    tussen Vijfde en Zesde, BW Boek 6 een onderdeel "aa." na "z.", en een opsomming met streepjes of zonder nummer viel
    terug op de IRI, waar `Onderdeel_10` vóór `Onderdeel_2` staat. Zonder volgnummer (een graaf van vóór deze regel)
    blijft het de sortering op nummer.
    """
    volg = n.get("volgnummer") or ""
    plek = (0, int(volg)) if volg.isdigit() else (1, 0)
    return (n["type"] == "Bijlage", plek, _sort(n["nummer"]), n["bron_iri"])


def _orden(nodes: dict[str, dict]) -> tuple[list[dict], dict[str, list[dict]]]:
    """De nodes in bronvolgorde (diepte eerst, per ouder langs `volgtOp`), met `volgorde` en de geërfde status."""
    children: dict[str, list[dict]] = defaultdict(list)
    for n in nodes.values():
        if n["parent_iri"] and n["parent_iri"] not in nodes:
            raise BronFout("Ontbrekende ouder in de bronboom")
        children[n["parent_iri"]].append(n)
    ordered, visited = [], set()

    def visit(parent: str, depth: int = 0):
        if depth > 100:
            raise BronFout("Bronboom is te diep")
        # `volgtOp` ketent per soort, dus tussen soorten beslist deze sortering. Een bijlage staat in de bron altijd ná
        # de tekst van de regeling; zonder die regel kwam bijlage 1 tussen hoofdstuk 1 en 2 (D5, GR-08).
        remaining = sorted(children[parent], key=_volgorde)
        sibling_ids = {n["bron_iri"] for n in remaining}
        done = set()
        while remaining:
            ready = next((n for n in remaining if n["vorige"] not in sibling_ids or n["vorige"] in done), None)
            if ready is None or ready["bron_iri"] in visited:
                raise BronFout("Cyclische bronvolgorde")
            remaining.remove(ready)
            visited.add(ready["bron_iri"])
            done.add(ready["bron_iri"])
            ready["volgorde"] = len(ordered)
            ordered.append(ready)
            visit(ready["bron_iri"], depth + 1)
    visit("")
    if len(visited) != len(nodes):
        raise BronFout("Niet alle nodes zijn verbonden")
    for n in ordered:  # de ouder staat eerder in de lijst: een lid erft van zijn artikel, een onderdeel van zijn lid
        if not n["status"] and n["parent_iri"]:
            n["status"] = nodes[n["parent_iri"]]["status"]
    return ordered, children


def _kies_bron(nodes: dict[str, dict], ordered: list[dict], children: dict[str, list[dict]], *, bwb_id: str,
               artikel: str, lid: str, titel: str) -> str:
    """De bronnode bij een artikel (en lid), of de regeling zelf als er niets gevraagd is."""
    if not artikel:
        if lid:
            raise BronFout("Een lid vereist een artikel")
        return f"urn:bwb:{bwb_id}"
    candidates = [n for n in ordered if n["type"] in {"Artikel", "Divisie"}
                  and n["nummer"].strip() == artikel.strip()]
    if len(candidates) > 1:
        raise BronKeuze(f"Artikel {artikel} komt {len(candidates)} keer voor in {titel}",
                        [_optie(nodes, n, ordered, met_pad=True) for n in candidates])
    if not candidates:
        raise BronFout("Bepaling niet gevonden of dubbelzinnig; kies een bronnode")
    bron_iri = candidates[0]["bron_iri"]
    if lid:
        bron_iri = _kies_lid(nodes, ordered, children, nodes[bron_iri], lid, titel)
    return bron_iri


def _doel_label(rows: list[dict], titel: str, path: list[dict], target: dict, bron_iri: str) -> str:
    """Detailkop: wet + concrete vindplaats, niet alleen "Lid 1". Bronlabels zelf blijven los van de tekst waar de
    ankers tegen worden gecontroleerd."""
    begin = next((i for i, n in enumerate(path) if n["type"] in {"Artikel", "Divisie"}), 0)
    label = titel + (" – " + ", ".join(_kop(n) for n in path[begin:]) if path else "")
    # Een structuurdeel als doel draagt zijn opschrift: "Hoofdstuk V – Invorderingsrente".
    if path and _kaal(target) and (opschrift := next((r.get("titel") for r in rows
                                                     if r.get("node") == bron_iri and r.get("titel")), "")):
        label += f" – {opschrift}"
    return label


def bouw_snapshot(rows: list[dict], *, bron_iri: str = "", bwb_id: str,
                  artikel: str = "", lid: str = "") -> dict:
    nodes, toestanden = _lees_nodes(rows, bwb_id)
    ordered, children = _orden(nodes)
    titel = next((r["citeertitel"] for r in rows if r.get("citeertitel")), bwb_id)
    if not bron_iri:
        bron_iri = _kies_bron(nodes, ordered, children, bwb_id=bwb_id, artikel=artikel, lid=lid, titel=titel)
    chosen = subtree(ordered, bron_iri)
    target = nodes[bron_iri]
    parents = []
    parent = target["parent_iri"]
    while parent:
        parents.append(nodes[parent])
        parent = nodes[parent]["parent_iri"]
    article = next((n["nummer"] for n in [target, *parents] if n["type"] in {"Artikel", "Divisie"}), "")
    lidnummer = next((n["nummer"] for n in [target, *parents] if n["type"] == "Lid"), "")
    # De plek (vindplaats, inBepaling) is leesbare naam, geen bronidentiteit: buiten de hash, zodat een
    # herimport die alleen namen toevoegt de snapshot van bestaande lagen niet verandert.
    canonical = json.dumps({"nodes": [_vast(n) for n in ordered], "toestand": sorted(toestanden)}, ensure_ascii=False,
                           sort_keys=True, separators=(",", ":"))
    path = [n for n in [*reversed(parents), target] if n["type"] != "Regeling"]
    label = _doel_label(rows, titel, path, target, bron_iri)
    return {"schema_versie": 2, "snapshot_id": tekst_hash(canonical),
            "doel": {**target, "artikel": article, "lid": lidnummer, "label": label,
                     "citeertitel": titel, "bronpad": [n["bron_iri"] for n in path]},
            "nodes": ordered, "segmenten": [n for n in chosen if n["tekst"].strip()],
            "voorouders": list(reversed(parents)), "toestand": next(iter(toestanden), "")}


def resolve(graph_query: Callable[[str], Any], *, bron_iri: str = "", bwb_id: str = "",
            artikel: str = "", lid: str = "") -> dict:
    if bron_iri:
        match = _IRI.fullmatch(bron_iri)
        if not match or (bwb_id and bwb_id != match.group(1)):
            raise BronFout("Ongeldige bron-IRI of regeling")
        bwb_id = match.group(1)
    bwb_id = bwb_id.strip().upper()
    # De MCP-server kapt grote TSV-responses af (256 kB). Lees begrensde pagina's;
    # een kapot literal is een fout, nooit stil een onvolledige snapshot.
    rows = []
    for offset in range(0, 100000, 100):
        page = parse_rows(graph_query(bron_query(bwb_id, limit=100, offset=offset)))
        rows.extend(page)
        if len(page) < 100:
            break
    else:
        raise BronFout("Bronboom overschrijdt de maximale paginalimiet")
    return bouw_snapshot(rows, bron_iri=bron_iri,
                         bwb_id=bwb_id, artikel=artikel, lid=lid)
