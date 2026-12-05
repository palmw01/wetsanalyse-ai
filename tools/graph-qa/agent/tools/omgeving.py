"""De omgeving van een bepaling in één aanroep (plan kennis-retrieval X2b, §3.3).

Wat er aan een bepaling hangt, per soort verbinding: haar plaats in de regeling, de verwijzingen in en uit, de grondslag,
de beleidsregels die haar noemen, de bekendmakingen en Kamerdossiers achter haar tekst, de uitspraken, de standpunten en
de passages in de kennisbank en de eigen documenten die haar noemen. Per soort een telling en de eerste paar, met de rang
en de geldigheid uit ADR-020 (`bronmodel.rang`); met één soort de rijen zelf, gepagineerd.

**Geen tweede implementatie.** Elke soort gebruikt de query of de tool die die verbinding al legt
(`queries.follow_verwijzingen`, `verwijst_naar_deze`, `grondslagen`, `geldigheid`, `context`; de zoektool van de
connector; `zoek_in_document` met `bepaling`). Een bron die in deze beurt uit staat, telt niet als "niets": de soort zegt
dat ze uit staat. Een soort die mislukt, kost alleen die soort.

*Noemt* is geen *werkt uit*: een beleidsregel, standpunt of passage die de bepaling noemt, legt haar niet per se uit.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from bronmodel import NOG_NIET
from bronmodel.extern import koop_id_uit_bron
from bronmodel.rang import RANGNAAM, Rang, geldigheid, rang

from ..graph import queries
from ..graph.results import parse_select
from ..ports import GraphPort
from ..resultaat import BUDGET, compact, fout, pagina, resultaat

NAAM = "omgeving"

#: Per soort: wat de verbinding is (in woorden, voor het model) en waar ze vandaan komt: de graaf, een connector of de
#: documenten. De volgorde is die van het resultaat: eerst de wet zelf, dan wat erop rust, dan de lagen eromheen.
SOORTEN: dict[str, tuple[str, str]] = {
    # Eerst: het gepubliceerde beleid bij de bepaling. Dat vraagt een jurist het vaakst, en in de hermeting van spoor X
    # (BK-05) zei Lex dat de Leidraad "apart kan worden opgezocht" in plaats van haar te lezen.
    "beleidsregels": ("graaf", "beleidsregels en circulaires in de BWB die naar haar verwijzen (noemen, niet per se "
                               "uitwerken)"),
    "plaats": ("graaf", "het hoofdstuk of de afdeling waarin ze staat, haar leden, en de bepaling ervoor en erna"),
    "verwijst_naar": ("graaf", "waar de bepaling (of een lid of onderdeel ervan) naar verwijst"),
    "verwezen_door": ("graaf", "bepalingen in wet- en regelgeving die naar haar verwijzen"),
    "grondslag": ("graaf", "waarop de bepaling berust, en welke regelingen op haar berusten (delegatie)"),
    "wijzigingen": ("graaf", "de bekendmakingen van de laatste wijziging en de inwerkingtreding van deze tekst"),
    "kamerstukken": ("graaf", "de Kamerdossiers van de wet die de tekst haar huidige inhoud gaf"),
    "uitspraken": ("rechtspraak", "uitspraken die de bepaling noemen (Linked Data Overheid)"),
    "standpunten": ("kennisgroepen", "standpunten van de kennisgroepen die de bepaling noemen"),
    "kennisbank": ("documenten", "passages in de kennisbank die de bepaling letterlijk noemen"),
    "documenten": ("documenten", "passages in de documenten van dit gesprek die de bepaling letterlijk noemen"),
}
#: De losse verwijzingstools die de centrale agent niet meer krijgt (toolreview V5): `omgeving` legt dezelfde verbinding,
#: gesplitst in deze soorten. Ze blijven in `TOOLS` voor de profielen van wetsanalyse (`duiding`, `retrieval`), die de
#: omgeving bewust niet hebben (§6a.4), en op de MCP-server.
VERVANGT: dict[str, tuple[str, ...]] = {"verwijst_naar_deze": ("verwezen_door", "beleidsregels"),
                                        "referenced_by": ("verwezen_door", "beleidsregels"),
                                        # KR10 herzien (4 dec 2026): omgeving staat in de kern.
                                        "get_context": ("plaats", "verwijst_naar", "verwezen_door"),
                                        "follow_verwijzingen": ("verwijst_naar",)}
#: De soorten die zonder artikel (de regeling als geheel) een betekenis hebben.
REGELING_SOORTEN = frozenset({"grondslag", "uitspraken", "standpunten", "kennisbank", "documenten"})
#: De zoektool die een connector-soort aanroept.
CONNECTORTOOL = {"uitspraken": "zoek_uitspraken", "standpunten": "zoek_standpunten"}
#: De rang van de soorten met één brontype (de wettekst-soorten krijgen hem per rij, uit de soort van hun regeling).
VASTE_RANG = {"uitspraken": ("uitspraak", ""), "standpunten": ("standpunt", ""), "wijzigingen": ("bekendmaking", ""),
              "kamerstukken": ("kamerstuk", ""), "kennisbank": ("document", "platform"), "documenten": ("document", "")}

#: Zoveel rijen per soort leest de graaf hoogstens voor de telling; daarboven is de telling "ten minste".
TELGRENS = 200
#: Zoveel rijen per soort toont het overzicht standaard en hoogstens.
PER_SOORT, MAX_PER_SOORT = 3, 10
#: Zoveel rijen per pagina met één soort.
LIMIT, MAX_LIMIT = 20, 50
#: Zoveel stukken vraagt een soort van een connector (het maximum van `zoek_uitspraken` en `zoek_standpunten`).
CONNECTOR_AANTAL = 25
#: Zoveel passages vraagt een documentsoort (`GET /v1/documenten/noemt` geeft er hoogstens 20).
DOCUMENT_AANTAL = 20
#: Zoveel tekens krijgt een ankertekst of label in een rij.
MAX_TEKST = 120

_BWB_RE = re.compile(r"urn:bwb:(BWB[RV]\d{7})", re.IGNORECASE)
_DATUM_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

BESCHRIJVING = (
    "Wat er aan een bepaling hangt, in één aanroep: per soort verbinding een telling en de eerste paar, met rang en "
    "geldigheid. Begin hier bij een vraag over wat bij een bepaling hoort (wie verwijst ernaar, welke beleidsregel, wat "
    "berust erop, uitspraken, standpunten, de kennisbank), vóór je zoekt; bij een ANKER begin je bij dat anker. Zonder "
    "soorten alle soorten (bronnen die uit staan niet); met één soort de rijen zelf, gepagineerd. Zonder artikel of "
    "nummer: de regeling als geheel.\n"
    "GEEFT TERUG: per soort telling (ten_minste boven 200), eerste (id, label, regeling, rang) en openen voor de rest. "
    "Noemen is geen uitwerken; een rij is een vindplaats, geen tekst: lees wat je citeert.")

_DATUM = {"type": "string", "description": "JJJJ-MM-DD: per bron of ze toen gold (op_peildatum)."}
SCHEMA_EIGENSCHAPPEN: dict[str, Any] = {
    "soorten": {"type": "array", "items": {"type": "string", "enum": list(SOORTEN)},
                "description": "Leeg = alle; één soort = de rijen zelf."},
    "peildatum": _DATUM,
    "per_soort": {"type": "integer", "description": f"Rijen per soort (1-{MAX_PER_SOORT}, default {PER_SOORT})."},
}


def schema(bwb: dict[str, Any], art: dict[str, Any], num: dict[str, Any], lid: dict[str, Any],
           offset: dict[str, Any]) -> dict[str, Any]:
    """Het invoerschema, met de gedeelde parameterteksten van de graaftools."""
    return {"type": "object", "properties": {
        "bwb_id": bwb, "artikel": art, "nummer": num, "lid": lid, **SCHEMA_EIGENSCHAPPEN,
        "limit": {"type": "integer", "description": f"Met één soort: per pagina (1-{MAX_LIMIT}, default {LIMIT})."},
        "offset": offset}, "required": ["bwb_id"], "additionalProperties": False}


# --- hulpjes ---------------------------------------------------------------------------------------------------------

def _getal(waarde: Any, standaard: int, laag: int, hoog: int) -> int:
    try:
        return max(laag, min(hoog, int(waarde)))
    except (TypeError, ValueError):
        return standaard


def _kort(tekst: Any) -> str:
    s = " ".join(str(tekst or "").split())
    return s if len(s) <= MAX_TEKST else s[:MAX_TEKST - 1].rstrip() + "…"


def _bwb_van(iri: str) -> str:
    m = _BWB_RE.search(iri or "")
    return m.group(1).upper() if m else ""


def _datum(waarde: Any) -> str:
    m = _DATUM_RE.search(str(waarde or ""))
    return m.group(0) if m else ""


def _contract(tekst: str) -> dict[str, Any]:
    try:
        data = json.loads(tekst)
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


class Soortuitkomst:
    """Wat één soort opleverde: de rijen (op volgorde), of er meer zijn dan de telling ziet, en een reden als ze niets
    kon zeggen (`uit`, `mislukt`, `niet_bij_regeling`)."""

    def __init__(self, rijen: list[dict[str, Any]] | None = None, *, telling: int | None = None, ten_minste: bool = False,
                 status: str = "ok", reden: str = "", vervolg: dict[str, Any] | None = None) -> None:
        self.rijen = rijen or []
        self.telling = len(self.rijen) if telling is None else telling
        self.ten_minste = ten_minste
        self.status = status
        self.reden = reden
        self.vervolg = vervolg


# --- de soorten uit de graaf -------------------------------------------------------------------------------------------

def _lees(g: GraphPort, query: str) -> list[dict[str, str]]:
    return parse_select(g.sparql(query))


def _verwijst_naar(g: GraphPort, bwb: str, aand: str, lid: str | None) -> Soortuitkomst:
    rijen = _lees(g, queries.follow_verwijzingen(bwb, aand, lid, limit=TELGRENS, offset=0, meer=True))
    meer = len(rijen) > TELGRENS
    per_doel: dict[str, dict[str, Any]] = {}
    for r in rijen[:TELGRENS]:
        doel = r.get("naar") or r.get("ankerTekst", "")
        if not doel:
            continue
        rij = per_doel.setdefault(doel, compact({
            "id": r.get("naar", ""), "label": _kort(r.get("doelLabel") or r.get("ankerTekst")),
            "regeling": r.get("doelRegeling", ""), "jci": r.get("doelJci", ""), "bwb": _bwb_van(r.get("naar", "")),
            "vanuit": [], "in_graaf": bool(r.get("doelRegeling"))}))
        vanuit = _kort(r.get("vanuit"))
        if vanuit and vanuit not in rij.setdefault("vanuit", []):
            rij["vanuit"].append(vanuit)
    uit = [compact(r) for r in per_doel.values()]
    return Soortuitkomst(uit, ten_minste=meer)


def _verwezen_door(g: GraphPort, bwb: str, aand: str, lid: str | None, *, beleid: bool) -> Soortuitkomst:
    """De bepalingen die naar deze verwijzen, één rij per citerende bepaling; met `beleid` alleen die uit een
    beleidsregel of circulaire (de splitsing staat in de query, `queries.verwezen_door_per_rang`)."""
    rijen = _lees(g, queries.verwezen_door_per_rang(bwb, aand, lid, beleid=beleid, limit=TELGRENS, offset=0, meer=True))
    uit = [compact({"id": r.get("bron", ""), "label": _kort(r.get("bronLabel")), "jci": r.get("bronJci", ""),
                    "regeling": r.get("citeertitel", ""), "anker": _kort(r.get("ankerTekst")),
                    "bwb": _bwb_van(r.get("bron", "")),
                    "lezen": lezen_van(_bwb_van(r.get("bron", "")), r.get("bepalingNummer", ""),
                                       r.get("bepalingSoort", ""))}) for r in rijen[:TELGRENS] if r.get("bron")]
    if beleid:
        # Eén rij per bepaling van het beleid: de verwijzingen staan vaak in de onderdelen van één divisie, en dan
        # vulden die de eerste plaatsen en leek het één stuk beleid.
        gezien: set[str] = set()
        uniek = []
        for rij in uit:
            sleutel = json.dumps(rij.get("lezen"), sort_keys=True) if rij.get("lezen") else rij["id"]
            if sleutel not in gezien:
                gezien.add(sleutel)
                uniek.append(rij)
        uit = uniek
    return Soortuitkomst(uit, ten_minste=len(rijen) > TELGRENS)


def lezen_van(bwb: str, nummer: str, soort: str) -> dict[str, Any] | None:
    """De leesaanroep voor de bepaling waarin een verwijzing staat: `get_artikel` bij een artikel, `get_bepaling` bij een
    divisie (een beleidsregel met decimale nummers). Zonder BWB-id of nummer: geen (dan zoekt het model het zelf)."""
    if not bwb or not nummer:
        return None
    if soort == "Divisie":
        return {"tool": "get_bepaling", "args": {"bwb_id": bwb, "nummer": nummer}}
    return {"tool": "get_artikel", "args": {"bwb_id": bwb, "artikel": nummer}}


def _grondslag(g: GraphPort, bwb: str, aand: str | None) -> Soortuitkomst:
    rijen = _lees(g, queries.grondslagen(bwb, aand, limit=TELGRENS, offset=0, meer=True))
    meer = len(rijen) > TELGRENS
    uit = []
    for r in rijen[:TELGRENS]:
        r.pop("buitenGraaf", None)
        r.pop("vanuitIri", None)
        doel = r.get("doel") or r.get("regeling") or ""
        uit.append(compact({"id": doel, "relatie": r.get("relatie", ""), "label": _kort(r.get("label")),
                            "regeling": r.get("citeertitel", ""), "bwb": _bwb_van(doel),
                            "vanuit": _kort(r.get("vanuit"))}))
    return Soortuitkomst([u for u in uit if u.get("id")], ten_minste=meer)


def _plaats(g: GraphPort, bwb: str, aand: str, lid: str | None) -> Soortuitkomst:
    relatie = {"1-staat-in": "staat in", "2-staat-in": "staat in", "3-lid": "lid", "4-vorige": "vorige",
               "5-volgende": "volgende"}
    uit = []
    for r in _lees(g, queries.omgeving_plaats(bwb, aand, lid))[:100]:
        soort = relatie.get(r.get("relatie", ""))
        if soort == "lid":
            uit.append(compact({"relatie": "lid", "id": r.get("b", ""), "label": f"lid {r.get('a', '')}".strip()}))
        elif soort:
            uit.append(compact({"relatie": soort, "id": r.get("b", ""), "label": _kort(r.get("a"))}))
    return Soortuitkomst(uit)


def _geldigheid_rijen(g: GraphPort, bwb: str, aand: str | None, lid: str | None) -> list[dict[str, str]]:
    return _lees(g, queries.geldigheid(bwb, aand, lid, limit=50, offset=0, meer=False))


def _wijzigingen(rijen: list[dict[str, str]]) -> Soortuitkomst:
    """De bekendmakingen achter de tekst: de laatste wijziging (`bron`, `wijzigingsbron`) en de inwerkingtreding."""
    gezien: dict[str, dict[str, Any]] = {}
    for r in rijen:
        for veld, rol in (("bron", "laatste wijziging"), ("wijzigingsbron", "wijziging"),
                          ("inwerkingtredingsbron", "inwerkingtreding")):
            for waarde in str(r.get(veld) or "").split(" | "):
                ident = koop_id_uit_bron(waarde)
                if ident and ident not in gezien:
                    gezien[ident] = compact({"id": ident, "label": waarde.strip(), "rol": rol,
                                             "inwerking": r.get("bepalingInwerking", ""),
                                             "effect": r.get("effect", "") if veld == "bron" else ""})
    return Soortuitkomst(list(gezien.values()))


def _kamerstukken(rijen: list[dict[str, str]]) -> Soortuitkomst:
    dossiers: list[str] = []
    for r in rijen:
        for d in str(r.get("dossiersBepaling") or "").split(" | "):
            d = d.strip()
            if d and d not in dossiers:
                dossiers.append(d)
    return Soortuitkomst([{"id": f"kst-{d}", "dossier": d, "label": f"Kamerstukken {d}",
                           "zoeken": {"tool": "zoek_kamerstukken", "args": {"dossier": d}}} for d in dossiers])


def _q_regelingen(bwbs: set[str]) -> str:
    """Citeertitel, soort en gelding van deze regelingen (geldige BWB-id's)."""
    waarden = " ".join(f"<{queries.regeling_iri(b)}>" for b in sorted(bwbs))
    return queries.PREFIXES + f"""SELECT ?r ?citeertitel ?soort ?geldigVanaf ?geldigTot WHERE {{
  VALUES ?r {{ {waarden} }}
  ?r a bwb:Regeling .
  OPTIONAL {{ ?r bwb:citeertitel ?citeertitel }}
  OPTIONAL {{ ?r bwb:soort ?soort }}
  OPTIONAL {{ ?r bwb:geldigVanaf ?geldigVanaf }}
  OPTIONAL {{ ?r bwb:geldigTot ?geldigTot }}
}} ORDER BY ?r LIMIT {len(bwbs) * 4}"""


def _regelingen(g: GraphPort, bwbs: set[str]) -> dict[str, dict[str, str]]:
    """Citeertitel, soort en gelding per regeling, in één query; een storing kost alleen de rang en de geldigheid."""
    bwbs = {b for b in bwbs if queries._BWB_RE.match(b)}  # een BWB-id uit een rij is data, geen IRI-deel
    if not bwbs:
        return {}
    query = _q_regelingen(bwbs)
    try:
        rijen = _lees(g, query)
    except Exception:  # noqa: BLE001 – zonder deze gegevens blijven de rijen staan, zonder rang
        return {}
    uit: dict[str, dict[str, str]] = {}
    for r in rijen:
        uit.setdefault(_bwb_van(r.get("r", "")), r)
    return uit


# --- de soorten van een connector en de documenten -------------------------------------------------------------------

def _uit_tool(tekst: str, maak: Callable[[dict[str, Any]], dict[str, Any]], tool: str, args: dict[str, Any]) -> Soortuitkomst:
    data = _contract(tekst)
    if data.get("status") not in ("ok", "partial"):
        return Soortuitkomst(status="mislukt", reden=str(data.get("reden") or "mislukt"))
    rijen = [maak(r) for r in data.get("resultaten") or [] if isinstance(r, dict)]
    totaal = data.get("totaal")
    telling = int(totaal) if isinstance(totaal, int) and not isinstance(totaal, bool) else len(rijen)
    ten_minste = not data.get("volledig", True) and not isinstance(totaal, int)
    vervolg = data.get("vervolg") if isinstance(data.get("vervolg"), dict) else None
    return Soortuitkomst(rijen, telling=telling, ten_minste=ten_minste,
                         vervolg=vervolg or ({"tool": tool, "args": args} if not data.get("volledig", True) else None))


def _stukrij(r: dict[str, Any]) -> dict[str, Any]:
    return compact({"id": r.get("id", ""), "label": _kort(r.get("label")), "datum": r.get("datum", ""),
                    "orgaan": r.get("orgaan", ""), "tekststand": r.get("tekststand", ""),
                    "op_peildatum": r.get("op_peildatum", ""),
                    "status": r.get("status", ""), "vastgesteld": r.get("vastgesteld", ""),
                    "gebeurtenissen": r.get("gebeurtenissen") or []})


def _passagerij(r: dict[str, Any]) -> dict[str, Any]:
    waarde = r.get("kennisbank")
    kb: dict[str, Any] = waarde if isinstance(waarde, dict) else {}
    return compact({"id": r.get("vindplaats", ""), "label": _kort(r.get("titel") or r.get("kop") or r.get("document")),
                    "document": r.get("document", ""), "tekst": _kort(r.get("tekst")),
                    "scope": "platform" if kb else "", "geldig_vanaf": kb.get("geldig_vanaf", ""),
                    "geldig_tot": kb.get("geldig_tot", ""), "datum": kb.get("datum", "")})


# --- rang en geldigheid ----------------------------------------------------------------------------------------------

def _gelding_tekst(gl: Any, peildatum: str) -> dict[str, Any]:
    uit: dict[str, Any] = {}
    tot = "" if gl.tot.startswith("9999") else gl.tot  # de graaf schrijft een open einde als 9999-12-31
    if gl.aard == "geldt" and (tot or peildatum):
        uit["geldig"] = f"{gl.van or '…'}–{tot}" if tot else f"vanaf {gl.van or '…'}"
    elif gl.stand:
        uit["datum"] = gl.stand
    if peildatum:
        uit["op_peildatum"] = gl.model_copy(update={"tot": tot}).op(peildatum)
    return uit


def _met_rang(soort: str, rij: dict[str, Any], regelingen: dict[str, dict[str, str]], peildatum: str) -> dict[str, Any]:
    """Rang en geldigheid op een rij, uit code: de wettekst uit de soort en gelding van haar regeling, de rest uit het
    brontype van de soort (ADR-020)."""
    rij = dict(rij)
    bwb = rij.pop("bwb", "")
    if soort in VASTE_RANG:
        brontype, scope = VASTE_RANG[soort]
        scope = rij.pop("scope", "") or scope
        r = rang(brontype, scope=scope)
        gl = geldigheid(brontype, {**rij, "scope": scope})
        for veld in ("vastgesteld", "gebeurtenissen", "geldig_vanaf", "geldig_tot"):
            rij.pop(veld, None)
    else:
        meta = regelingen.get(bwb or _bwb_van(str(rij.get("id", ""))))
        if meta is None:
            return rij
        if not rij.get("regeling") and meta.get("citeertitel"):
            rij["regeling"] = meta["citeertitel"]
        r = rang("wettekst", soort=meta.get("soort", ""))
        gl = geldigheid("wettekst", meta)
    if r is not None:
        rij["rang"] = RANGNAAM[Rang(r)]
    # Een `op_peildatum` van de tool zelf (de uitspraak hoort bij de tekst die toen gold) gaat voor.
    rij.update({k: v for k, v in _gelding_tekst(gl, peildatum).items() if k not in rij})
    return rij


# --- de tool ---------------------------------------------------------------------------------------------------------

def _soorten(a: dict[str, Any], aand: str | None, beschikbaar: Callable[[str], bool]) -> tuple[list[str], str]:
    """De gevraagde soorten (of alle), en een fout als er een onbekende of een bepaling-soort zonder artikel bij zit."""
    gevraagd = [s for s in (a.get("soorten") or []) if isinstance(s, str)]
    onbekend = [s for s in gevraagd if s not in SOORTEN]
    if onbekend:
        return [], f"Onbekende soort: {', '.join(onbekend)}. Kies uit {', '.join(SOORTEN)}."
    if not gevraagd:
        gevraagd = [s for s in SOORTEN if (aand or s in REGELING_SOORTEN) and beschikbaar(s)]
    elif not aand and (zonder := [s for s in gevraagd if s not in REGELING_SOORTEN]):
        return [], (f"{', '.join(zonder)} vraagt een bepaling: geef 'artikel' of 'nummer' mee. Zonder bepaling kun je "
                    f"vragen naar {', '.join(sorted(REGELING_SOORTEN))}.")
    return list(dict.fromkeys(gevraagd)), ""


def _q_anker(bwb: str, aand: str | None, lid: str | None) -> str:
    """De bepaling (of zonder `aand` de regeling) zelf: id, label, jci en status."""
    if not aand:
        return queries.PREFIXES + (f"SELECT ?node ?label WHERE {{ BIND(<{queries.regeling_iri(bwb)}> AS ?node) "
                                   "?node a bwb:Regeling . OPTIONAL { ?node bwb:citeertitel ?label } } LIMIT 1")
    return queries.PREFIXES + f"""SELECT ?node ?label ?jci ?status WHERE {{
  {queries.node_patroon(bwb, aand, lid)}
  OPTIONAL {{ ?node rdfs:label ?label }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{ ?node bwb:status ?status }}
}} LIMIT 1"""


def _anker(g: GraphPort, bwb: str, aand: str | None, lid: str | None) -> dict[str, str] | None:
    """De bepaling (of regeling) zelf; None als ze niet in de graaf staat."""
    rijen = _lees(g, _q_anker(bwb, aand, lid))
    return compact(rijen[0]) if rijen and rijen[0].get("node") else None


def uitvoeren(g: GraphPort, a: dict[str, Any], *, beschikbaar: Callable[[str], bool],
              roep: Callable[[str, dict[str, Any]], str]) -> str:
    """De tool. `beschikbaar(soort)`: staat de bron van die soort in deze beurt aan. `roep(tool, args)`: een andere tool
    uitvoeren met de stand van deze beurt (`dispatch` met dezelfde settings, bronnen en documentpoort)."""
    a = dict(a)  # de cache per aanroep (`_geldigheid`) hoort niet in de argumenten van het model
    bwb = str(a.get("bwb_id") or "").strip()
    if not queries._BWB_RE.match(bwb):
        raise ValueError("Geef een BWB-id, bijvoorbeeld 'BWBR0004770'.")
    aand = str(a.get("artikel") or a.get("nummer") or "").strip() or None
    lid = str(a.get("lid") or "").strip() or None
    peildatum = _datum(a.get("peildatum"))
    soorten, probleem = _soorten(a, aand, beschikbaar)
    if probleem:
        return fout("ongeldige_soort", probleem, alternatief={"tool": NAAM, "args": {"bwb_id": bwb}})
    anker = _anker(g, bwb, aand, lid)
    if anker is None:
        wat = f"{'artikel' if a.get('artikel') else 'bepaling'} {aand}" + (f" lid {lid}" if lid else "") if aand else bwb
        return fout("niet_gevonden", f"{wat} staat niet in de kennisgraaf ({bwb}). Zoek de bepaling met "
                    "search_wetgeving of zoek_opbouw, of de regeling met list_regelingen.",
                    alternatief={"tool": "search_wetgeving", "args": {"query": aand or bwb, "bwb_id": bwb}})
    uitkomsten = {s: _soort(g, s, bwb, aand, lid, peildatum, anker, beschikbaar, roep, a) for s in soorten}
    bwbs = {r.get("bwb") or _bwb_van(str(r.get("id", ""))) for u in uitkomsten.values() for r in u.rijen} - {""}
    regelingen = _regelingen(g, bwbs | {bwb})
    for s, u in uitkomsten.items():
        u.rijen = [_met_rang(s, r, regelingen, peildatum) for r in u.rijen]
    kop = compact({"id": anker.get("node", ""), "label": anker.get("label", ""), "jci": anker.get("jci", ""),
                   # Een vervallen of nog niet geldende bepaling zegt dat zelf (X1c, KR4: melden, niet weigeren).
                   "status": anker.get("status", "") if anker.get("status", "") in ("vervallen", NOG_NIET) else "",
                   **({"peildatum": peildatum} if peildatum else {})})
    eigen = regelingen.get(bwb)
    if peildatum and eigen:
        kop["regeling_op_peildatum"] = geldigheid("wettekst", eigen).op(peildatum)
    if len(soorten) == 1 and len(a.get("soorten") or []) == 1:
        return _een_soort(soorten[0], uitkomsten[soorten[0]], a, kop)
    return _overzicht(uitkomsten, a, kop)


def _soort(g: GraphPort, s: str, bwb: str, aand: str | None, lid: str | None, peildatum: str, anker: dict[str, str],
           beschikbaar: Callable[[str], bool], roep: Callable[[str, dict[str, Any]], str],
           a: dict[str, Any]) -> Soortuitkomst:
    if not beschikbaar(s):
        bron = SOORTEN[s][0]
        return Soortuitkomst(status="uit", reden=f"{'eigen documenten' if bron == 'documenten' else bron} staat uit")
    try:
        return _bereken(g, s, bwb, aand, lid, peildatum, anker, roep, a)
    except Exception as exc:  # noqa: BLE001 – één soort die mislukt, kost alleen die soort
        return Soortuitkomst(status="mislukt", reden=type(exc).__name__)


_GELDIGHEID_CACHE = "_geldigheid"


def _bereken(g: GraphPort, s: str, bwb: str, aand: str | None, lid: str | None, peildatum: str,
             anker: dict[str, str], roep: Callable[[str, dict[str, Any]], str], a: dict[str, Any]) -> Soortuitkomst:
    if s == "grondslag":
        return _grondslag(g, bwb, aand)
    if s in ("uitspraken", "standpunten"):
        args = {"bwb_id": bwb, **({"artikel": aand} if aand else {}), "aantal": CONNECTOR_AANTAL,
                **({"peildatum": peildatum} if peildatum and aand and s == "uitspraken" else {})}
        return _uit_tool(roep(CONNECTORTOOL[s], args), _stukrij, CONNECTORTOOL[s], args)
    if s in ("kennisbank", "documenten"):
        args = {"bepaling": anker.get("node", ""), "limit": DOCUMENT_AANTAL,
                **({"scope": "kennisbank"} if s == "kennisbank" else {})}
        return _uit_tool(roep("zoek_in_document", args), _passagerij, "zoek_in_document", args)
    if aand is None:  # de andere soorten vragen een bepaling; `_soorten` laat ze zonder niet door
        raise ValueError(f"{s} vraagt een bepaling")
    if s == "plaats":
        return _plaats(g, bwb, aand, lid)
    if s == "verwijst_naar":
        return _verwijst_naar(g, bwb, aand, lid)
    if s in ("verwezen_door", "beleidsregels"):
        return _verwezen_door(g, bwb, aand, lid, beleid=s == "beleidsregels")
    if _GELDIGHEID_CACHE not in a:
        a[_GELDIGHEID_CACHE] = _geldigheid_rijen(g, bwb, aand, lid)
    return _wijzigingen(a[_GELDIGHEID_CACHE]) if s == "wijzigingen" else _kamerstukken(a[_GELDIGHEID_CACHE])


def _openbare_args(a: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in a.items() if not k.startswith("_") and k not in ("offset", "limit", "per_soort", "soorten")}


def _overzicht(uitkomsten: dict[str, Soortuitkomst], a: dict[str, Any], kop: dict[str, Any]) -> str:
    per_soort = _getal(a.get("per_soort"), PER_SOORT, 1, MAX_PER_SOORT)
    basis = _openbare_args(a)

    def rij(s: str, u: Soortuitkomst, n: int) -> dict[str, Any]:
        r: dict[str, Any] = {"soort": s}
        if s in VASTE_RANG:
            rg = rang(VASTE_RANG[s][0], scope=VASTE_RANG[s][1])
            if rg is not None:
                r["rang"] = RANGNAAM[Rang(rg)]
        if u.status != "ok":
            return {**r, u.status: u.reden or True}
        r["telling"] = u.telling
        if u.ten_minste:
            r["ten_minste"] = True
        # Geen jci in het overzicht: de id wijst de bron aan, de lijst van één soort draagt hem wel.
        r["eerste"] = [{k: v for k, v in x.items() if k != "jci" and not (k == "rang" and v == r.get("rang"))}
                       for x in u.rijen[:n]]
        if u.telling > n or u.ten_minste:
            r["openen"] = {"tool": NAAM, "args": {**basis, "soorten": [s]}}
        return compact(r)

    def maak(n: int) -> str:
        rijen = [rij(s, u, n) for s, u in uitkomsten.items()]
        return resultaat(rijen, volledig=True, extra={"bepaling": kop}, toelichting=_toelichting(uitkomsten, kop))

    tekst = maak(per_soort)
    while len(tekst) > BUDGET and per_soort > 0:
        per_soort -= 1
        tekst = maak(per_soort)
    return tekst


def _toelichting(uitkomsten: dict[str, Soortuitkomst], kop: dict[str, Any]) -> str:
    delen = ["Per soort de telling en de eerste rijen; 'openen' geeft de rest. Een rij is een vindplaats: lees wat je "
             "citeert met de leestool."]
    if any(s in uitkomsten for s in ("beleidsregels", "standpunten", "kennisbank", "documenten", "uitspraken")):
        delen.append("Een bron die de bepaling noemt, werkt haar niet per se uit, en een lagere rang onderbouwt nooit wat "
                     "de norm zegt.")
    if any(u.status == "uit" for u in uitkomsten.values()):
        delen.append("Een soort met 'uit' is niet doorzocht: de bron staat in deze beurt uit; zeg dat, en zeg niet dat er "
                     "niets is.")
    if any(u.status == "mislukt" for u in uitkomsten.values()):
        delen.append("Een soort met 'mislukt' gaf geen antwoord; probeer haar los (soorten) of met de tool van die bron.")
    if kop.get("status"):
        delen.append(f"De bepaling zelf heeft de status {kop['status']}: noem dat in je antwoord, met de bekendmaking "
                     "uit 'wijzigingen'.")
    if kop.get("regeling_op_peildatum") == "nee":
        delen.append("De regeling in de kennisgraaf gold niet op de peildatum: lees de tekst van toen met get_wettekst "
                     "en de peildatum.")
    return " ".join(delen)


def _een_soort(s: str, u: Soortuitkomst, a: dict[str, Any], kop: dict[str, Any]) -> str:
    if u.status != "ok":
        reden = "bron_uit" if u.status == "uit" else "soort_mislukt"
        return fout(reden, f"{s}: {u.reden or u.status}. " + ("Zeg dat de bron uit staat, en niet dat er niets is."
                                                              if u.status == "uit" else
                                                              "Probeer de tool van die bron zelf."))
    limit = _getal(a.get("limit"), LIMIT, 1, MAX_LIMIT)
    offset = _getal(a.get("offset"), 0, 0, 100_000)
    deel = u.rijen[offset:offset + limit + 1]
    extra = {"soort": s, "verbinding": SOORTEN[s][1], "bepaling": kop, "telling": u.telling,
             **({"ten_minste": True} if u.ten_minste else {})}
    tekst = pagina(deel, tool=NAAM, args={**_openbare_args(a), "soorten": [s], "limit": limit}, limit=limit,
                   offset=offset, extra=extra,
                   toelichting=("Een rij is een vindplaats: lees wat je citeert met de leestool."
                                + (f" De bepaling zelf heeft de status {kop['status']}." if kop.get("status") else "")))
    data = json.loads(tekst)
    if data.get("volledig") and u.vervolg:
        # De bron heeft meer dan deze soort ophaalde (een connector geeft hoogstens `CONNECTOR_AANTAL`): het vervolg is de
        # tool van die bron zelf, met haar eigen paginering en filters (het contract staat een andere tool toe).
        data.update(volledig=False, vervolg=u.vervolg)
        data["toelichting"] += (" Er zijn er meer dan deze lijst: 'vervolg' vraagt de rest bij de bron, waar je ook kunt "
                                "filteren (instantie, periode, volgorde).")
        tekst = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return tekst


__all__ = ["BESCHRIJVING", "NAAM", "SOORTEN", "schema", "uitvoeren"]
