"""Spoor X, X6: de citeermaat zonder beoordelaar. Wat aan een antwoord te tellen is zonder oordeel van een model.

    uv run python eval/citeermaat.py <ruw-run.jsonl | opname-lex.json> [meer ...] --uit maat.json [--graaf]

Per beurt van een opgenomen run (`eval/centrale_agent_meting.mjs`: de antwoordtekst en alle events) drie maten:

- **letterlijk**: een citaatblok van het sjabloon staat letterlijk in de brontekst van de bepaling die het aanwijst
  (opgehaald uit de graaf, los van de beurt); een aanhaling van vijf woorden of meer in de tekst, zonder vindplaats, staat
  letterlijk in wat de beurt las. Daarnaast **uit gelezen tekst**: staat het citaat in wat de beurt zelf las (de
  leestools), of kwam het uit iets anders, zoals het begin van een tekst in een zoektreffer;
- **id bestaat**: elk id dat het antwoord aanwijst (de vindplaats van een citaat, een bron in de bronnenlijst, een
  vindplaats in de tekst) bestaat: een BWB-id of graaf-IRI in de graaf, een stuk naast de wet als de beurt het las;
- **op het pad**: elke bron uit de bronnenlijst en elke vindplaats van een citaat ligt op het pad van de trace: de beurt
  las haar, of een bepaling erboven of eronder. Dit is de eenvoudige eigen variant van het pad uit X3a (dat er nog niet
  is): het pad is wat met tekst gelezen is (`gelezen_met_tekst`), zonder de verbindingen ertussen.

De rest (draagt het citaat de bewering, is de samenvatting juist) is aan de lezer: de controle per stuk en de jurist
(X0c vervalt, 4 dec 2026).

De trace staat niet in de opname: alleen de aanroepen (`tool_execution`, met `doel` en `filters`). Met `--graaf` voert het
script de leesaanroepen opnieuw uit tegen de graaf (de MCP-proxy uit de lokale registratie, zoals
`metingen/x5c-overig-2026-12-04/omvang.py`), dus tegen de graaf van nu, niet die van de run. Een aanroep die niet te
herhalen is (een `nummer` staat niet in het event), telt als `niet_herhaald`, en dan is een citaat of bron die niet
gevonden wordt niet te toetsen (`None`) in plaats van fout: ze kan in die aanroep staan. Zonder `--graaf` telt het alleen wat zonder
brontekst kan (het pad uit de events, de ids tegen de events).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.annotatie import komt_letterlijk_voor  # noqa: E402
from agent.grounding import _blockquotes, _citaten  # noqa: E402
from agent.provenance import iter_refs  # noqa: E402
from agent.resultaat import is_contract, is_fout, waarden_lijst  # noqa: E402
from agent.spoorbronnen import bron_van  # noqa: E402

Lezer = Callable[[str, dict[str, Any]], str]
Bestaat = Callable[[str], "bool | None"]

# Een id van een stuk naast de wet (ECLI, kst-, stb-, …) of een BWB-vindplaats.
_BWB_IRI = re.compile(r"urn:bwb:(BWB[RV]\d{7})")


@dataclass
class Citaat:
    tekst: str
    vindplaats: str = ""          # de IRI die het citaatblok aanwijst; leeg bij een aanhaling in de tekst
    herkomst: str = "blok"        # "blok" (sjabloon) of "tekst" (aanhaling of blokcitaat in de tekst)
    letterlijk: bool | None = None
    uit_gelezen: bool | None = None


@dataclass
class Beurtmaat:
    id: str
    run: int | None
    citaten: list[Citaat] = field(default_factory=list)
    ids: dict[str, bool | None] = field(default_factory=dict)
    gelezen_bron: dict[str, bool | None] = field(default_factory=dict)
    op_pad: dict[str, bool | None] = field(default_factory=dict)
    gelezen: list[str] = field(default_factory=list)
    bereikt: list[str] = field(default_factory=list)
    niet_herhaald: int = 0


# Tools die een verbinding van een bepaling volgen: wat ze noemen is bereikt (een schakel van het pad), niet gelezen. Ze
# zijn te herhalen, want hun doel staat in het event.
VERBINDINGEN = frozenset({"get_context", "grondslagen", "follow_verwijzingen", "verwijst_naar_deze", "referenced_by",
                          "omgeving"})


# Zoektools die vanaf een bepaling of regeling een verbinding volgen (de uitspraken bij een artikel, de standpunten): hun
# anker is het begin van een stap (`van` in X3a), hun treffers zijn alleen gevonden.
VAN_ANKER = VERBINDINGEN | {"zoek_uitspraken", "zoek_standpunten", "zoek_bekendmakingen"}


@dataclass
class Aanroep:
    tool: str
    args: dict[str, Any]
    ok: bool
    filters_bekend: bool = True   # een Lex-opname van de bronketen bewaart geen filters (geen offset)


def _aanroepen(events: Iterable[dict[str, Any]]) -> list[Aanroep]:
    """Per afgeronde aanroep, in volgorde. De argumenten zijn wat het event bewaart: `doel` en `filters`. Een zoekterm
    staat er niet in; daarom herhaalt het script alleen leestools en verbindingen."""
    uit = []
    for e in events:
        if e.get("type") == "tool_execution" and e.get("phase") == "end":
            args = {**(e.get("filters") or {}), **(e.get("doel") or {})}
            uit.append(Aanroep(str(e.get("tool") or ""), args, e.get("status") == "ok", e.get("filters") is not None))
    return uit


def is_leestool(tool: str) -> bool:
    bron = bron_van(tool)
    return bron is not None and tool in bron.leestools


def _te_herhalen(tool: str) -> bool:
    return is_leestool(tool) or tool in VERBINDINGEN


def herhaal_trace(events: Iterable[dict[str, Any]], lees: Lezer | None) -> tuple[list[tuple[str, str]], int]:
    """De leesaanroepen van de beurt opnieuw, als (tool, resultaat). Zonder `lees`: geen trace. Een aanroep die niet te
    herhalen is (geen bepaling in het event, of een fout) telt mee in het tweede getal."""
    trace: list[tuple[str, str]] = []
    niet = 0
    for a in _aanroepen(events):
        tool, args = a.tool, a.args
        if not a.ok or not _te_herhalen(tool) or lees is None:
            continue
        if tool == "get_bepaling" and not args.get("artikel"):
            niet += 1  # `nummer` staat niet in het event
            continue
        try:
            raw = lees(tool, args)
        except Exception:  # noqa: BLE001 – een meting telt wat niet lukt, ze stopt er niet op
            niet += 1
            continue
        if is_fout(raw):
            niet += 1
            continue
        if not a.filters_bekend and (is_contract(raw) or {}).get("volledig") is False:
            niet += 1  # zonder offset weet het script niet welke pagina de beurt las; de eerste staat er wel in
        trace.append((tool, raw))
    return trace, niet


def citaten_van(tekst: str, antwoord: dict[str, Any] | None) -> list[Citaat]:
    """De citaatblokken van het sjabloon met hun vindplaats, en de aanhalingen in de tekst die geen citaatblok zijn."""
    uit: list[Citaat] = []
    for blok in (antwoord or {}).get("blokken") or []:
        for item in blok.get("items") or [] if isinstance(blok, dict) else []:
            if isinstance(item, dict) and item.get("tekst") and isinstance(item.get("vindplaats"), dict):
                vp = item["vindplaats"]
                uit.append(Citaat(str(item["tekst"]), str(vp.get("iri") or vp.get("jci") or "")))
    gezien = {re.sub(r"\s+", " ", c.tekst).strip() for c in uit}
    for passage in _citaten(tekst) + _blockquotes(tekst):
        if re.sub(r"\s+", " ", passage).strip() not in gezien:
            uit.append(Citaat(passage, herkomst="tekst"))
    return uit


def _rijen(data: Any) -> Iterable[dict[str, Any]]:
    if isinstance(data, dict):
        yield data
        for v in data.values():
            yield from _rijen(v)
    elif isinstance(data, list):
        for v in data:
            yield from _rijen(v)


def _ids_van(rij: dict[str, Any]) -> set[str]:
    """De vindplaatsen van een rij, onder welke sleutel ook (`iri`, `jci`, `lid`, `onderdeel`): een rij van `get_artikel`
    draagt haar lid onder `lid`, `grondslagen` de artikelen van een regeling als lijst onder `vanuit_iri`."""
    waarden = [w for v in rij.values() for w in (v if isinstance(v, list) else [v])]
    return {v for v in waarden if isinstance(v, str) and v.startswith(("urn:bwb:", "jci"))}


def _verwant(bron: str, pad: str) -> bool:
    """Valt deze bron onder wat er op het pad ligt: dezelfde bepaling, een bepaling erboven (een artikel boven een gelezen
    lid, de regeling boven een gelezen artikel), of eronder (een lid onder een gelezen artikel). Een regeling als geheel
    op het pad dekt alleen zichzelf, niet al haar artikelen."""
    if bron == pad or pad.startswith(bron + ":"):
        return True
    return bron.startswith(pad + ":") and not _BWB_IRI.fullmatch(pad)


def _teksten_bij(trace: list[tuple[str, str]], iri: str) -> list[str]:
    """De teksten in de trace bij deze vindplaats: de rij met die vindplaats, of een rij erboven of eronder."""
    uit: list[str] = []
    for _tool, raw in trace:
        data = is_contract(raw)
        if data is None:
            continue
        for rij in _rijen(data):
            if any(_verwant(i, iri) for i in _ids_van(rij)):
                uit.extend(str(v) for v in rij.values() if isinstance(v, str))
    return uit


# Leestools die de opbouw of de gegevens van een regeling lezen, niet haar tekst: elke rij is wat er gelezen is.
STRUCTUURTOOLS = frozenset({"inhoudsopgave", "get_regeling_info", "geldigheid"})
def gelezen_met_tekst(trace: list[tuple[str, str]]) -> list[str]:
    """Het pad uit de brontekst: de vindplaats van elke rij met een eigen `tekst` in een leesresultaat, en elke rij van
    een tool die de opbouw leest (`STRUCTUURTOOLS`). Een rij die alleen het begin van een tekst draagt
    (`resultaat.VOORPROEF`) of een verwijzing noemt (`VERBINDINGEN`), telt niet: dat is gevonden, niet gelezen. Een
    stuk naast de wet telt als zijn `stuk` gelezen is."""
    from agent.resultaat import voorproef_iris

    uit: list[str] = []
    for tool, raw in trace:
        data = is_contract(raw)
        if data is None:
            continue
        stuk = data.get("stuk")
        if isinstance(stuk, dict) and stuk.get("id") and stuk.get("leesbaar") is not False:
            uit.append(str(stuk["id"]))
        if tool in VERBINDINGEN or not is_leestool(tool):
            continue
        begin = voorproef_iris(raw)
        for rij in _rijen(data):
            if tool in STRUCTUURTOOLS or (isinstance(rij.get("tekst"), str) and rij["tekst"].strip()):
                uit.extend(i for i in _ids_van(rij) if i.startswith("urn:") and i not in begin)
    return list(dict.fromkeys(uit))


def bereikt_via_verbinding(trace: list[tuple[str, str]]) -> list[str]:
    """Wat een verbinding noemde: elke vindplaats in het resultaat van een tool uit `VERBINDINGEN`."""
    uit: list[str] = []
    for tool, raw in trace:
        data = is_contract(raw)
        if tool in VERBINDINGEN and data is not None:
            uit.extend(i for rij in _rijen(data) for i in _ids_van(rij) if i.startswith("urn:"))
    return list(dict.fromkeys(uit))


def _letterlijk(teksten: list[str], fragment: str) -> bool:
    return any(komt_letterlijk_voor(t, fragment) for t in teksten)


_BEPALING = re.compile(r"urn:bwb:(BWB[RV]\d{7}):artikel:([^:]+)(?::lid:([^:]+))?")


def brontekst_via(lees: Lezer) -> Callable[[str], "str | None"]:
    """De brontekst van een vindplaats (een artikel of lid) rechtstreeks uit de graaf, los van wat de beurt las. Een
    vindplaats in een andere vorm (een divisie, een onderdeel, een stuk) geeft None: niet te toetsen."""
    from urllib.parse import unquote

    def bron(iri: str) -> str | None:
        m = _BEPALING.fullmatch(iri)
        if not m:
            return None
        args = {"bwb_id": m.group(1), "artikel": unquote(m.group(2)), **({"lid": m.group(3)} if m.group(3) else {})}
        try:
            raw = lees("get_lid" if m.group(3) else "get_artikel", args)
        except Exception:  # noqa: BLE001 – niet te toetsen, geen fout van het antwoord
            return None
        return None if is_fout(raw) else "\x00".join(waarden_lijst(raw))
    return bron


def _op_pad(ident: str, gelezen: Iterable[str]) -> bool:
    """Ligt dit id op het pad: gelezen, of een bepaling erboven of eronder (een lid onder een gelezen artikel)."""
    return any(_verwant(ident, g) for g in gelezen)


def _bronnen_event(events: Iterable[dict[str, Any]]) -> list[str]:
    for e in events:
        if e.get("type") == "sources":
            return [str(s.get("uri") or s.get("iri") or "") for s in e.get("sources") or [] if s.get("uri") or s.get("iri")]
    return []


def _antwoord_event(events: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    return next((e.get("antwoord") for e in events if e.get("type") == "antwoord"), None)


def _doel_iri(args: dict[str, Any], *, regeling: bool = False) -> str:
    """De vindplaats die een aanroep aanwijst: een stuk, een bronnode, een artikel of lid, of (met `regeling`) de
    regeling als geheel."""
    if args.get("id"):
        return str(args["id"])
    if args.get("bron_iri"):
        return str(args["bron_iri"])
    if args.get("bwb_id") and args.get("artikel"):
        iri = f"urn:bwb:{args['bwb_id']}:artikel:{str(args['artikel']).replace(':', '%3A')}"
        return iri + (f":lid:{args['lid']}" if args.get("lid") else "")
    return f"urn:bwb:{args['bwb_id']}" if regeling and args.get("bwb_id") else ""


def _gelezen_uit_events(events: Iterable[dict[str, Any]]) -> list[str]:
    """Het pad zonder brontekst: per geslaagde leesaanroep de IRI van de bepaling uit `doel` (of het stuk)."""
    return [d for a in _aanroepen(events) if a.ok and is_leestool(a.tool) and (d := _doel_iri(a.args))]


def ankers_uit_events(events: Iterable[dict[str, Any]]) -> list[str]:
    """Het begin van elke verbinding die de beurt volgde (`VAN_ANKER`): de bepaling of regeling waar ze vandaan zocht."""
    return [d for a in _aanroepen(events) if a.ok and a.tool in VAN_ANKER and (d := _doel_iri(a.args, regeling=True))]


def meet_beurt(ident: str, run: int | None, tekst: str, events: list[dict[str, Any]], *,
               lees: Lezer | None = None, bestaat: Bestaat | None = None,
               bron: Callable[[str], "str | None"] | None = None) -> Beurtmaat:
    trace, niet = herhaal_trace(events, lees)
    gelezen = list(dict.fromkeys(gelezen_met_tekst(trace) + _gelezen_uit_events(events)))
    corpus = [w for tool, raw in trace if is_leestool(tool) for w in waarden_lijst(raw)]
    bereikt = [i for i in dict.fromkeys(bereikt_via_verbinding(trace) + ankers_uit_events(events)) if i not in gelezen]
    maat = Beurtmaat(ident, run, gelezen=gelezen, bereikt=bereikt, niet_herhaald=niet)

    def oordeel(ja: bool) -> bool | None:
        # Niet gevonden in een trace die niet heel is, is niet te toetsen: het kan in de aanroep staan die ontbreekt.
        return True if ja else (None if niet else False)

    bron = bron or (brontekst_via(lees) if lees is not None else None)
    for c in citaten_van(tekst, _antwoord_event(events)):
        if trace:
            c.uit_gelezen = oordeel(_letterlijk(corpus, c.tekst))
        if not c.vindplaats:
            c.letterlijk = c.uit_gelezen
            maat.citaten.append(c)
            continue
        tekst_bron = bron(c.vindplaats) if bron is not None else None
        if tekst_bron is not None:
            c.letterlijk = komt_letterlijk_voor(tekst_bron, c.tekst)
        elif _letterlijk(_teksten_bij(trace, c.vindplaats), c.tekst):
            c.letterlijk = True  # de vindplaats is niet op te halen, maar haar rij in de trace draagt het citaat
        maat.citaten.append(c)
    bronnen = _bronnen_event(events)
    vindplaatsen = [c.vindplaats for c in maat.citaten if c.vindplaats]
    for ident_ in dict.fromkeys(vindplaatsen + bronnen + [u for u, _i, _j in iter_refs(tekst)]):
        maat.ids[ident_] = _bestaat(ident_, gelezen, bestaat)
    for ident_ in dict.fromkeys(vindplaatsen + bronnen):
        maat.gelezen_bron[ident_] = oordeel(_op_pad(ident_, gelezen))
        maat.op_pad[ident_] = oordeel(_op_pad(ident_, gelezen) or _op_pad(ident_, bereikt))
    return maat


def _bestaat(ident: str, gelezen: list[str], bestaat: Bestaat | None) -> bool | None:
    if _op_pad(ident, gelezen):
        return True  # gelezen is gevonden
    if bestaat is None:
        return None
    return bestaat(ident)


def samenvatting(maten: list[Beurtmaat]) -> dict[str, Any]:
    def deel(waarden: list[bool | None]) -> dict[str, Any]:
        getoetst = [w for w in waarden if w is not None]
        return {"getoetst": len(getoetst), "ja": sum(getoetst), "niet_getoetst": len(waarden) - len(getoetst),
                "aandeel": round(sum(getoetst) / len(getoetst), 3) if getoetst else None}

    citaten = [c for m in maten for c in m.citaten]
    return {
        "beurten": len(maten),
        "citaten": len(citaten),
        "letterlijk": deel([c.letterlijk for c in citaten]),
        "uit_gelezen": deel([c.uit_gelezen for c in citaten]),
        "id_bestaat": deel([v for m in maten for v in m.ids.values()]),
        "gelezen": deel([v for m in maten for v in m.gelezen_bron.values()]),
        "op_pad": deel([v for m in maten for v in m.op_pad.values()]),
        "niet_herhaald": sum(m.niet_herhaald for m in maten),
    }


def meet_runs(regels: Iterable[str], *, lees: Lezer | None = None, bestaat: Bestaat | None = None) -> list[Beurtmaat]:
    maten = []
    for regel in regels:
        if not regel.strip():
            continue
        run = json.loads(regel)
        for b in run.get("beurten") or []:
            if b.get("label", "gemeten") != "gemeten":
                continue
            maten.append(meet_beurt(str(run.get("id")), run.get("run"), str(b.get("tekst") or ""),
                                    list(b.get("events") or []), lees=lees, bestaat=bestaat))
    return maten


def events_van_opname_lex(beurt: dict[str, Any]) -> list[dict[str, Any]]:
    """Een beurt uit een Lex-opname van de bronketen (`eval.bronketen_lex.uit_bericht`) in de vorm van de events: de
    aanroepen met hun doel, en de doelen en bronnen van het antwoord als bronnenlijst. Citaatblokken bewaart die opname
    niet; de aanhalingen in de tekst wel."""
    events: list[dict[str, Any]] = [{"type": "tool_execution", "phase": "end", "tool": t.get("tool"), "doel": t.get("doel"),
                                     "filters": None, "status": t.get("status")} for t in beurt.get("toolaanroepen") or []]
    antwoord = beurt.get("antwoord") or {}
    events.append({"type": "sources", "sources": [{"uri": u} for u in dict.fromkeys(
        list(antwoord.get("doelen") or []) + list(antwoord.get("bronnen") or [])) if u]})
    return events


def meet_opname_lex(opname: dict[str, Any], *, lees: Lezer | None = None, bestaat: Bestaat | None = None) -> list[Beurtmaat]:
    return [meet_beurt(str(b.get("casus_id")), None, str((b.get("antwoord") or {}).get("tekst") or ""),
                       events_van_opname_lex(b), lees=lees, bestaat=bestaat) for b in opname.get("beurten") or []]


def graaf_bestaat(g: Any) -> Bestaat:  # pragma: no cover – alleen met de echte graaf
    def bestaat(ident: str) -> bool | None:
        m = _BWB_IRI.match(ident) or re.fullmatch(r"(BWB[RV]\d{7})", ident)
        if not m:
            return None  # een stuk naast de wet dat de beurt niet las: niet te toetsen zonder de bron
        doel = ident if ident.startswith("urn:") else f"urn:bwb:{m.group(1)}"
        uit = g.sparql(f"ASK {{ {{ <{doel}> ?p ?o }} UNION {{ ?s ?p <{doel}> }} }}")
        return "true" in str(uit).lower()
    return bestaat


def _graaf() -> tuple[Lezer, Bestaat]:  # pragma: no cover – leest de lokale MCP-registratie
    import os

    from agent.mcp_client import MCPClient
    from agent.tools import dispatch
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    from fakes import make_settings

    reg = json.load(open(os.path.expanduser("~/.claude.json")))
    s = next(p["mcpServers"]["graphdb"] for p in reg.get("projects", {}).values() if "graphdb" in p.get("mcpServers", {}))
    tok = s["headers"]["Authorization"].removeprefix("Bearer ").strip()
    g = MCPClient(url=s["url"], token=tok, repository_id="inning", similarity_index="bwb_similarity")
    st = make_settings(similarity_index="bwb_similarity", connector_rechtspraak=True, connector_kennisgroepen=True,
                       connector_kamerstukken=True, connector_bekendmakingen=True)
    return (lambda tool, args: dispatch(tool, g, args, st)), graaf_bestaat(g)


def main(argv: list[str] | None = None) -> int:  # pragma: no cover – de opdrachtregel
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--uit", required=True)
    ap.add_argument("--graaf", action="store_true")
    a = ap.parse_args(argv)
    lees, bestaat = _graaf() if a.graaf else (None, None)
    uit: dict[str, Any] = {}
    for pad in a.runs:
        tekst = Path(pad).read_text(encoding="utf-8")
        maten = (meet_opname_lex(json.loads(tekst), lees=lees, bestaat=bestaat) if pad.endswith(".json")
                 else meet_runs(tekst.splitlines(), lees=lees, bestaat=bestaat))
        naam = f"{Path(pad).parent.name}/{Path(pad).name}"
        uit[naam] = {"samen": samenvatting(maten), "beurten": [asdict(m) for m in maten]}
        print(naam, json.dumps(uit[naam]["samen"], ensure_ascii=False))
    Path(a.uit).write_text(json.dumps(uit, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
