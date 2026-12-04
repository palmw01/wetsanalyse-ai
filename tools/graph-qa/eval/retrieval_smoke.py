"""Retrieval-smoke: raakt elke graaftool één keer de échte graaf, en komt er iets terug?

Waarom dit los van de gouden sets staat. De unit-tests draaien tegen een `FakeGraph`: die bewijst
dat een tool zijn bouwer aanroept en het resultaat doorgeeft, niet dat de query in de graaf iets
matcht. Precies dat gat liet `get_lid` maandenlang op `bwb:bevat` staan – een predicaat dat niet
bestaat – en `context()` zijn hele structuurtak verliezen. Beide waren syntactisch correct, beide
gaven nul rijen, geen van beide sloeg alarm.

`tests/graaf/test_predicaat_dekking.py` vangt de statische helft (een naam die de importer niet kent).
Deze smoke vangt de andere helft: een naam die wél bestaat maar in de praktijk niets oplevert,
omdat de relatie nooit wordt geschreven, de scope verkeerd staat of het pad niet klopt.

**Geen slaagcriterium op inhoud, wel op leegte.** Een tool die niets teruggeeft kan legitiem zijn
(niet elke wet heeft bijlagen), dus elke controle draagt een eigen verwachting: `hard` betekent
"hier hóórt data te staan, en niets betekent kapot"; `zacht` wordt gerapporteerd maar zakt niet.

De smoke praat rechtstreeks met de graaf – niet met een gedeployde graph-qa – en draait daarom in
de omgeving zelf (`azure-infra` → actie `eval`), niet op een werkplek.
"""
from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from agent import tools  # noqa: E402
from agent.adapters.graphdb_graph import make_graph  # noqa: E402
from agent.config import Settings  # noqa: E402
from agent.graph import queries  # noqa: E402
from agent.graph.results import parse_select  # noqa: E402
from agent.resultaat import BUDGET, is_contract  # noqa: E402

# Een regeling die er hoe dan ook is (Invorderingswet 1990) en een beleidsregel met divisies
# (Leidraad Invordering 2008). Die tweede is er expliciet bij omdat het decimale pad een eigen tak
# is die bij elke verwijzings- en contexttool anders loopt.
IW = "BWBR0004770"
LEIDRAAD = "BWBR0024096"
AWB = "BWBR0005537"
UITVOERINGSREGELING = "BWBR0004766"


@dataclass(frozen=True)
class Controle:
    """Eén tool-aanroep met een verwachting over het RESULTAAT, niet alleen over de leegte.

    `min_rijen`/`max_rijen` bestaan omdat "niet leeg" te weinig eist. Vijf van de zeven defecten die
    de eerste live-meting opleverde gaven gewoon rijen terug: `get_regeling_info` leverde er zes
    door een cartesisch product, `search_wetgeving` elke treffer dubbel door een superklasse-match.
    Een smoke die alleen op leegte let, keurt dat goed.
    """

    tool: str
    args: dict[str, Any]
    hard: bool = True
    min_rijen: int = 1
    max_rijen: int | None = None
    toelichting: str = ""
    # Wat telt als "rij" bij een contractresultaat (`agent/resultaat.py`); standaard de resultaten.
    tel: Callable[[dict[str, Any]], int] | None = None
    # Eis op `volledig` van het contract: True/False, of None (geen eis).
    volledig: bool | None = None


CONTROLES: tuple[Controle, ...] = (
    Controle("graph_schema", {}, toelichting="tellingen + vocabulaire + regelingen"),
    Controle("list_regelingen", {}, min_rijen=5),
    Controle("get_regeling_info", {"bwb_id": IW}, min_rijen=1, max_rijen=1,
             toelichting="precies ÉÉN rij; meer betekent een cartesisch product over "
                         "meerwaardige velden (afkortingen x ondertekenaars)"),
    Controle("semantic_search", {"query": "betalingsregeling weigeren door de ontvanger", "limit": 5},
             hard=False, min_rijen=1, max_rijen=5,
             toelichting="zacht: de similarity-index ontbreekt vlak na een GraphDB-herstart; leeg terwijl "
                         "de index er is, betekent dat de Turtle niet gelezen wordt"),
    Controle("search_wetgeving", {"query": "aansprakelijk", "limit": 5}, min_rijen=2, max_rijen=5,
             toelichting="max 5 want limit=5; meer betekent dat een knoop meerdere types matcht"),
    Controle("search_wetgeving", {"query": "bestuurder", "veld": "definieertBegrip", "limit": 5},
             hard=False, max_rijen=5,
             toelichting="veldgericht zoeken; leeg = het veld is niet geïndexeerd"),
    Controle("get_artikel", {"bwb_id": IW, "artikel": "36"}, min_rijen=8,
             toelichting="acht leden"),
    Controle("get_lid", {"bwb_id": IW, "artikel": "2", "lid": "1"},
             toelichting="definitielid – moet zijn ONDERDELEN meeleveren"),
    Controle("get_lid", {"bwb_id": AWB, "artikel": "5:2", "lid": "1"},
             toelichting="artikelnummer MET dubbele punt; 570 van de 572 Awb-artikelen hebben er een"),
    Controle("get_bepaling", {"bwb_id": LEIDRAAD, "nummer": "25.1"}, min_rijen=15,
             toelichting="container zonder eigen tekst; moet zijn 15 subdivisies noemen"),
    Controle("get_context", {"bwb_id": IW, "artikel": "36"}, min_rijen=10,
             toelichting="moet ook de bevat-door-tak vullen"),
    Controle("get_context", {"bwb_id": LEIDRAAD, "nummer": "25.1"},
             toelichting="het divisie-pad"),
    Controle("follow_verwijzingen", {"bwb_id": IW, "artikel": "36"}, min_rijen=5,
             toelichting="verwijzingen hangen aan de LEDEN; op het artikel alleen waren het er 0"),
    Controle("verwijst_naar_deze", {"bwb_id": IW, "artikel": "36"}, min_rijen=20,
             toelichting="inkomende citaties op bepalingniveau"),
    Controle("referenced_by", {"bwb_id": IW, "artikel": "36"}, hard=False),
    Controle("omgeving", {"bwb_id": IW, "artikel": "36"}, min_rijen=5, volledig=True,
             tel=lambda d: sum(1 for r in d["resultaten"] if r.get("telling")),
             toelichting="X2b: per soort een telling; art. 36 IW heeft leden, verwijzingen in en uit, een beleidsregel "
                         "(Leidraad 36) en een wijziging – minder dan vijf soorten met iets betekent een kapotte soort"),
    Controle("omgeving", {"bwb_id": IW, "artikel": "25", "soorten": ["beleidsregels"]}, min_rijen=1,
             toelichting="X2b, BK-05: de Leidraad Invordering 2008 art. 25 noemt art. 25 IW"),
    Controle("inhoudsopgave", {"bwb_id": IW}, min_rijen=12, max_rijen=12, volledig=True,
             tel=lambda d: sum(1 for r in d["resultaten"] if r.get("soort") == "Hoofdstuk"),
             toelichting="de IW heeft twaalf hoofdstukken en past VOLLEDIG in één resultaat; méér "
                         "betekent type-inflatie of een structuurdeel met meerdere ouders"),
    Controle("inhoudsopgave", {"bwb_id": IW}, min_rijen=120, volledig=True,
             tel=lambda d: len({n for r in d["resultaten"] if "nummers" in r for n in r["nummers"].split(", ")}),
             toelichting="alle artikelen van de IW staan er met hun eigen nummer in (133 op 7 okt 2026); "
                         "minder betekent dat de boom delen mist"),
    Controle("inhoudsopgave", {"bwb_id": LEIDRAAD}, min_rijen=10, volledig=False,
             toelichting="~800 divisies met eigen titel passen niet in één resultaat: het bovenste "
                         "niveau wordt gepagineerd, met een vervolg"),
    Controle("zoek_opbouw", {"onderwerp": "invordering", "bwb_id": IW}, min_rijen=5, max_rijen=8,
             tel=lambda d: sum(1 for r in d["resultaten"] if r.get("soort") == "Hoofdstuk"),
             toelichting="de IW-hoofdstukken II, III, V, VII en VIIbis dragen invordering in hun opschrift; "
                         "minder betekent dat stam of samenstelling ('Dwanginvordering') gemist wordt"),
    Controle("overzicht_onderwerp", {"onderwerp": "invordering", "bwb_id": IW}, min_rijen=5, max_rijen=5,
             volledig=True,
             tel=lambda d: sum(1 for r in d["resultaten"] if r.get("deel", "").startswith("Hoofdstuk")),
             toelichting="de IW heeft vijf hoofdstukken met invordering in het opschrift (II, III, V, VII, VIIbis); "
                         "art. 31 en 63 vallen daarbinnen en tellen niet als 'ook genoemd'"),
    Controle("zoek_definitie", {"term": "bestuurder"},
             toelichting="bwb:definieertBegrip – nieuw ontsloten"),
    Controle("grondslagen", {"bwb_id": LEIDRAAD}, hard=False,
             toelichting="WTI-verrijking; leeg als BWB_IMPORT_WTI uit stond"),
    Controle("geldigheid", {"bwb_id": IW, "artikel": "36"}, max_rijen=1,
             toelichting="één bepaling is één rij; meer betekent dat de dossiers niet op de bepaling aansluiten "
                         "(13 nov 2026: 974 rijen, elk met de dossiers van een andere bepaling)"),
    Controle("geldigheid", {"bwb_id": IW, "artikel": "36", "lid": "4"}, max_rijen=1,
             toelichting="een lid: de dossiers en de inwerkingtredingsbron van het artikel erboven"),
    Controle("geldigheid", {"bwb_id": IW}, max_rijen=1, toelichting="de regeling als geheel"),
    Controle("bijlagen", {"bwb_id": AWB}, min_rijen=3,
             toelichting="de Awb heeft drie bijlagen; de IW geen – dáárom niet de IW"),
    Controle("bijlagen", {"bwb_id": UITVOERINGSREGELING, "nummer": "artikel 1cb"}, hard=False,
             toelichting="bijlage ZONDER nummer, alleen op label te vinden"),
    Controle("resolve_begrip", {"term": "invordering"}, hard=False,
             toelichting="SKOS-thesaurus; leeg als de WTI-import uit stond"),
)


def _rijen(resultaat: str, c: Controle | None = None) -> int:
    """Aantal rijen: uit het resultaatcontract (of wat `c.tel` telt), anders uit SPARQL-TSV; -1 als
    het geen van beide is."""
    data = is_contract(resultaat)
    if data is not None:
        return c.tel(data) if c is not None and c.tel is not None else len(data["resultaten"])
    try:
        return len(parse_select(resultaat))
    except Exception:  # noqa: BLE001 – de smoke mag nooit op zijn eigen parser stuklopen
        return -1


# Hoe lang de smoke wacht tot de graaf bruikbaar is, en hoeveel regelingen hij dan verwacht.
# Zie `_wacht_op_graaf` voor het waarom.
#
# Ruim bemeten omdat een import minuten kan duren; wachten kost niets als de graaf al staat, want
# dan slaagt de eerste peiling meteen. Met EVAL_GRAAF_WACHT_SECONDEN per omgeving bij te stellen.
#
# Een HTTP 400 van een ontbrekende MCP-handshake gaat door geen enkele wachttijd over; langer
# wachten helpt daar niet. Zie `_wacht_op_graaf`.
GEREED_SECONDEN = float(os.getenv("EVAL_GRAAF_WACHT_SECONDEN") or 900)
GEREED_REGELINGEN = 5
# Hoe vaak dezelfde fout mag terugkomen voor de lus concludeert dat wachten niet gaat helpen. Drie:
# genoeg om een eenmalige hik (een herstartende container, een verbroken verbinding) uit te zitten,
# weinig genoeg om niet het hele budget op te maken aan een fout die structureel is.
_HERHALINGEN_GENOEG = 3


def _wacht_op_graaf(graph: Any, seconden: float | None = None) -> str:
    """Wacht tot de graaf antwoordt én gevuld is. Geeft "" terug als dat lukt, anders de reden.

    Waarom dit er is. Een `deploy` start automatisch de importjob, en tijdens een import antwoordt
    GraphDB prima terwijl er wetten ontbreken. Een smoke die dán meet, meet een halve graaf en meldt
    lege uitkomsten als defecten. Dat is precies wat een controle niet mag doen: wie vals alarm slaat
    wordt genegeerd, en dan bewaakt hij niets meer.

    **Antwoorden is niet genoeg — hij moet ook gevuld zijn, en niet meer veranderen.** Daarom telt
    pas een tweede peiling met hetzelfde aantal als "gereed"; dat kost één wachtronde op een graaf
    die al staat.

    **Maar wachten helpt alleen tegen iets dat overgaat.** Een graaf die vult verándert zijn antwoord
    (0 → 3 → 7 regelingen); een kapotte verbinding herhaalt zichzelf woordelijk. Blijft dezelfde fout
    zich `_HERHALINGEN_GENOEG` keer voordoen, dan stopt hij en zegt hij dat.

    Dat onderscheid ontbrak, en het kostte vier eval-runs. De smoke sloeg de MCP-handshake over —
    `make_graph()` levert een client, `agent.py` en `api/main.py` riepen `initialize()` aan en deze
    module niet — waarop GraphDB élke tool-aanroep met HTTP 400 weigerde. Die 400 las de lus als
    "nog niet gereed", dus wachtte hij eerst 180 en later 900 seconden op een toestand die niet kon
    intreden, terwijl de graaf gezond was en de annotatieruns er daarna 10/10 op haalden. De
    handshake zit nu in `MCPClient` zelf; deze rem is er voor de vólgende fout van die soort.

    Wat de stabiliteitseis níét vangt: een herimport over een al gevulde graaf, waar het aantal
    regelingen de hele tijd op zeven blijft staan terwijl de named graphs één voor één worden
    vervangen. Daarvoor blijft de waarschuwing in `azure-infra.yml` de eerste verdediging — draai
    `eval` niet vlak na een `deploy`.
    """
    # De default op AANROEPtijd lezen, niet in de signatuur: anders staat de waarde bij het
    # importeren vast en heeft een test die hem verkort geen effect (die liep dan drie minuten).
    seconden = GEREED_SECONDEN if seconden is None else seconden
    begin = time.monotonic()
    wacht = 5.0
    laatste = "geen antwoord"
    vorige: int | None = None
    zelfde_fout = 0
    while time.monotonic() - begin < seconden:
        try:
            aantal = len(parse_select(graph.sparql(queries.list_regelingen())))
            if aantal >= GEREED_REGELINGEN and aantal == vorige:
                return ""
            laatste = (f"graaf antwoordt maar bevat pas {aantal} regelingen"
                       if aantal < GEREED_REGELINGEN
                       else f"graaf vult nog ({vorige} -> {aantal} regelingen)")
            vorige = aantal
            zelfde_fout = 0
        except Exception as exc:  # noqa: BLE001 – een fout is hier "nog niet gereed", tenzij hij blijft
            # De VOLLEDIGE tekst, niet afgekapt: de vorige versie sneed op 120 tekens en dat is
            # precies waar de oorzaak begon. Vier runs lang stond er een stukje XML-stacktrace
            # zonder de melding erin.
            nieuw = f"{type(exc).__name__}: {exc}"
            zelfde_fout = zelfde_fout + 1 if nieuw == laatste else 1
            laatste = nieuw
            vorige = None  # na een fout begint het tellen opnieuw
            if zelfde_fout >= _HERHALINGEN_GENOEG:
                return (f"graaf niet bereikbaar – dezelfde fout {zelfde_fout}x achtereen, wachten "
                        f"helpt hier niet ({laatste})")
        time.sleep(wacht)
        wacht = min(wacht * 1.5, 20.0)
    return f"graaf niet gereed na {int(seconden)}s ({laatste})"


def draai(settings: Settings) -> tuple[list[dict[str, Any]], bool]:
    graph = make_graph(settings)
    reden = _wacht_op_graaf(graph)
    if reden:
        # Eén regel, geen 21 valse defecten. Niet gemeten is iets anders dan gezakt.
        graph.close()
        return ([{
            "tool": "graaf-gereed", "args": {}, "rijen": -1, "hard": True, "ok": False,
            "fout": "", "reden": reden, "niet_gemeten": True,
            "toelichting": "de smoke is niet uitgevoerd — draai `eval` niet vlak na een `deploy`, "
                           "de importjob is dan nog bezig",
        }], False)
    uitkomsten: list[dict[str, Any]] = []
    geslaagd = True
    try:
        for c in CONTROLES:
            resultaat = tools.dispatch(c.tool, graph, dict(c.args), settings)
            fout = resultaat.startswith(f"Fout bij tool '{c.tool}'")
            rijen = _rijen(resultaat, c)
            oordeel = _beoordeel(c, resultaat, rijen, fout)
            geslaagd = geslaagd and oordeel["ok"]
            uitkomsten.append({"tool": c.tool, "args": c.args, "rijen": rijen, "hard": c.hard,
                               "toelichting": c.toelichting, **oordeel})
        uitkomsten.append(_structuurintegriteit(graph))
        geslaagd = geslaagd and uitkomsten[-1]["ok"]
    finally:
        graph.close()
    return uitkomsten, geslaagd


def _beoordeel(c: Controle, resultaat: str, rijen: int, fout: bool) -> dict[str, Any]:
    """Te weinig én te veel rijen zijn allebei een bevinding.

    "Niet leeg" is een te zwakke eis. Een cartesisch product over meerwaardige velden, of een
    knoop die door zijn superklassen meerdere keren matcht, levert méér rijen op dan er antwoorden
    zijn — en dat glipt door een leegte-controle heen. Beide defecten zaten er live in.
    """
    if fout:
        return {"ok": not c.hard, "fout": resultaat[:200], "reden": "tool gaf een fout"}
    if rijen < c.min_rijen:
        return {
            "ok": not c.hard,
            "fout": "",
            "reden": f"te weinig rijen: {rijen} < {c.min_rijen} verwacht",
        }
    if c.max_rijen is not None and rijen > c.max_rijen:
        # Te veel is ALTIJD hard: het is nooit een eigenschap van de data maar van de query.
        return {"ok": False, "fout": "", "reden": f"te veel rijen: {rijen} > {c.max_rijen}"}
    data = is_contract(resultaat)
    if data is not None:
        if len(resultaat) > BUDGET:
            return {"ok": False, "fout": "", "reden": f"resultaat te groot: {len(resultaat)} > {BUDGET} tekens"}
        if not data["volledig"] and "vervolg" not in data:
            return {"ok": False, "fout": "", "reden": "onvolledig zonder vervolg"}
        if c.volledig is not None and data["volledig"] is not c.volledig:
            return {"ok": not c.hard, "fout": "", "reden": f"volledig={data['volledig']}, verwacht {c.volledig}"}
    return {"ok": True, "fout": "", "reden": ""}


def _structuurintegriteit(graph: Any) -> dict[str, Any]:
    """Geen structuurdeel mag meer dan één ouder hebben.

    Dit is de guard op IRI-collisie: draagt de sleutel van een structuurdeel alleen het laatste
    jci-segment, dan vallen afdelingen en paragrafen met hetzelfde nummer samen.
    Zo'n node draagt de titels, ouders én artikelen van meerdere afdelingen tegelijk — een verkeerde
    inhoudsopgave, en artikelen die aan de verkeerde afdeling hangen.

    Alleen tegen echte data te meten, vandaar hier en niet in de unit-tests.
    """
    sparql = queries.PREFIXES + f"""SELECT (COUNT(*) AS ?aantal) WHERE {{
  {{ SELECT ?s (COUNT(DISTINCT ?p) AS ?ouders) WHERE {{
      ?s a ?t .
      FILTER(?t IN (bwb:Hoofdstuk, bwb:Titeldeel, bwb:Afdeling, bwb:Paragraaf))
      FILTER(STRSTARTS(STR(?s), "{queries.NS}"))
      ?p {queries.BEVAT} ?s .
    }} GROUP BY ?s HAVING(COUNT(DISTINCT ?p) > 1) }}
}}"""
    try:
        rijen = parse_select(graph.sparql(sparql))
        aantal = int(rijen[0].get("aantal", "0")) if rijen else 0
    except Exception as exc:  # noqa: BLE001
        return {"tool": "structuurintegriteit", "args": {}, "rijen": -1, "hard": True,
                "ok": False, "fout": str(exc)[:200], "reden": "meting mislukt",
                "toelichting": "geen structuurdeel mag meer dan één ouder hebben"}
    return {
        "tool": "structuurintegriteit", "args": {}, "rijen": aantal, "hard": True,
        "ok": aantal == 0, "fout": "",
        "reden": "" if aantal == 0 else f"{aantal} structuurdelen met meer dan één ouder",
        "toelichting": "IRI-collisie: gelijk genummerde afdelingen/paragrafen zijn samengevallen",
    }


def rapporteer(uitkomsten: list[dict[str, Any]], geslaagd: bool) -> None:
    print("\n=== RETRIEVAL-SMOKE (elke graaftool één keer tegen de echte graaf) ===\n")
    if len(uitkomsten) == 1 and uitkomsten[0].get("niet_gemeten"):
        u = uitkomsten[0]
        print(f"NIET GEMETEN — {u['reden']}\n  {u['toelichting']}")
        return
    print(f"{'':2} {'tool':22} {'rijen':>6}  argumenten")
    for u in uitkomsten:
        vlag = "ok" if u["ok"] else "XX"
        args = ", ".join(f"{k}={v}" for k, v in u["args"].items())
        print(f"{vlag:2} {u['tool']:22} {u['rijen']:>6}  {args}")
        if u["fout"]:
            print(f"      fout: {u['fout']}")
        if not u["ok"]:
            print(f"      {u.get('reden', 'onverwacht resultaat')}. {u['toelichting']}")
    hard = sum(1 for u in uitkomsten if u["hard"])
    print(f"\n{sum(1 for u in uitkomsten if u['ok'])}/{len(uitkomsten)} in orde "
          f"({hard} harde controles). Eindoordeel: {'GESLAAGD' if geslaagd else 'GEZAKT'}")
    print("\nEen lege HARDE controle betekent dat een tool syntactisch werkt maar niets matcht – "
          "dezelfde stille fout als bwb:bevat. Controleer het predicaat, de scope en het pad.")


def main() -> None:
    from eval.run_eval import _laad_env

    _laad_env()
    uitkomsten, geslaagd = draai(Settings.from_env())
    rapporteer(uitkomsten, geslaagd)
    sys.exit(0 if geslaagd else 1)


if __name__ == "__main__":
    main()
