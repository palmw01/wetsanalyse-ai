"""Bepalingen bij één deelvraag (F3f, zoeken en rangschikken nov 2026): de index op de termen van de deelvraag
(`kandidatenpool`) en de vaste rangschikking (`bepaling_opties`), zonder model. Dezelfde functie bedient de intake
en de methode `deelvraag` van de bronnenrun (`bronnen_vinden`)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from collections.abc import Sequence
from typing import Any

from .bepaling_namen import _benoem, bwb_van as _bwb, rijen as _rijen
from .graph import queries
from .ports import GraphPort
from .zoektermen import _raakt, kop_raakt, lemmas, onderwerp_van_deelvraag, splitsingen, uitsluiting_gewicht, zoektermen

logger = logging.getLogger(__name__)


#: Hoeveel zoektermen van een deelvraag de query krijgt, en hoeveel dossiertermen meewegen.
MAX_TERMEN = 6
MAX_DOSSIERTERMEN = 12
#: Per regeling en per lijst de treffers van de index; daarbinnen kiest de rangschikking.
MAX_TREFFERS = 50
#: Wat buiten de afbakening lijkt te vallen staat achteraan, hoogstens zoveel extra.
MAX_BUITEN = 2
#: Met `verwijzingen`: van zoveel sterkste opties volgt de code de verwijzingen, en zoveel verwezen bepalingen komen erbij.
MAX_VERWIJZEND = 3
MAX_VERWEZEN = 3
VERWEZEN_TEKST = "verwezen vanuit {vanuit}"
MAX_PER_DEELVRAAG = 8
BUITEN_TEKST = "valt mogelijk buiten de afbakening"
#: De knooptypes die een bepaling kunnen zijn. Een divisie is de bepaling van een beleidsregel (de Leidraad).
SOORTEN = ("Lid", "Artikel", "Onderdeel", "Divisie")
#: De constante van Reciprocal Rank Fusion (Cormack e.a., 2009): de gangbare waarde, niet op een set afgestemd.
RRF_K = 60
#: Hoeveel bepalingen er per query hun plek in de opbouw krijgen.
PLAATS_PER_QUERY = 100
#: Over hoeveel kandidaten het belang van verwijzingen gaat: deze factor × de grens, de voorlopige top op de fusie.
MAX_BELANG_FACTOR = 3
#: De dossiervelden waaruit de dossiertermen komen; met `dossier_velden` ook aanleiding en doel.
DOSSIERVELDEN = ("analysevraag", "praktijkvoorbeeld", "context")
DOSSIERVELDEN_ALLE = (*DOSSIERVELDEN, "aanleiding", "doel")
#: Met `beurt_sterk`: het deel van de beste fusiescore dat de beste kandidaat van een regeling minstens haalt om om de
#: beurt mee te doen. Vooraf vastgelegd (plan Termijnen, stap 1b), niet afgestemd op een set: de helft.
AANDEEL_STERK = 0.5
#: Met `definitie_brug`: hoeveel termen van de deelvraag een definitietekst moet raken, en hoeveel woorden erbij komen.
MIN_BRUGWOORDEN = 2
MAX_BRUGTERMEN = 2
#: Hoeveel treffers de similarity-index per deelvraag geeft, vóór het filter op de regelingen.
MAX_GELIJKENIS = 40


@dataclass(frozen=True)
class Zoekprofiel:
    """Wat het zoeken en rangschikken doet (meetlogboek `bronselectie-2026-11-03`). Elke vlag is één ingreep,
    zodat de meting ze apart kan uitzetten; de standaard is wat op de ontwikkelset hielp.

    - `per_term`: per term een eigen lijst uit de index, naast de lijst op alle termen samen. Op één
      OR-query vulde een gewoon woord ("termijn") de 50 treffers, en viel een lid dat alleen dat woord
      draagt (Awb 6:8 lid 1) buiten de pool;
    - `samenstelling`: een samenstelling zoekt ook op haar delen ("bezwaar" en "*schrift*"), en de telling
      vouwt een ellips uit, zodat "bezwaar- of beroepschrift" het "bezwaarschrift" van de vraag raakt;
    - `lemma`: het lemma van een vervoegd woord zoekt mee ("ingediend" → "indienen"). Standaard **uit**: op de
      ontwikkelset hielp het niet (recall gelijk, recall nodig lager) en het laadt spaCy in de intake;
    - `divisies`: ook de divisies van een beleidsregel zijn bepalingen, en een onderdeel telt voor de bepaling
      waarin het volgens de graaf staat (`bwb:inBepaling`), niet volgens zijn IRI;
    - `kop_overal`: elke kandidaat krijgt de kop van zijn deel, niet alleen de voorlopige top;
    - `fusie`: rangschikken met RRF over de lijsten, in plaats van het aantal geraakte woorden;
    - `per_regeling`: de plaatsen op het kaartje gaan om de beurt naar de regelingen, de hoogste soort eerst
      (`overzicht.RANG`: wet vóór AMvB vóór ministeriële regeling vóór beleidsregel), en binnen een regeling
      in de volgorde van de fusie. Een beleidsregel met lange divisies raakt meer lijsten dan een lid van de
      wet en vulde zo het hele kaartje (meetlogboek `bronselectie-2026-11-03`);
    - `lengte`: de bijdrage van de indexlijsten wordt gedempt naar de lengte van de bepaling (de wortel van
      mediaan/lengte, hoogstens 1), zodat een lange divisie niet wint omdat ze veel woorden bevat. Standaard
      **uit**: op de invorderbaarheidsset kostte het recall (0,33 → 0,22).

    Het dossier zoekt mee (meetlogboek `bronselectie-2026-11-04-dossier`). Zonder deze vlaggen weegt het alleen als
    één lijst op het aantal geraakte dossiertermen, uit analysevraag, praktijkvoorbeeld en context. Alle vier zijn
    gemeten op drie ontwikkelsets en één blinde set, en alle vier staan **uit**, want geen ervan won:

    - `dossier_velden`: de dossiertermen komen ook uit de aanleiding en het doel. Dit veranderde niets, ook niet op
      de blinde set, de enige met aanleiding en doel;
    - `dossier_lijsten`: elke dossierterm is een eigen lijst uit de index, per regeling, in de pool en in de fusie
      (in plaats van de ene lijst op aantal). Het filter blijft: een optie raakt een deelvraagterm (spoor K).
      De pool groeide (blind 0,33 → 0,54), maar de dossierlijsten verdrongen de opties van de deelvraag
      (recall nodig 0,10 → 0,05) en de kaartjes gingen meer op elkaar lijken;
    - `dossier_omgeving`: het dossier wijst de omgeving aan (het artikel, of de eerste divisie van een
      beleidsregel), de deelvraag de bepaling daarin. De omgevingen staan in een lijst op de dossiertermen die
      ze raken, gewogen naar hun zeldzaamheid in de pool (idf), en een kandidaat krijgt de rang van zijn
      omgeving. Het effect wisselde per set: bestuurdersaansprakelijkheid 0,22 → 0,28, bezwaar 0,53 → 0,40,
      blind gelijk;
    - `gelijkenis`: de similarity-index (`bwb_similarity`) op de deelvraag met het praktijkvoorbeeld is een
      extra lijst, binnen de regelingen van het werkgebied. Een treffer daarvan telt als raak aan de deelvraag,
      ook zonder haar woorden. Een haperende index kost alleen die lijst. Van de 40 treffers vallen er bijna
      geen binnen de regelingen, en die gaan over iets anders. Als brug over de woordenkloof is de index te zwak.

    Uit de E2E-test Rekeningafspraken (16 nov 2026, B-2; plan centrale agent na A6, PR E). `verwijzingen` staat **aan**
    sinds stap 8 van het plan Termijnen (16 nov 2026: beter op vier van de zes ontwikkelsets, gelijk op de blinde set
    Verrekening); `onderscheidend` staat uit:

    - `verwijzingen`: de sterkste opties (`MAX_VERWIJZEND`) brengen mee waar ze naar verwijzen, diepte 1 en binnen de
      regelingen van het werkgebied, hoogstens `MAX_VERWEZEN` extra, met de herkomst in de omschrijving. Bij DV1 vond
      Lex Uitv.reg. Iw art. 40ca lid 1, dat naar Iw 7a verwijst, en niet 7a zelf. `verwijzing_uit` van de
      bronverkenner vertrekt alleen vanuit de kern, en bij de eerste deelvraag is er nog geen kern;
    - `onderscheidend`: een term die in elke deelvraag van het werkgebied staat (het onderwerp), zoekt niet als
      deelvraagterm maar rangschikt als dossierterm, zolang de deelvraag een eigen term overhoudt. Dezelfde bepalingen
      stonden bij vier of vijf deelvragen. De deelvragen komen uit `dossier["deelvragen"]`.
    """
    per_term: bool = True
    samenstelling: bool = True
    lemma: bool = False
    divisies: bool = True
    kop_overal: bool = True
    fusie: bool = True
    per_regeling: bool = True
    lengte: bool = False
    dossier_velden: bool = False
    dossier_lijsten: bool = False
    dossier_omgeving: bool = False
    gelijkenis: bool = False
    verwijzingen: bool = True
    onderscheidend: bool = False
    #: Het plan bronselectie bij Termijnen (`docs/architectuur/onderzoek-bronselectie-termijnen-2026-11.md`). Stap 8 (16 nov
    #: 2026, `docs/architectuur/metingen/bronselectie-2026-11-16-blind/`) zette `termen_idf`, `overzicht_streng` en
    #: `brug_omschrijving` **aan**: samen met `verwijzingen` op geen ontwikkelset en niet op de blinde set slechter, met
    #: minder ruis. De andere staan uit: geen effect (`beurt_sterk`), slechter op een set (`woorden_voor_pool`,
    #: `vraagvorm_eigen_woord`, `stam_heel`), of nog niet blind gemeten (`definitie_brug`).
    #:
    #: - `termen_idf` (stap 1a, O6): de vulwoorden van een vraag (`zoekvragen.LEGE_WOORDEN`, `METHODEWOORDEN`) zoeken
    #:   niet, en heeft een deelvraag meer termen dan `MAX_TERMEN`, dan zoeken de termen die in de regelingen het
    #:   zeldzaamst zijn (`termen_op_zeldzaamheid`), niet de eerste in de zin. Een term die er nergens staat, gaat
    #:   achteraan: hij vindt niets.
    termen_idf: bool = True
    #: - `beurt_sterk` (stap 1b, O7): om de beurt krijgen alleen de regelingen een plaats waarvan de beste kandidaat
    #:   minstens `AANDEEL_STERK` haalt van de beste score over alle regelingen; de kandidaten van de andere staan erna,
    #:   op hun score. Met zes regelingen in het zoekbereik kreeg anders elke regeling een plaats, ook zonder sterke
    #:   treffer. Alleen met `per_regeling` en `fusie`.
    beurt_sterk: bool = False
    #: - `woorden_voor_pool` (stap 1, O1): met een gekozen gebeurtenis verdringt een treffer van de woordenroute (deze
    #:   functie) een optie uit de pool die geen eigen woord van de deelvraag raakt, alleen een brugwoord of de bonus van
    #:   de vraagvorm (`zoekvragen.samen_met_woorden`). Een brede gebeurtenis ("invordering") filterde zo niets meer en
    #:   nam alle plaatsen.
    woorden_voor_pool: bool = False
    #: - `vraagvorm_eigen_woord` (stap 2, O2): de bonus van de vraagvorm (`zoekvragen.opties_bij_deelvraag`) geldt alleen
    #:   als de kandidaat ook een eigen woord van de deelvraag raakt, en "Wat is …" (zoekvraag d) beloont alleen een
    #:   definitie of invulling (`zoekvragen.DEFINITIE_SIGNALEN`), niet elke subdivisie van een beleidsregel.
    vraagvorm_eigen_woord: bool = False
    #: - `overzicht_streng` (stap 3, O5): de bronnenrun draait het overzicht niet als het werkgebied deelvragen heeft (die
    #:   zijn het vertrekpunt), gebruikt zonder deelvragen de naam alleen als die meer dan één inhoudswoord heeft, en geeft
    #:   wat het overzicht vindt de rol *aanverwant* in plaats van *kern* (`bronnen_vinden`).
    overzicht_streng: bool = True
    #: - `stam_heel` (stap 4, O3): een term van meer dan acht letters raakt een tekst op zijn hele stam of op zijn kern (een
    #:   slotdeel dat er als woord in staat), niet op zijn eerste acht letters (`zoektermen.raakt_heel`): de telling, de
    #:   dossiertermen en het gewicht in de pool. De index zoekt even breed.
    stam_heel: bool = False
    #: - `brug_omschrijving` (stap 5, O4): brugwoorden voor een woord dat in de pool ontbreekt, komen alleen uit een zin die
    #:   het woord omschrijft ("X is …"), niet uit elke zin die het noemt (`zoekvragen.brugtermen`). En staat zo'n woord
    #:   niet in het zoekbereik maar wel in een andere regeling van de graaf, dan noemt Lex die regeling
    #:   (`zoekvragen.regelingen_met_woord`, de melding in `bronselectie._kloof`).
    brug_omschrijving: bool = True
    #: - `definitie_brug` (stap 6, O4): een definitie in de regelingen (`bwb:definieertBegrip`) waarvan de tekst minstens
    #:   `MIN_BRUGWOORDEN` termen van de deelvraag raakt, brengt de woorden van haar begrip mee als zoekterm, hoogstens
    #:   `MAX_BRUGTERMEN` (`definitie_bruggen`): "een voorlopige aanslag tot een negatief bedrag … wordt aangeduid als
    #:   voorlopige teruggaaf" geeft bij "negatieve voorlopige aanslag" de term "teruggaaf". De wet is zo zelf de brug.
    definitie_brug: bool = False
    #: - `model_kiest` (proef na de pilot LB3 van Lex Bench, 17 nov 2026): de index vindt ongeveer de helft van de
    #:   bepalingen die het team nodig vindt, maar de rangschikking in code houdt er weinig van over. Met deze vlag
    #:   verzamelt de code per deelvraag tot `deelvraag_keuze.MAX_KANDIDATEN` kandidaten uit de pool en de woordenroute,
    #:   en kiest één modelstap (`Rol.DEELVRAAG_KEUZE`) er hoogstens `MAX_PER_DEELVRAAG` uit: het model wijst aan, de code
    #:   neemt iri en tekst over. Standaard **aan** sinds de meting `bronselectie-2026-11-17-model` (op alle tien sets
    #:   minstens gelijk op recall nodig, precisie overal hoger; ~6,5k tokens per deelvraag). Werkt alleen met een model in
    #:   de run (`bronnen_vinden.vind(llm=)`); zonder kiest de code. Met deze vlag geeft dezelfde vraag niet meer zeker
    #:   dezelfde opties.
    model_kiest: bool = True
    #: - `wetstermen` (proef tegen de woordenkloof, 17 nov 2026, meting `bronselectie-2026-11-17-drie-rondes`: 36 van de 172
    #:   nodige bepalingen vond de index helemaal niet): één modelstap per deelvraag (`Rol.WETSTERMEN`,
    #:   `wetstermen.wetstermen`) vertaalt de deelvraag met het dossier naar zoektermen in de taal van de wet; de code
    #:   houdt alleen woorden die in het zoekbereik voorkomen, hoogstens `wetstermen.MAX_WETSTERMEN`. Ze zoeken als eigen
    #:   termen in de index (`kandidatenpool(wetstermen=)`) en raken de pool rond de gebeurtenis
    #:   (`zoekvragen.opties_bij_deelvraag(wetstermen=)`). Het model typt geen bepaling. Standaard **aan** sinds de meting
    #:   `bronselectie-2026-11-17-wetstermen-werkgebied` (kandidaten 93 → 122 van 172, gekozen 78 → 109, verkeerde
    #:   deelvraag 14 → 12; ~1,3k tokens per deelvraag). Werkt alleen met een model in de run, zoals `model_kiest`.
    wetstermen: bool = True
    #: - `menging` (proef, 17 nov 2026): hoe `deelvraag_keuze.kandidaten` de woordenroute en de pool rond de gebeurtenis
    #:   samenvoegt. `afwisselend` neemt om de beurt de volgende uit elke lijst; `rrf` rangschikt op de som van
    #:   1/(`deelvraag_keuze.RRF_K` + plaats) over beide lijsten, zodat een bepaling die beide lijsten vinden voorgaat.
    #:   Meting `bronselectie-2026-11-17-werkgebied-met-wetstermen`: 41 van de 172 nodige bepalingen werden gevonden maar
    #:   haalden de 80 kandidaten niet. Standaard `afwisselend`: eerst meten. `woorden_2` en `woorden_3` (18 nov 2026)
    #:   geven de woordenroute twee of drie plekken per plek van de pool (ketenmeting: zes nodige bepalingen stonden in de
    #:   woordenroute vóór plaats 80 maar haalden de lijst niet).
    menging: str = "afwisselend"
    #: - `belang` (proef, 17 nov 2026): het belang van verwijzingen als extra lijst in de fusie: hoe vaak tekstdelen
    #:   van buiten het artikel naar de bepaling (bij een lid: haar artikel) verwijzen (`queries.inkomend_aantal`), als
    #:   rang over de voorlopige top (`MAX_BELANG_FACTOR` × de grens). De signalenmeting
    #:   (`bronselectie-2026-11-17-signalen`) vond dat de sterkste knop na de vertaling, licht gedoseerd; de
    #:   rangdiagnose (`bronselectie-2026-11-17-rangschikking`) zag 27 van de 49 gemiste nodige bepalingen in de
    #:   woordenroute op plaats 81–400. Alleen met `fusie`. Standaard **aan** sinds `bronselectie-2026-11-18-belang` en
    #:   `-belang-model` (gepaard, dezelfde wetstermen): op de lijst 120 → 125 van 172, gekozen 104 → 107, op geen set
    #:   lager; geen tokens, één graafvraag per honderd kandidaten.
    belang: bool = True
    #: De afbakening per onderdeel lezen (`zoektermen.uitsluitstammen`, 18 nov 2026): per deel van de opsomming één
    #: kernwoord, tegen het onderwerp van het werkgebied. Uit: elk woord van de zin is een stam
    #: (`zoektermen.uitsluitstammen_woorden`, de lezing van vóór die dag), voor de meting op oude opnames.
    afbakening_onderdelen: bool = True


#: De rangschikking van 21 okt 2026 (F3f), voor de meting.
F3F = Zoekprofiel(per_term=False, samenstelling=False, lemma=False, divisies=False, kop_overal=False, fusie=False,
                  per_regeling=False, verwijzingen=False, termen_idf=False, overzicht_streng=False,
                  brug_omschrijving=False, afbakening_onderdelen=False)
STANDAARD_PROFIEL = Zoekprofiel()


def _term_lucene(term: str, lemma: str, profiel: Zoekprofiel) -> str:
    delen = [queries._lucene_term(term)]
    if profiel.lemma and lemma:
        delen.append(queries._lucene_term(lemma))
    if profiel.samenstelling:
        delen += [f"({x} AND *{y}*)" for x, y in splitsingen(term)]
    return "(" + " OR ".join(delen) + ")" if len(delen) > 1 else delen[0]


def _lucene(termen: list[str], lemma: dict[str, str] | None = None, profiel: Zoekprofiel = F3F) -> str:
    return "tekst:(" + " OR ".join(_term_lucene(w, (lemma or {}).get(w, ""), profiel) for w in termen) + ")"


def _doel_van(iri: str) -> str:
    """Een onderdeel van een wet telt voor zijn lid (of artikel): de analist kiest op lid-niveau. Uit de
    IRI, en dus alleen de terugval: bij een beleidsregel zegt de IRI niet waar een onderdeel staat
    (`…:artikel:9:o:d` hangt onder divisie 9.2) – daar geldt `bwb:inBepaling` (`plekken`)."""
    return iri.split(":o:", 1)[0] if ":id:" not in iri else iri


def _omschrijving(tekst: str, geraakt: list[str]) -> str:
    begin = " ".join((tekst or "").split())
    if len(begin) > 120:
        begin = begin[:120].rsplit(" ", 1)[0] + " …"
    raakt = f"raakt: {', '.join(geraakt)}" if geraakt else ""
    return " · ".join(d for d in (begin, raakt) if d)[:300]


def _poolzoektermen(graph: GraphPort, deelvraag: str | None, dossier: dict[str, Any], regelingen: list[str],
                    profiel: Zoekprofiel, wetstermen: list[str] | None):
    """(vraagtekst, termen, bruggen, wetstermen, gedeelde termen) van `kandidatenpool`; None zonder termen."""
    vraagtekst = onderwerp_van_deelvraag(deelvraag) if deelvraag else ""
    termen = _termen(graph, vraagtekst, regelingen, profiel)
    if not termen:
        vraagtekst = deelvraag or dossier.get("analysevraag") or dossier.get("naam") or ""
        termen = _termen(graph, vraagtekst, regelingen, profiel)
    if not termen:
        return None
    bruggen = definitie_bruggen(graph, termen, regelingen, profiel) if profiel.definitie_brug else {}
    termen = termen + [w for w in bruggen if w not in termen]
    wet = [w for w in wetstermen or [] if w not in termen]
    termen = termen + wet
    gedeeld = gedeelde_termen(termen, dossier.get("deelvragen") or []) if profiel.onderscheidend and deelvraag else []
    termen = [w for w in termen if w not in gedeeld]
    return vraagtekst, termen, bruggen, wet, gedeeld


def _neem(gevonden: dict[str, dict[str, Any]], geraakte_artikelen: set[str], iri: str, tekst: str, soort: str,
          bwb: str, citeertitel: str, lijst: str, rang: int, term: str = "", in_bepaling: str | None = None) -> None:
    """Een treffer bij zijn bepaling in `gevonden`: de tekst, de rang per lijst en de term die hem vond."""
    if not queries.is_bron_iri(iri):
        return
    doel = in_bepaling or _doel_van(iri)
    k = gevonden.setdefault(doel, {"iri": doel, "bwb_id": bwb or _bwb(doel), "citeertitel": citeertitel,
                                   "teksten": [], "eigen": "", "rang": {}, "index_termen": [],
                                   "dossier_index": []})
    if doel == iri and soort != "Onderdeel":
        k["eigen"] = k["eigen"] or tekst
    if tekst and tekst not in k["teksten"]:
        k["teksten"].append(tekst)
    k["rang"][lijst] = min(rang, k["rang"].get(lijst, rang))
    if term and lijst.startswith("dossier:"):
        if term not in k["dossier_index"]:
            k["dossier_index"].append(term)
    elif term and term not in k["index_termen"]:
        k["index_termen"].append(term)
    if ":lid:" in doel:
        geraakte_artikelen.add(doel.split(":lid:", 1)[0])


def _lees_lijst(graph: GraphPort, treffers: list[tuple], soorten: Any, lijst: str, query: str, bwb: str | None,
                term: str = "", soort_van_query: str = "") -> None:
    """De treffers van één zoeklijst, met hun rang in die lijst, achter `treffers`."""
    rang = 0
    for r in _rijen(graph, query):
        if bwb and r.get("bwbId") != bwb:
            continue
        soort = r.get("soort") or soort_van_query
        if soort and soort not in soorten:
            continue
        rang += 1
        treffers.append((r["node"], r.get("tekst", ""), soort, r.get("bwbId", ""), r.get("citeertitel", ""),
                         lijst, rang, term))


def _indextreffers(graph: GraphPort, bereik: list[Any], soorten: Any, termen: list[str], lemma: dict[str, str],
                   profiel: Zoekprofiel, dossiertermen: list[str]) -> list[tuple]:
    """De treffers uit de index per regeling (alle termen, per term, per dossierterm) en de definities van de
    eerste termen. Een haperende graaf werpt; de aanroeper vangt."""
    treffers: list[tuple] = []
    for bwb in bereik:
        for soort in soorten:
            _lees_lijst(graph, treffers, soorten, f"alle:{bwb}:{soort}",
                        queries.fts(_lucene(termen, lemma, profiel), limit=MAX_TREFFERS, bwb_id=bwb, soort=soort),
                        bwb, soort_van_query=soort)
        if profiel.per_term:
            for term in termen:
                _lees_lijst(graph, treffers, soorten, f"term:{bwb}:{term}",
                            queries.fts("tekst:" + _term_lucene(term, lemma.get(term, ""), profiel),
                                        limit=MAX_TREFFERS, bwb_id=bwb), bwb, term)
        if profiel.dossier_lijsten:
            for term in dossiertermen:
                _lees_lijst(graph, treffers, soorten, f"dossier:{bwb}:{term}",
                            queries.fts("tekst:" + _term_lucene(term, "", profiel), limit=MAX_TREFFERS, bwb_id=bwb),
                            bwb, term)
    for term in termen[:4]:
        rang = 0
        for r in _rijen(graph, queries.definities_van(term)):
            if bereik != [None] and r.get("bwbId") not in bereik:
                continue
            rang += 1
            treffers.append((r["node"], r.get("tekst", ""), "Definitie", r.get("bwbId", ""),
                             r.get("citeertitel", ""), f"definitie:{term}", rang, ""))
    return treffers


def kandidatenpool(graph: GraphPort, *, regelingen: list[str], deelvraag: str | None,
                   dossier: dict[str, Any], profiel: Zoekprofiel = STANDAARD_PROFIEL,
                   wetstermen: list[str] | None = None) -> dict[str, Any] | None:
    """Wat de index bij een deelvraag vindt, vóór de rangschikking: per bepaling (lid, artikel zonder
    leden, of divisie) de geraakte teksten en per lijst haar rang, met de termen en het bereik waarmee
    gezocht is. None als er niets te zoeken valt of de graaf hapert. Apart, zodat de meting kan zien wat de
    rangschikking laat vallen.

    De lijsten, per regeling: alle termen samen (per knooptype, zoals sinds F3f) en – met `per_term` – elke
    term apart over alle knooptypes. Een treffer in een lijst van een term is het bewijs dat de bepaling die
    term raakt, met de stemmer van de index in plaats van een eigen telling.

    `wetstermen` (`Zoekprofiel.wetstermen`, uit `wetstermen.wetstermen`) zijn de woorden van de wet bij deze deelvraag:
    ze zoeken als gewone termen mee, na de termen van de deelvraag zelf, en de pool zegt ze in `wetstermen`."""
    if (gezocht := _poolzoektermen(graph, deelvraag, dossier, regelingen, profiel, wetstermen)) is None:
        return None
    vraagtekst, termen, bruggen, wet, gedeeld = gezocht
    velden = DOSSIERVELDEN_ALLE if profiel.dossier_velden else DOSSIERVELDEN
    alle_dossiertermen = zoektermen(" ".join(str(dossier.get(k) or "") for k in velden))[:MAX_DOSSIERTERMEN]
    dossiertermen = list(dict.fromkeys([*gedeeld, *(w for w in zoektermen(" ".join(str(dossier.get(k) or "")
                                                                                  for k in velden))
                                                      if w not in termen)]))[:MAX_DOSSIERTERMEN]
    bereik: list[str | None] = list(dict.fromkeys(r for r in regelingen if r)) or [None]
    lemma = lemmas(vraagtekst, termen) if profiel.lemma else {}
    soorten = SOORTEN if profiel.divisies else SOORTEN[:3]

    try:
        treffers = _indextreffers(graph, bereik, soorten, termen, lemma, profiel, dossiertermen)
    except Exception:  # noqa: BLE001 – een haperende graaf geeft geen opties, geen crash van de intake
        logger.warning("bepalingen zoeken faalde", extra={"categorie": "technisch"}, exc_info=True)
        return None
    if profiel.gelijkenis and deelvraag:
        treffers += _gelijkenis(graph, f"{deelvraag} {dossier.get('praktijkvoorbeeld') or ''}".strip(), bereik,
                                soorten)

    # Een onderdeel telt voor de bepaling waarin het staat – uit de graaf (`bwb:inBepaling`), niet uit zijn IRI.
    bepaling: dict[str, str] = {}
    if profiel.divisies:
        from .plekken import plekken

        onderdelen = [t[0] for t in treffers if t[2] in ("Onderdeel", "Definitie")]
        bepaling = {iri: p["bepaling"] for iri, p in plekken(graph, onderdelen).items() if p.get("bepaling")}
    gevonden: dict[str, dict[str, Any]] = {}
    geraakte_artikelen: set[str] = set()
    for iri, tekst, soort, bwb, citeertitel, lijst, rang, term in treffers:
        _neem(gevonden, geraakte_artikelen, iri, tekst, soort, bwb, citeertitel, lijst, rang, term, bepaling.get(iri))

    return {"termen": termen, "dossiertermen": dossiertermen, "alle_dossiertermen": alle_dossiertermen,
            "bereik": bereik, "gevonden": gevonden, "geraakte_artikelen": geraakte_artikelen, "lemma": lemma,
            "bruggen": bruggen, "wetstermen": wet}


def _termen(graph: GraphPort, tekst: str, regelingen: list[str], profiel: Zoekprofiel) -> list[str]:
    """De zoektermen van een vraag: de eerste `MAX_TERMEN`, of met `termen_idf` de zeldzaamste."""
    if not profiel.termen_idf:
        return zoektermen(tekst)[:MAX_TERMEN]
    from .zoekvragen import LEGE_WOORDEN, METHODEWOORDEN

    termen = [w for w in zoektermen(tekst) if w not in LEGE_WOORDEN and w not in METHODEWOORDEN]
    return termen_op_zeldzaamheid(graph, termen, regelingen, profiel) if len(termen) > MAX_TERMEN else termen


def q_definitie_teksten(lucene: str, regelingen: list[str], limit: int = 20) -> str:
    """De bepalingen van de regelingen die een begrip definiëren en waarvan de tekst de termen raakt."""
    filters = " || ".join(f'STRSTARTS(STR(?node), "{queries.NS}{queries._bwb(b)}")' for b in regelingen if b)
    return queries.PREFIXES + f"""SELECT ?node (SAMPLE(?b) AS ?begrip) (SAMPLE(?tk) AS ?tekst) WHERE {{
  [] a inst:bwb_tekst ; luc:query {queries._lit(lucene)} ; luc:entities ?node .
  ?node bwb:definieertBegrip ?b .
  OPTIONAL {{ ?node bwb:tekst ?tk }}
  {f"FILTER({filters})" if filters else ""}
}} GROUP BY ?node ORDER BY ?node LIMIT {limit}"""


def definitie_bruggen(graph: GraphPort, termen: list[str], regelingen: list[str],
                      profiel: Zoekprofiel) -> dict[str, str]:
    """De woorden van een gedefinieerd begrip waarvan de definitietekst minstens `MIN_BRUGWOORDEN` termen raakt, als
    brugterm → het begrip, hoogstens `MAX_BRUGTERMEN`, in de volgorde van de index. Een woord dat al een term is, komt er
    niet bij. Hapert de graaf, dan geen brug."""
    if len(termen) < MIN_BRUGWOORDEN:
        return {}
    uit: dict[str, str] = {}
    try:
        rijen = _rijen(graph, q_definitie_teksten(_lucene(termen, None, profiel), [r for r in regelingen if r]))
    except Exception:  # noqa: BLE001
        logger.warning("definitiebrug niet gezocht", extra={"categorie": "technisch"}, exc_info=True)
        return {}
    for r in rijen:
        begrip, tekst = r.get("begrip") or "", r.get("tekst") or ""
        if len(_raakt(termen, tekst, profiel.samenstelling)) < MIN_BRUGWOORDEN:
            continue
        for w in zoektermen(begrip):
            if w not in termen and w not in uit and len(uit) < MAX_BRUGTERMEN:
                uit[w] = begrip
    return uit


def q_aantal(lucene: str, regelingen: list[str]) -> str:
    """Hoeveel bepalingen van de regelingen een term raken: de documentfrequentie, voor het onderscheidend vermogen."""
    filters = " || ".join(f'STRSTARTS(STR(?node), "{queries.NS}{queries._bwb(b)}")' for b in regelingen if b)
    return queries.PREFIXES + f"""SELECT (COUNT(DISTINCT ?node) AS ?aantal) WHERE {{
  [] a inst:bwb_tekst ; luc:query {queries._lit(lucene)} ; luc:entities ?node .
  {f"FILTER({filters})" if filters else ""}
}}"""


def termen_op_zeldzaamheid(graph: GraphPort, termen: list[str], regelingen: list[str],
                           profiel: Zoekprofiel) -> list[str]:
    """De `MAX_TERMEN` termen die in de regelingen het minst voorkomen, in de volgorde van de vraag. "Werkt" en
    "aanslag" staan in honderden bepalingen, "betalingstermijnen" in een handvol: zo krijgt het woord dat de deelvraag
    onderscheidt een plaats, ook als het achteraan staat. Een term die nergens staat, gaat achteraan (hij vindt niets).
    Hapert de graaf, dan de eerste `MAX_TERMEN`: een storing kost de keuze, niet het zoeken."""
    aantal: dict[str, int] = {}
    try:
        for w in termen:
            rijen = _rijen(graph, q_aantal("tekst:" + _term_lucene(w, "", profiel), regelingen))
            aantal[w] = int(rijen[0].get("aantal") or 0) if rijen else 0
    except Exception:  # noqa: BLE001
        logger.warning("documentfrequentie niet geteld", extra={"categorie": "technisch"}, exc_info=True)
        return termen[:MAX_TERMEN]
    plek = {w: i for i, w in enumerate(termen)}
    gekozen = sorted(termen, key=lambda w: (aantal[w] == 0, aantal[w], plek[w]))[:MAX_TERMEN]
    return sorted(gekozen, key=plek.__getitem__)


def gedeelde_termen(termen: list[str], deelvragen: list[str]) -> list[str]:
    """De termen van deze deelvraag die in elke deelvraag van het werkgebied staan (het onderwerp), als er dan nog een
    eigen term overblijft; anders geen. Zonder twee of meer deelvragen geen."""
    andere = [set(zoektermen(onderwerp_van_deelvraag(d) or d)) for d in deelvragen if (d or "").strip()]
    if len(andere) < 2:
        return []
    gedeeld = [w for w in termen if all(w in a for a in andere)]
    return gedeeld if len(gedeeld) < len(termen) else []


def q_verwijst_naar(iris: list[str]) -> str:
    """Waar deze bepalingen (en hun onderdelen) naar verwijzen, diepte 1: de doelen in de BWB-namespace."""
    waarden = " ".join(f"<{queries._iri_veilig(i)}>" for i in iris)
    return queries.PREFIXES + f"""SELECT DISTINCT ?vanuit ?naar WHERE {{
  VALUES ?vanuit {{ {waarden} }}
  ?vanuit ({queries.BEVAT})* ?deel .
  ?deel bwb:heeftVerwijzing ?v .
  ?v bwb:naar ?naar .
  FILTER(STRSTARTS(STR(?naar), "{queries.NS}"))
  FILTER EXISTS {{ ?naar a ?type }}
}} ORDER BY ?vanuit ?naar LIMIT 100"""


def verwezen(graph: GraphPort, opties: list[dict[str, Any]], bereik: list[str | None],
             al: set[str]) -> list[dict[str, Any]]:
    """De bepalingen waar de eerste `MAX_VERWIJZEND` opties naar verwijzen, binnen het bereik en nog niet gekozen,
    hoogstens `MAX_VERWEZEN`, in de volgorde van de opties. Een haperende graaf kost alleen deze aanvulling."""
    vanuit = [o["iri"] for o in opties[:MAX_VERWIJZEND]]
    if not vanuit:
        return []
    try:
        rijen = _rijen(graph, q_verwijst_naar(vanuit))
    except Exception:  # noqa: BLE001
        logger.warning("verwijzingen volgen faalde", extra={"categorie": "technisch"}, exc_info=True)
        return []
    volgorde = {iri: i for i, iri in enumerate(vanuit)}
    uit: list[dict[str, Any]] = []
    gezien = set(al)
    for r in sorted(rijen, key=lambda r: volgorde.get(r.get("vanuit", ""), len(volgorde))):
        naar = r.get("naar", "")
        if not queries.is_bron_iri(naar) or naar in gezien or any(naar.startswith(a + ":") for a in gezien):
            continue
        if bereik != [None] and _bwb(naar) not in bereik:
            continue
        gezien.add(naar)
        uit.append({"iri": naar, "bwb_id": _bwb(naar), "vanuit": r.get("vanuit", "")})
        if len(uit) >= MAX_VERWEZEN:
            break
    return uit


def _gelijkenis(graph: GraphPort, tekst: str, bereik: Sequence[str | None], soorten: tuple[str, ...]) -> list[tuple]:
    """De treffers van de similarity-index als één lijst, in de vorm van de treffers van de index, binnen de
    regelingen van het werkgebied. Een haperende of niet ingestelde index kost alleen deze lijst."""
    from .tools import _semantische_treffers

    try:
        rijen = _semantische_treffers(graph.semantic_search(tekst[:2000], MAX_GELIJKENIS))
    except Exception:  # noqa: BLE001 – zonder gelijkenis zoekt de rest gewoon
        logger.warning("gelijkenis bij de deelvraag faalde", extra={"categorie": "technisch"}, exc_info=True)
        return []
    uit, rang = [], 0
    for r in rijen:
        bwb = _bwb(r["node"])
        if bereik != [None] and bwb not in bereik:
            continue
        if r.get("soort") and r["soort"] not in soorten:
            continue
        rang += 1
        uit.append((r["node"], r.get("tekst", ""), r.get("soort", ""), bwb, "", "gelijkenis", rang, ""))
    return uit


def omgeving_van(iri: str) -> str:
    """De omgeving van een bepaling: het artikel van een lid of onderdeel, of de eerste divisie van een
    beleidsregel (`…:id:BWBR…%2FCirculaire.divisie36`), waaronder alle subdivisies vallen."""
    if ":id:" in iri:
        kop, pad = iri.split(":id:", 1)
        return f"{kop}:id:" + "%2F".join(pad.split("%2F")[:2])
    return iri.split(":o:", 1)[0].split(":lid:", 1)[0]


def _omgeving_rang(kandidaten: list[dict[str, Any]], termen: list[str], samenstelling: bool) -> dict[str, int]:
    """Per kandidaat de rang van zijn omgeving: de omgevingen geordend op het gewicht van de dossiertermen die
    hun teksten en koppen samen raken (1 = het zwaarst). Een term weegt naar hoe zeldzaam hij is onder de
    omgevingen van de pool (idf, log(N/df)): "ontvanger" en "betalen" staan overal en zeggen niets over het
    werkgebied, "bestuurder" en "aansprakelijk" wel. Zo wint een grote divisie niet omdat ze veel gewone
    woorden bevat. Een omgeving zonder dossierterm krijgt geen rang."""
    import math

    tekst: dict[str, list[str]] = {}
    for k in kandidaten:
        tekst.setdefault(omgeving_van(k["iri"]), []).extend([k.get("kop", ""), *k["teksten"]])
    geraakt = {o: set(_raakt(termen, " ".join(t), samenstelling)) for o, t in tekst.items()}
    df = {w: sum(w in g for g in geraakt.values()) for w in termen}
    n = len(geraakt)
    gewicht = {o: round(sum(math.log(n / df[w]) for w in g), 9) for o, g in geraakt.items()}
    waarden = sorted({v for v in gewicht.values() if v > 0}, reverse=True)
    rang = {v: i + 1 for i, v in enumerate(waarden)}
    return {k["iri"]: rang[gewicht[omgeving_van(k["iri"])]] for k in kandidaten
            if gewicht[omgeving_van(k["iri"])] > 0}


def _koppen(graph: GraphPort, kandidaten: list[dict[str, Any]], gevonden: dict[str, dict[str, Any]]) -> None:
    """De koppen van de delen waarin de kandidaten staan, in porties; een haperende graaf kost alleen de kop."""
    iris = [k["iri"] for k in kandidaten]
    try:
        for i in range(0, len(iris), PLAATS_PER_QUERY):
            for r in _rijen(graph, queries.plaats_in_opbouw(iris[i:i + PLAATS_PER_QUERY])):
                k = gevonden.get(r["bepaling"])
                if k is not None and r.get("label") and r["label"] not in k["kop"]:
                    k["kop"] = f"{k['kop']} {r['label']}".strip()
    except Exception:  # noqa: BLE001 – zonder kop rangschikt de rest gewoon
        logger.warning("kop van de opbouw niet op te halen", extra={"categorie": "technisch"}, exc_info=True)


def _belang_rang(graph: GraphPort, kandidaten: list[dict[str, Any]]) -> dict[str, int]:
    """De rang van elke kandidaat op het belang van verwijzingen (`Zoekprofiel.belang`): het meest genoemd op 1, gelijke
    aantallen dezelfde rang; zonder verwijzing geen rang. Een haperende graaf kost alleen dit signaal."""
    aantal: dict[str, int] = {}
    iris = [k["iri"] for k in kandidaten]
    try:
        for i in range(0, len(iris), PLAATS_PER_QUERY):
            for r in _rijen(graph, queries.inkomend_aantal(iris[i:i + PLAATS_PER_QUERY])):
                n = int(r.get("aantal") or 0)
                if n:
                    aantal[r["bepaling"]] = n
    except Exception:  # noqa: BLE001 – zonder belang rangschikt de rest gewoon
        logger.warning("belang van verwijzingen niet op te halen", extra={"categorie": "technisch"}, exc_info=True)
        return {}
    niveaus = sorted(set(aantal.values()), reverse=True)
    return {iri: niveaus.index(n) + 1 for iri, n in aantal.items()}


def _fusiescore(k: dict[str, Any], dos_rang: dict[int, int], demping: float = 1.0,
                omgeving: int | None = None, belang: int | None = None) -> float:
    """RRF: per lijst 1/(k + rang). De index-lijsten met hun eigen rang (met `demping` voor de lengte; met
    `dossier_lijsten` ook die van de dossiertermen); de kop telt als een lijst waarin elke geraakte term op
    plaats 1 staat, het dossier als een lijst op het aantal geraakte dossiertermen (`dos_rang`, leeg met
    `dossier_lijsten`), de omgeving als een lijst op haar rang."""
    score = demping * sum(1 / (RRF_K + r) for r in k["rang"].values())
    score += len(k["kop_termen"]) / (RRF_K + 1)
    if k["dos"] and dos_rang:
        score += 1 / (RRF_K + dos_rang[len(k["dos"])])
    if omgeving:
        score += 1 / (RRF_K + omgeving)
    if belang:
        score += 1 / (RRF_K + belang)
    return score


def _demping(kandidaten: list[dict[str, Any]]) -> dict[str, float]:
    """Per kandidaat de demping van de indexlijsten: de wortel van mediaan/lengte, hoogstens 1. De lengte is het
    aantal woorden van de eigen tekst (anders alles wat geraakt is); een kandidaat zonder tekst wordt niet
    gedempt."""
    lengtes = {k["iri"]: len((k["eigen"] or " ".join(k["teksten"])).split()) for k in kandidaten}
    gemeten = sorted(n for n in lengtes.values() if n)
    if not gemeten:
        return {}
    mediaan = gemeten[len(gemeten) // 2]
    return {iri: min(1.0, (mediaan / n) ** 0.5) for iri, n in lengtes.items() if n}


def _soortrang(graph: GraphPort, bwb_ids: list[str]) -> dict[str, int]:
    """De rang van elke regeling naar haar soort (`overzicht.RANG`, onbekend = 9). Een haperende graaf kost de
    rang: dan gelden alle regelingen even zwaar en beslist de volgorde van het werkgebied."""
    from .overzicht import RANG

    ids = [b for b in dict.fromkeys(bwb_ids) if b]
    if len(ids) < 2:
        return {}
    try:
        rijen = _rijen(graph, queries.soort_van_regelingen(ids))
    except Exception:  # noqa: BLE001 – zonder soort alleen de volgorde van het werkgebied
        logger.warning("soort van de regelingen niet opgehaald", extra={"categorie": "technisch"}, exc_info=True)
        return {}
    soort = {(r.get("regeling") or "").removeprefix(queries.NS): (r.get("soort") or "").casefold() for r in rijen}
    return {b: RANG.get(soort.get(b, ""), 9) for b in ids}


def om_de_beurt(kandidaten: list[dict[str, Any]], rang: dict[str, int], bereik: Sequence[str | None]) -> list[dict[str, Any]]:
    """De kandidaten om de beurt per regeling, de hoogste soort eerst (bij gelijke soort de volgorde van het
    werkgebied), en binnen een regeling in hun eigen volgorde. Een regeling die op is, slaat haar beurt over."""
    rijen: dict[str, list[dict[str, Any]]] = {}
    for k in kandidaten:
        rijen.setdefault(k["bwb_id"], []).append(k)
    if len(rijen) < 2:
        return kandidaten
    plek = {b: i for i, b in enumerate(bereik) if b}
    volgorde = sorted(rijen, key=lambda b: (rang.get(b, 9), plek.get(b, len(plek)), b))
    uit: list[dict[str, Any]] = []
    while any(rijen[b] for b in volgorde):
        for b in volgorde:
            if rijen[b]:
                uit.append(rijen[b].pop(0))
    return uit


def om_de_beurt_sterk(kandidaten: list[dict[str, Any]], score: dict[str, float], rang: dict[str, int],
                      bereik: list[str | None]) -> list[dict[str, Any]]:
    """Om de beurt (`om_de_beurt`) tussen de regelingen met een sterke treffer: de beste kandidaat haalt minstens
    `AANDEEL_STERK` van de beste score. De kandidaten van de andere regelingen staan erna, in hun eigen volgorde (die
    van de fusie). Eén sterke regeling: dan haar kandidaten eerst, op score."""
    beste = max(score.values(), default=0.0)
    per: dict[str, float] = {}
    for k in kandidaten:
        per[k["bwb_id"]] = max(per.get(k["bwb_id"], 0.0), score[k["iri"]])
    sterk = {b for b, s in per.items() if beste and s >= AANDEEL_STERK * beste}
    return (om_de_beurt([k for k in kandidaten if k["bwb_id"] in sterk], rang, bereik)
            + [k for k in kandidaten if k["bwb_id"] not in sterk])


def _geraakte_termen(kandidaten: list[dict[str, Any]], termen: list[str], dossiertermen: list[str],
                     profiel: Zoekprofiel) -> None:
    """Per kandidaat de deelvraagtermen (`dv`) en dossiertermen (`dos`) die ze raakt, in tekst of index; de kop
    volgt later."""
    for k in kandidaten:
        alles = " ".join(k["teksten"])
        tekst_termen = _raakt(termen, alles, profiel.samenstelling, profiel.stam_heel)
        k["dv"] = [w for w in termen if w in tekst_termen or w in k["index_termen"]]
        k["dos"] = _raakt(dossiertermen, alles, profiel.samenstelling, profiel.stam_heel)
        k["dos"] += [w for w in k["dossier_index"] if w not in k["dos"]]
        k["kop"] = ""


def _scheid_buiten(kandidaten: list[dict[str, Any]], buiten: list[str]
                   ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Binnen en buiten, in de gegeven volgorde: buiten is wat meer raakt aan wat de analist buiten het werkgebied
    liet dan aan de deelvraag."""
    binnen_: list[dict[str, Any]] = []
    buiten_: list[dict[str, Any]] = []
    for k in kandidaten:
        waar = f"{k['kop']} {' '.join(k['teksten'])}".casefold()
        weg = uitsluiting_gewicht(buiten, waar) > len(k["dv"])
        (buiten_ if weg else binnen_).append({**k, "buiten": weg})
    return binnen_, buiten_


def bepaling_opties(graph: GraphPort, *, regelingen: list[str], deelvraag: str | None, dossier: dict[str, Any],
                    buiten: list[str], limit: int = MAX_PER_DEELVRAAG,
                    profiel: Zoekprofiel = STANDAARD_PROFIEL, met_tekst: bool = False,
                    wetstermen: list[str] | None = None) -> list[dict[str, Any]]:
    """De bepalingen (leden, artikelen zonder leden, of divisies) die bij één deelvraag horen, binnen de
    gekozen regelingen – zonder model, dus dezelfde vraag geeft dezelfde opties.

    Zoeken (`kandidatenpool`): de index op de termen van de deelvraag (zonder deelvraag: de analysevraag),
    per regeling op alle termen samen en per term apart; een onderdeel telt voor zijn lid of divisie, een
    artikel vervalt als een lid ervan geraakt is. Definities van een term in die regelingen komen erbij.

    Rangschikking, vast: Reciprocal Rank Fusion over de lijsten van de index, de kop van het omvattende deel en
    de geraakte dossiertermen (analysevraag, praktijkvoorbeeld, context); bij gelijke score de volgorde van de
    regelingen en de documentvolgorde. Geen gewichten: er is geen set groot genoeg om ze op af te stemmen. Bij
    een deelvraag moet een bepaling een deelvraagterm raken; alleen dossiertermen is geen optie, dus een kaartje
    is zo lang als er echt iets bij de deelvraag gevonden is.

    Een bepaling die meer raakt aan wat de analist buiten het werkgebied liet (`buiten`, de stammen uit
    `zoektermen.uitsluitstammen`, in tekst en kop) dan aan de deelvraag, valt niet stil weg: ze
    staat achteraan, gemarkeerd (`buiten: true`), hoogstens `MAX_BUITEN` extra. Meer, niet ook: "bezwaar-
    of beroepschrift" raakt "beroep", maar gaat even goed over bezwaar.

    `met_tekst` geeft elke optie ook haar eigen tekst mee (`tekst`), voor de keuze door een model
    (`deelvraag_keuze`, `Zoekprofiel.model_kiest`). `wetstermen` zoeken mee als termen van de deelvraag
    (`kandidatenpool`, `Zoekprofiel.wetstermen`)."""
    from .overzicht import padsleutel

    pool = kandidatenpool(graph, regelingen=regelingen, deelvraag=deelvraag, dossier=dossier, profiel=profiel,
                          wetstermen=wetstermen)
    if pool is None:
        return []
    termen, dossiertermen, bereik = pool["termen"], pool["dossiertermen"], pool["bereik"]
    gevonden, geraakte_artikelen = pool["gevonden"], pool["geraakte_artikelen"]

    # Een artikel waarvan een lid geraakt is, is als artikel dubbelop: de analist kiest het lid.
    kandidaten = [k for iri, k in gevonden.items() if iri not in geraakte_artikelen]
    _geraakte_termen(kandidaten, termen, dossiertermen, profiel)

    # De kop van het omvattende deel: voor elke kandidaat, of (F3f) alleen voor de voorlopige top.
    voor_kop = kandidaten if profiel.kop_overal else \
        sorted(kandidaten, key=lambda k: (-len(k["dv"]), -len(k["dos"])))[:limit * 3]
    if voor_kop:
        _koppen(graph, voor_kop, gevonden)
    for k in kandidaten:
        k["kop_termen"] = [w for w in termen if kop_raakt(w, k["kop"])] if profiel.kop_overal \
            else _raakt(termen, k["kop"])

    def regeling(k: dict[str, Any]) -> int:
        return bereik.index(k["bwb_id"]) if k["bwb_id"] in bereik else len(bereik)

    if profiel.fusie:
        aantallen = sorted({len(k["dos"]) for k in kandidaten if k["dos"]}, reverse=True)
        # Met eigen lijsten per dossierterm telt het dossier daar, niet nog eens als lijst op aantal.
        dos_rang = {} if profiel.dossier_lijsten else {n: i + 1 for i, n in enumerate(aantallen)}
        demping = _demping(kandidaten) if profiel.lengte else {}
        omgeving = _omgeving_rang(kandidaten, pool["alle_dossiertermen"], profiel.samenstelling) \
            if profiel.dossier_omgeving else {}

        belang: dict[str, int] = {}

        def score(k: dict[str, Any]) -> float:
            return _fusiescore(k, dos_rang, demping.get(k["iri"], 1.0), omgeving.get(k["iri"]), belang.get(k["iri"]))

        if profiel.belang and kandidaten:
            # Het belang gaat over de voorlopige top op de fusie zonder belang; de rest komt daar toch niet bij.
            top = sorted(kandidaten, key=lambda k: -score(k))[:limit * MAX_BELANG_FACTOR]
            belang.update(_belang_rang(graph, top))

        def volgorde(k: dict[str, Any]) -> tuple:
            return (-score(k), regeling(k),
                    padsleutel(k["iri"]))
    else:
        def volgorde(k: dict[str, Any]) -> tuple:
            return (-len(k["dv"]), -len(k["dos"]), -bool(k["kop_termen"]), regeling(k), padsleutel(k["iri"]))

    binnen_, buiten_ = _scheid_buiten(sorted(kandidaten, key=volgorde), buiten)
    # Bij een deelvraag moet een bepaling de deelvraag zelf raken; dossiertermen rangschikken alleen. Anders
    # vulde het dossier elk kaartje tot het maximum, en kreeg elke deelvraag dezelfde bepalingen (spoor K).
    # Een treffer van de similarity-index is op de deelvraag zelf gevonden, ook zonder haar woorden: dat is
    # precies de woordenkloof ("melden" tegen "mededeling") die de gelijkenis moet overbruggen.
    past = (lambda k: k["dv"] or "gelijkenis" in k["rang"]) if deelvraag else (lambda k: k["dv"] or k["dos"])
    passend = [k for k in binnen_ if past(k)]
    if profiel.per_regeling and profiel.beurt_sterk and profiel.fusie and passend:
        passend = om_de_beurt_sterk(passend, {k["iri"]: score(k) for k in passend},
                                    _soortrang(graph, [k["bwb_id"] for k in passend]), bereik)
    elif profiel.per_regeling:
        passend = om_de_beurt(passend, _soortrang(graph, [k["bwb_id"] for k in passend]), bereik)
    gekozen = passend[:limit] + buiten_[:MAX_BUITEN]

    uit = [{"bron_iri": k["iri"], "bwb_id": k["bwb_id"], "label": "",
            "omschrijving": BUITEN_TEKST if k["buiten"] else _omschrijving(k["eigen"] or k["teksten"][0],
                                                                          k["dv"] + k["dos"]),
            "geraakt": k["dv"] + k["dos"], "buiten": k["buiten"],
            **({"tekst": " ".join((k["eigen"] or " ".join(k["teksten"])).split())} if met_tekst else {})}
           for k in gekozen]
    if profiel.verwijzingen:
        extra = verwezen(graph, passend[:limit], bereik, {k["iri"] for k in gekozen})
        uit += [{"bron_iri": e["iri"], "bwb_id": e["bwb_id"], "label": "", "omschrijving": "", "geraakt": [],
                 "buiten": False, "verwezen_vanuit": e["vanuit"]} for e in extra]
    _benoem(graph, uit)
    namen = {o["bron_iri"]: o["label"] for o in uit}
    for o in uit:
        if o.get("verwezen_vanuit"):
            o["omschrijving"] = VERWEZEN_TEKST.format(vanuit=namen.get(o["verwezen_vanuit"]) or o["verwezen_vanuit"])
    return uit
