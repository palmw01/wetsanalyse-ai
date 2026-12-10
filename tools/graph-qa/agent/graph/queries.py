"""
Geparametriseerde SPARQL-bouwers voor de kennisgraaf.

Deze module is de code-vorm van de queryrecepten, zodat ze niet als proza in de
system-prompt hoeven te staan: de eigen-IRI-ruimte-filters die owl:sameAs-tweelingen
ontdubbelen, de directe artikel-/lid-IRI-patronen, de Lucene-FTS en de
verwijzings-/SKOS-vormen. De invoer wordt gevalideerd/ge-escaped zodat het model
geen SPARQL kan injecteren via een tool-argument.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from ..namespace import BASIS, ONTOLOGIE, SEP

PREFIXES = f"""PREFIX bwb: <{ONTOLOGIE}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX luc: <http://www.ontotext.com/connectors/lucene#>
PREFIX inst: <http://www.ontotext.com/connectors/lucene/instance#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""

# Eigen IRI-ruimte – filter hierop om owl:sameAs-tweelingen (wetten.overheid.nl)
# buiten tellingen/resultaten te houden.
NS = BASIS

# De bevat-relatie is geen predicaat maar een alternatie. `bwb:bevat` BESTAAT NIET – de importer
# schrijft per niveau een eigen `heeft…`-predicaat (`tools/bwb-import/app/ontology.py`). Een query op
# `bwb:bevat` matcht stil niets: in `context()` zou de tak "4-bevat-door" de structurele inbedding
# van een bepaling dan nóóit laten zien, en in `get_lid` zouden de onderdelen ontbreken.
#
# Ze zijn alle negen `rdfs:subPropertyOf eli:has_part`, maar daarop bevragen zou afhangen van een
# ruleset die subPropertyOf materialiseert; de alternatie hangt nergens van af.
# `tests/test_predicaat_dekking.py` bewaakt dat elke naam hier echt bestaat.
BEVAT = (
    "bwb:heeftHoofdstuk|bwb:heeftTiteldeel|bwb:heeftAfdeling|bwb:heeftParagraaf"
    "|bwb:heeftArtikel|bwb:heeftLid|bwb:heeftOnderdeel|bwb:heeftDivisie|bwb:heeftBijlage"
)

# Alleen de containerniveaus – voor een inhoudsopgave wil je geen leden en onderdelen meenemen.
STRUCTUUR = (
    "bwb:heeftHoofdstuk|bwb:heeftTiteldeel|bwb:heeftAfdeling|bwb:heeftParagraaf"
    "|bwb:heeftArtikel|bwb:heeftDivisie"
)

# De CONCRETE knooptypes. `?node a ?type` levert ook de gematerialiseerde superklassen op – een
# onderdeel is tegelijk bwb:Onderdeel, bwb:Citeerbaar, eli:LegalResource én
# eli:LegalResourceSubdivision – en zonder deze filter komt elke treffer dus twee tot vier keer terug.
# Live gezien op acceptatie: `zoek_definitie` gaf dezelfde node als "Onderdeel" én als "Citeerbaar".
#
# Bewust een expliciete lijst en geen `FILTER NOT EXISTS { ?sub rdfs:subClassOf ?t ... }`: die vorm
# is correcter in theorie maar hangt af van hoe de ruleset de hiërarchie materialiseert, en hij kost
# een geneste scan per rij. `tests/test_predicaat_dekking.py` bewaakt dat deze namen bestaan.
CONCRETE_TYPES = (
    "bwb:Regeling", "bwb:Hoofdstuk", "bwb:Titeldeel", "bwb:Afdeling", "bwb:Paragraaf",
    "bwb:Artikel", "bwb:Lid", "bwb:Onderdeel", "bwb:Divisie", "bwb:Bijlage",
)

# De velden van de Lucene-connector `bwb_tekst`. Deze lijst MOET gelijk zijn aan
# `_FTS_VELDEN` + "label" in `tools/bwb-import/app/graphdb_writer.py`; `tests/test_fts_velden.py`
# bewaakt dat. Zonder die namen kan het model niet veldgericht zoeken en is de index
# een platte tekstzoeker met negen velden op één hoop.
FTS_VELDEN = (
    "tekst", "titel", "citeertitel", "opschrift", "aanhef",
    "considerans", "voetnoot", "definieertBegrip", "label",
)

_BWB_RE = re.compile(r"^BWBR\d+$")
# Artikelnummer: "9", "22a", maar ook "3:40", "5:2", "8:36f".
#
# Die tweede vorm gebruikt de Algemene wet bestuursrecht consequent, en zonder de dubbele punt is
# ze onbereikbaar: `artikel_iri` weigert dan een IRI te bouwen en een annotatiebeurt breekt af met
# "het doel is geen geldige vindplaats".
# Gemeten in de graaf: **570 van de 572 Awb-artikelen** dragen een dubbele punt — 49% van alle
# 1162 artikelen. Zonder de dubbele punt is de wet wél doorzoekbaar, maar niet op te halen en niet
# te annoteren.
#
# Aan de IRI-kant hoeft niets: `rdf_vocab._iri` doet `quote(s, safe="")`, dus "5:2" wordt "5%3A2"
# — precies de vorm die de importer in de graaf zet (`…:artikel:5%3A2:lid:1`).
_ART_RE = re.compile(r"^[0-9]+[a-z]*(:[0-9]+[a-z]*)*$", re.IGNORECASE)
#: Een Romeins artikelnummer, met een letter erachter: "I", "Ia", "XIV". Een wijzigingswet nummert zo (de Overbruggingswet
#: box 3: I, Ia, II, III), en de importer schrijft het als `…:artikel:I`. Hoofdletters: "via" of "mix" is geen nummer.
_ROMEINS = r"[IVXLCDM]+[a-z]*"
_ROMEINS_RE = re.compile(rf"^{_ROMEINS}$")
#: Het nummer van een artikel zoals de importer het in de IRI zet (`…:artikel:<nummer>`): ook met een punt, want de Wet IB
#: 2001 nummert "5.1" en "10.6ter" (rooktest acceptatie 29 nov 2026: get_artikel weigerde ze alle). Een decimaal nummer kan
#: ook een divisie van een beleidsregel zijn, zonder artikel-IRI; die vindt `node_patroon` op `bwb:nummer`.
_ART_IRI_RE = re.compile(rf"^(?:[0-9]+[A-Za-z]*|{_ROMEINS})(?:[:.](?:[0-9]+[A-Za-z]*|[A-Za-z]+))*$")
_NUM_RE = re.compile(r"^[0-9]+[a-z]*$", re.IGNORECASE)
# Vrij bepaling-nummer: staat decimale (divisie-)vormen en letters toe: "9", "9.1", "22a", "22bis".
#
# Letters mogen op ELK segment staan, niet alleen op het laatste. De oudere vorm
# `^[0-9]+(\.[0-9]+)*[a-z]*$` eiste dat elk segment ná de eerste punt puur numeriek was, en wees
# daarmee 52 bestaande Leidraad-bepalingen af: "7a.1", "22bis.1", "73.3a.2", "25.3a.1", "44a.2" …
# Die gaven geen "niets gevonden" maar een tikfout-melding voor een bepaling die gewoon bestaat. Een puur alfabetisch segment ("14.4.5.a", "25.2.2.a") komt ook voor.
_NUMMER_VRIJ_RE = re.compile(rf"^(?:[0-9]+[A-Za-z]*|{_ROMEINS})(\.(?:[0-9]+[A-Za-z]*|[A-Za-z]+))*$")


def _bwb(value: str) -> str:
    v = str(value).strip()
    if not _BWB_RE.match(v):
        raise ValueError(f"Ongeldig BWB-id: {value!r} (verwacht 'BWBR' gevolgd door cijfers).")
    return v


def _art(value: str) -> str:
    v = str(value).strip()
    if not _ART_IRI_RE.match(v):
        raise ValueError(f"Ongeldig artikelnummer: {value!r}.")
    return v


def _num(value: str) -> str:
    v = str(value).strip()
    if not _NUM_RE.match(v):
        raise ValueError(f"Ongeldig nummer: {value!r}.")
    return v


def _nummer_vrij(value: str) -> str:
    v = str(value).strip()
    if not _NUMMER_VRIJ_RE.match(v):
        raise ValueError(
            f"Ongeldig bepaling-nummer: {value!r} (verwacht bv. '9', '9.1', '22a', '73.3a.2')."
        )
    return v


def _lit(text: str) -> str:
    """Veilige SPARQL-stringliteral."""
    s = str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", " ")
    return f'"{s}"'


def een_van_predicaten(onderwerp: str, voorwerp: str, predicaten: tuple[str, ...]) -> str:
    """`onderwerp ?p voorwerp` met `?p` een van `predicaten` (volle IRI's), als tekst vergeleken.

    De GraphDB-MCP weigert elke query die een IRI noemt die nergens in de data staat ("not used in the data"), en die
    weigering is tekst, geen fout: `parse_select` maakt er nul rijen van. Een UNION met een predicaat dat (nog) niemand
    draagt, maakt zo de hele query leeg. Acceptatie, 10 dec 2026: zonder één alternatieve term in de graaf vond
    `search_begrippen` via `{prefLabel} UNION {altLabel}` geen enkel begrip meer. Een predicaat dat soms ontbreekt, noem
    je daarom hier, als tekst; de variabele volgt uit het voorwerp, zodat twee aanroepen elkaar niet raken."""
    p = f"?p_{voorwerp.lstrip('?')}"
    return f"{onderwerp} {p} {voorwerp} . FILTER(STR({p}) IN ({', '.join(_lit(x) for x in predicaten)}))"


# ------------------------------------------------------------------
# IRI-bouwers
# ------------------------------------------------------------------

def regeling_iri(bwb_id: str) -> str:
    return f"{NS}{_bwb(bwb_id)}"


# Een bron-IRI zoals de importer hem schrijft: urn:bwb:BWB…, dan segmenten met alleen veilige tekens
# (procentcodering voor de rest). Alles daarbuiten kan geen bronnode zijn – en zou in een VALUES-blok
# de query openbreken.
_BRON_IRI_RE = re.compile(rf"^{re.escape(NS)}BWB[RV]\d+(?:{re.escape(SEP)}[A-Za-z0-9._~%\-]+)*$")


def is_bron_iri(iri: str) -> bool:
    return bool(_BRON_IRI_RE.match(str(iri).strip()))


def _iri_veilig(iri: str) -> str:
    v = str(iri).strip()
    if not _BRON_IRI_RE.match(v):
        raise ValueError(f"Geen bron-IRI: {iri!r}.")
    return v


def _segment(waarde: str) -> str:
    """Eén IRI-segment, gecodeerd zoals de importer het schrijft.

    `rdf_vocab._iri` (bwb-import) doet `quote(s, safe="")` per segment; hier werd de IRI met een
    f-string aaneengeplakt. Voor "9" en "22a" maakt dat niets uit — die bevatten geen teken dat
    gecodeerd moet worden — maar voor een Awb-artikel als "5:2" liepen de twee uit elkaar: de graaf
    heeft `…:artikel:5%3A2`, de f-string maakte `…:artikel:5:2`. Dat is een andere node, en dus
    nul resultaten zonder foutmelding.

    De dubbele punt is bovendien het scheidingsteken van de URN zelf, dus ongecodeerd zou "5:2"
    als twee segmenten lezen. Coderen is hier geen netheid maar identiteit.
    """
    return quote(str(waarde), safe="")


def artikel_iri(bwb_id: str, artikel: str) -> str:
    return f"{NS}{_bwb(bwb_id)}{SEP}artikel{SEP}{_segment(_art(artikel))}"


def lid_iri(bwb_id: str, artikel: str, lid: str) -> str:
    return f"{artikel_iri(bwb_id, artikel)}{SEP}lid{SEP}{_segment(_num(lid))}"


def is_artikelnummer(aanduiding: str) -> bool:
    """True voor '9', '22a', 'I', 'Ia' – False voor '9.1', '73.3a.2' (ook een divisie van een beleidsregel draagt die)."""
    v = str(aanduiding).strip()
    return bool(_ART_RE.match(v) or _ROMEINS_RE.match(v))


def _pagina(lim: int, offset: int, meer: bool) -> str:
    """`LIMIT … OFFSET …` voor een pagina. Met `meer` één rij extra: die bewijst dat er een volgende
    pagina is, zonder tweede telquery (zie `resultaat.pagina`). De ORDER BY van de aanroeper
    moet deterministisch zijn, anders schuift een rij tussen pagina's."""
    off = max(0, int(offset))
    return f"LIMIT {lim + (1 if meer else 0)}" + (f" OFFSET {off}" if off else "")


def node_patroon(bwb_id: str, aanduiding: str, lid: str | None = None) -> str:
    """Graafpatroon dat `?node` bindt aan één bepaling – artikel én divisie.

    Waarom dit bestaat. `follow_verwijzingen`, `referenced_by` en `context` bouwden alle drie
    rechtstreeks op `artikel_iri`, en die weigert een punt. Voor de ~800 divisies van de Leidraad
    Invordering 2008 werkte dus GEEN van de drie: geen verwijzingen, geen inbedding, geen context.
    Een jurist die een Leidraad-bepaling opent kreeg daardoor een half platform.

    Twee vormen, één uitkomst:
    - **artikelnummer** ('9', '22a') → een directe IRI. Geen zoekwerk, geen ambiguïteit.
    - **decimaal nummer** ('9.1', '73.3a.2') → matchen op `bwb:nummer` binnen de regelingscope.
      Een nummer kan meer dan één node raken, dus kiest een subquery er precies één, met voorrang voor de node die eigen tekst draagt. Zonder die keuze
      vermenigvuldigt elke tak van een UNION zich met het aantal kandidaten.

    Let op de asymmetrie die blijft: een `lid` heeft bij een divisie geen betekenis (die kent
    subdivisies, geen leden) en wordt daar genegeerd.
    """
    if is_artikelnummer(aanduiding):
        iri = lid_iri(bwb_id, aanduiding, lid) if lid else artikel_iri(bwb_id, aanduiding)
        return f"BIND(<{iri}> AS ?node)"
    lit = _lit(_nummer_vrij(aanduiding))
    scope = f"{NS}{_bwb(bwb_id)}"
    return f"""{{ SELECT DISTINCT ?node ?nodetekst WHERE {{
      ?node bwb:nummer {lit} .
      FILTER(STRSTARTS(STR(?node), "{scope}"))
      OPTIONAL {{ ?node bwb:tekst ?nodetekst }}
      OPTIONAL {{ ?node {BEVAT} ?nodekind }}
      FILTER(BOUND(?nodetekst) || BOUND(?nodekind))
    }} ORDER BY DESC(BOUND(?nodetekst)) LIMIT 1 }}"""


# ------------------------------------------------------------------
# Query-bouwers
# ------------------------------------------------------------------

# De knooptypes waarop de FTS-connector indexeert; tevens de toegestane waarden van `soort`.
FTS_TYPES = (
    "Regeling", "Hoofdstuk", "Titeldeel", "Afdeling", "Paragraaf",
    "Artikel", "Lid", "Onderdeel", "Divisie", "Bijlage",
)


def fts(
    query: str,
    limit: int = 10,
    veld: str | None = None,
    bwb_id: str | None = None,
    soort: str | None = None,
    offset: int = 0,
    meer: bool = False,
) -> str:
    """Full-text search via de Lucene-index `inst:bwb_tekst`.

    De index is rijker dan deze query lang gebruikte. Hij draagt **negen benoemde velden**
    (`FTS_VELDEN`) over tien knooptypes, met de Nederlandse analyzer — en de query bevroeg hem als
    één platte tekstbak. Drie dingen zijn daarmee toegevoegd, elk met een eigen reden:

    - **`veld`** — veldgericht zoeken. `definieertBegrip:"bestuurder"` vindt precies het tekstdeel
      waar de wet dat begrip definieert; `tekst:` daarentegen vindt elke bepaling die het woord
      gebruikt. Dat verschil is voor een definitievraag het hele antwoord.
    - **`bwb_id`/`soort`** — afbakenen. Zonder scope levert een zoekvraag over de Leidraad ook
      treffers in de Invorderingswet, en moet het model zelf gaan zeven.
    - **de vindplaats in het resultaat** — een treffer droeg `node/score/label/tekst` en verder
      niets. Het BWB-id, de citeertitel, het knooptype en de jci ontbraken, dus was een treffer
      **niet citeerbaar** zonder nóg een call. Nu is één zoekactie genoeg om te kunnen citeren.

    `offset` bestaat omdat 50 treffers een harde muur waren: voorbij de eerste pagina was er geen
    weg. De ORDER BY is daarom deterministisch (score, dan IRI) — zonder tweede sorteersleutel kan
    dezelfde rij op twee pagina's staan of op geen enkele.
    """
    lim = max(1, min(int(limit), 50))
    zoek = query
    if veld:
        v = str(veld).strip()
        if v not in FTS_VELDEN:
            raise ValueError(f"Onbekend zoekveld: {veld!r} (kies uit: {', '.join(FTS_VELDEN)}).")
        # Haakjes eromheen zodat een meerwoordige query in zijn geheel op het veld slaat:
        # `tekst:aansprakelijk bestuurder` zou anders alleen het eerste woord binden.
        zoek = f"{v}:({query})"
    filters = ""
    if bwb_id:
        filters += f'\n  FILTER(STRSTARTS(STR(?node), "{NS}{_bwb(bwb_id)}"))'
    if soort:
        srt = str(soort).strip()
        if srt not in FTS_TYPES:
            raise ValueError(f"Onbekend soort: {soort!r} (kies uit: {', '.join(FTS_TYPES)}).")
        filters += f"\n  ?node a bwb:{srt} ."
    return PREFIXES + f"""SELECT ?node ?score ?soort ?label ?tekst ?jci ?bwbId ?citeertitel WHERE {{
  [] a inst:bwb_tekst ; luc:query {_lit(zoek)} ; luc:entities ?node .
  ?node luc:score ?score .{filters}
  OPTIONAL {{ ?node rdfs:label ?label }}
  OPTIONAL {{ ?node bwb:tekst ?tekst }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{ ?node bwb:status ?status }}
  OPTIONAL {{ ?node a ?t . FILTER(?t IN ({", ".join(CONCRETE_TYPES)})) BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort) }}
  BIND(SUBSTR(STR(?node), {len(NS) + 1}) AS ?rest)
  BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?bwbId)
  OPTIONAL {{ ?reg a bwb:Regeling ; bwb:bwbId ?bwbId ; bwb:citeertitel ?citeertitel }}
}} ORDER BY DESC(?score) ?node {_pagina(lim, offset, meer)}"""


# De structuurniveaus waarvan het opschrift een onderwerp draagt. Een Divisie telt alleen mee als ze
# zelf divisies bevat: de Leidraad heeft ~800 divisies met een titel, en de bladeren daarvan zijn
# bepalingen, geen opbouw – zonder die eis overspoelen ze elk overzicht.
OPBOUW_TYPES = ("Hoofdstuk", "Titeldeel", "Afdeling", "Paragraaf", "Divisie")

# Woorden die in een onderwerp geen onderwerp zijn.
_STOPWOORDEN = {"van", "het", "een", "der", "den", "voor", "over", "bij", "met", "aan", "door", "en", "of",
                "de", "in", "op", "te", "tot", "welke", "artikelen", "bepalingen", "gaan"}
# Achtervoegsels die de Nederlandse stemmer van de index afhaalt (Snowball, grofweg). Waarom zelf:
# een wildcardterm wordt NIET geanalyseerd, en de index bevat stammen. `invordering*` vindt daardoor
# "Invorderingsrente" wel, maar "Invordering in eerste aanleg" niet (die staat er als `invorder`), en
# een samenstelling als "Dwanginvordering" alleen met een wildcard vooraan: `*invorder*`.
_ACHTERVOEGSELS = ("ingen", "heden", "heid", "ing", "en", "e", "s")


def _stam(woord: str) -> str:
    for a in _ACHTERVOEGSELS:
        if woord.endswith(a) and len(woord) - len(a) >= 5:
            return woord[: -len(a)]
    return woord


def onderwerpwoorden(onderwerp: str) -> list[str]:
    """De zoekwoorden van een onderwerp: kleine letters, zonder stopwoorden en korte woorden, in
    volgorde en zonder dubbelen. Eén plek, zodat de opbouw- en de tekstzoekactie hetzelfde lezen."""
    woorden = [w for w in re.findall(r"[0-9a-zà-ÿ]+", str(onderwerp).lower())
               if len(w) >= 3 and w not in _STOPWOORDEN]
    return list(dict.fromkeys(woorden))


def _lucene_term(woord: str) -> str:
    return f"({woord} OR *{_stam(woord)}*)" if len(_stam(woord)) >= 5 else woord


def opbouw_lucene(onderwerp: str, *, veld: str = "titel") -> str:
    """De Lucene-query voor een onderwerp: per woord het woord zelf (geanalyseerd, dus op de stam) óf
    de stam als deel van een samenstelling; alle woorden moeten voorkomen.

    Deterministisch uit het onderwerp – het model hoeft de valkuil van stemmer en wildcard niet te
    kennen, en dezelfde vraag geeft dezelfde query."""
    if veld not in FTS_VELDEN:
        raise ValueError(f"Onbekend zoekveld: {veld!r}.")
    woorden = onderwerpwoorden(onderwerp)
    if not woorden:
        raise ValueError(f"Geen zoekbaar onderwerp in {onderwerp!r}: noem het onderwerp in één of enkele woorden.")
    return f"{veld}:(" + " AND ".join(_lucene_term(w) for w in woorden) + ")"


def plaats_in_opbouw(iris: list[str]) -> str:
    """Per bepaling de delen van de opbouw (hoofdstuk, titeldeel, afdeling, paragraaf) waarin ze staat.

    Zo bepaalt de code – niet het model – of een bepaling binnen een gevonden deel valt. Lex schreef
    dat art. 31 en 63 Iw "buiten de hoofdstukken" vielen; de graaf zegt H V en H VII."""
    if not iris:
        raise ValueError("Geen bepalingen om te plaatsen.")
    waarden = " ".join(f"<{_iri_veilig(i)}>" for i in sorted(set(iris)))
    return PREFIXES + f"""SELECT ?bepaling ?deel ?soort ?label WHERE {{
  VALUES ?bepaling {{ {waarden} }}
  ?deel ({STRUCTUUR})+ ?bepaling .
  ?deel a ?t . FILTER(?t IN (bwb:Hoofdstuk, bwb:Titeldeel, bwb:Afdeling, bwb:Paragraaf, bwb:Divisie))
  FILTER(STRSTARTS(STR(?deel), "{NS}"))
  BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort)
  OPTIONAL {{ ?deel rdfs:label ?label }}
}} ORDER BY ?bepaling ?deel"""


def inkomend_aantal(iris: list[str]) -> str:
    """Per bepaling hoeveel tekstdelen van búiten haar artikel ernaar verwijzen: het belang van verwijzingen
    (`Zoekprofiel.belang`). Een lid telt de verwijzingen naar zijn hele artikel (een verwijzing wijst vaak naar het
    artikel, en een nodig lid staat in een artikel dat vaker genoemd wordt), een bepaling zonder artikel erboven (een
    divisie, een artikel zonder leden) die naar zichzelf en haar onderdelen. Beide vormen van een verwijzing, zoals
    `verwijst_naar_deze`; een verwijzing uit hetzelfde artikel telt niet. Een bepaling zonder verwijzing staat er niet
    in (aantal 0)."""
    if not iris:
        raise ValueError("Geen bepalingen.")
    waarden = " ".join(f"<{_iri_veilig(i)}>" for i in sorted(set(iris)))
    return PREFIXES + f"""SELECT ?bepaling (COUNT(DISTINCT ?bron) AS ?aantal) WHERE {{
  VALUES ?bepaling {{ {waarden} }}
  OPTIONAL {{ ?artikel bwb:heeftLid ?bepaling }}
  BIND(COALESCE(?artikel, ?bepaling) AS ?knoop)
  ?knoop (bwb:heeftLid|bwb:heeftOnderdeel)* ?doel .
  {{ ?bron bwb:verwijstNaar ?doel . }} UNION {{ ?v bwb:naar ?doel . ?bron bwb:heeftVerwijzing ?v . }}
  FILTER(STRSTARTS(STR(?bron), "{NS}"))
  FILTER NOT EXISTS {{ ?knoop (bwb:heeftLid|bwb:heeftOnderdeel)* ?bron }}
}} GROUP BY ?bepaling ORDER BY ?bepaling"""


def bepalingen_in_delen(delen: list[str]) -> str:
    """De bepalingen (artikelen; bij een divisie haar subdivisies) binnen elk van deze delen, met
    nummer en label – zodat het overzicht ze bij IRI kent en niet uit een nummer hoeft te raden."""
    if not delen:
        raise ValueError("Geen delen.")
    waarden = " ".join(f"<{_iri_veilig(d)}>" for d in sorted(set(delen)))
    return PREFIXES + f"""SELECT ?deel ?bepaling ?nummer (SAMPLE(?lab) AS ?label) (SAMPLE(?bl) AS ?bronlabel) WHERE {{
  VALUES ?deel {{ {waarden} }}
  {{ ?deel ({STRUCTUUR})+ ?bepaling . ?bepaling a bwb:Artikel }} UNION {{ ?deel bwb:heeftDivisie ?bepaling }}
  ?bepaling bwb:nummer ?nummer .
  OPTIONAL {{ ?bepaling rdfs:label ?lab }}
  OPTIONAL {{ ?bepaling bwb:label ?bl }}
}} GROUP BY ?deel ?bepaling ?nummer ORDER BY ?deel ?bepaling"""


def bepalingen_met_onderwerp(onderwerp: str, limit: int = 200) -> str:
    """De bepalingen waarvan de tekst het onderwerp noemt, één rij per bepaling.

    Een treffer in een lid of onderdeel telt voor zijn artikel; bij een beleidsregel voor de
    hoofddivisie (een divisie waarvan de ouder geen divisie is). Anders noemt een overzicht 317
    leden en onderdelen waar een jurist naar artikelen vroeg."""
    lim = max(1, min(int(limit), 500))
    return PREFIXES + f"""SELECT ?bepaling (MAX(?score) AS ?beste) (SAMPLE(?lab) AS ?label) (SAMPLE(?nr) AS ?nummer)
       (SAMPLE(?bl) AS ?bronlabel) (SAMPLE(?j) AS ?jci) ?bwbId (SAMPLE(?ct) AS ?citeertitel) WHERE {{
  {{ SELECT ?hit ?score WHERE {{
    [] a inst:bwb_tekst ; luc:query {_lit(opbouw_lucene(onderwerp, veld="tekst"))} ; luc:entities ?hit .
    ?hit luc:score ?score . }} }}
  ?bepaling (bwb:heeftLid|bwb:heeftOnderdeel|bwb:heeftDivisie)* ?hit .
  ?ouder ({STRUCTUUR}) ?bepaling .
  {{ ?bepaling a bwb:Artikel }} UNION {{ ?bepaling a bwb:Divisie . FILTER NOT EXISTS {{ ?ouder a bwb:Divisie }} }}
  FILTER(STRSTARTS(STR(?bepaling), "{NS}"))
  OPTIONAL {{ ?bepaling rdfs:label ?lab }}
  OPTIONAL {{ ?bepaling bwb:nummer ?nr }}
  OPTIONAL {{ ?bepaling bwb:label ?bl }}
  OPTIONAL {{ ?bepaling bwb:jci ?j }}
  BIND(SUBSTR(STR(?bepaling), {len(NS) + 1}) AS ?rest)
  BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?bwbId)
  OPTIONAL {{ ?reg a bwb:Regeling ; bwb:bwbId ?bwbId ; bwb:citeertitel ?ct }}
}} GROUP BY ?bepaling ?bwbId ORDER BY DESC(?beste) ?bepaling LIMIT {lim + 1}"""


def bepalingen_in_regeling(onderwerp: str, bwb_id: str, *, alle: bool = True, limit: int = 5) -> str:
    """De bepalingen van één regeling die het best bij een omschrijving passen ("het artikel over herziening in de
    Awir"; de ankerstap, `anker.kandidaten`). Zoekt in het opschrift (zwaarder) en de tekst, met de stamlogica van
    `opbouw_lucene`; met `alle` moeten alle woorden voorkomen, anders één. Een treffer in een lid of onderdeel telt voor
    zijn artikel (bij een beleidsregel voor de hoofddivisie), en de **som** van de scores per bepaling rangschikt: een
    artikel dat het onderwerp in meer leden draagt, gaat vóór een artikel met één toevallige vermelding (Iw: art. 25
    met 20 treffers vóór art. 19 met één, die met het maximum op 1 stond)."""
    lim = max(1, min(int(limit), 20))
    woorden = onderwerpwoorden(onderwerp)
    if not woorden:
        raise ValueError(f"Geen zoekbaar onderwerp in {onderwerp!r}.")
    termen = (" AND " if alle else " OR ").join(_lucene_term(w) for w in woorden)
    lucene = f"titel:({termen})^3 OR tekst:({termen})"
    return PREFIXES + f"""SELECT ?bepaling (SUM(?score) AS ?gewicht) (COUNT(?hit) AS ?treffers) (SAMPLE(?nr) AS ?nummer)
       (SAMPLE(?tt) AS ?titel) WHERE {{
  {{ SELECT ?hit ?score WHERE {{
    [] a inst:bwb_tekst ; luc:query {_lit(lucene)} ; luc:entities ?hit .
    ?hit luc:score ?score .
    FILTER(STRSTARTS(STR(?hit), "{NS}{_bwb(bwb_id)}{SEP}")) }} }}
  ?bepaling (bwb:heeftLid|bwb:heeftOnderdeel|bwb:heeftDivisie)* ?hit .
  ?ouder ({STRUCTUUR}) ?bepaling .
  {{ ?bepaling a bwb:Artikel }} UNION {{ ?bepaling a bwb:Divisie . FILTER NOT EXISTS {{ ?ouder a bwb:Divisie }} }}
  OPTIONAL {{ ?bepaling bwb:nummer ?nr }}
  OPTIONAL {{ ?bepaling bwb:titel ?tt }}
}} GROUP BY ?bepaling ORDER BY DESC(?gewicht) ?bepaling LIMIT {lim}"""


def definities_van(onderwerp: str, limit: int = 20) -> str:
    """Waar de wet het onderwerp zelf als begrip definieert (`bwb:definieertBegrip`), via de index –
    met dezelfde stamlogica als de opbouw. `zoek_definitie` zoekt met CONTAINS op de term en mist zo
    "invorderen van rijksbelastingen" bij het onderwerp "invordering"."""
    lim = max(1, min(int(limit), 50))
    return PREFIXES + f"""SELECT ?node (SAMPLE(?b) AS ?begrip) (SAMPLE(?lab) AS ?label) (SAMPLE(?tk) AS ?tekst)
       (SAMPLE(?j) AS ?jci) ?bwbId (SAMPLE(?ct) AS ?citeertitel) WHERE {{
  [] a inst:bwb_tekst ; luc:query {_lit(opbouw_lucene(onderwerp, veld="definieertBegrip"))} ; luc:entities ?node .
  ?node bwb:definieertBegrip ?b .
  OPTIONAL {{ ?node rdfs:label ?lab }}
  OPTIONAL {{ ?node bwb:tekst ?tk }}
  OPTIONAL {{ ?node bwb:jci ?j }}
  BIND(SUBSTR(STR(?node), {len(NS) + 1}) AS ?rest)
  BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?bwbId)
  OPTIONAL {{ ?reg a bwb:Regeling ; bwb:bwbId ?bwbId ; bwb:citeertitel ?ct }}
}} GROUP BY ?node ?bwbId ORDER BY ?node LIMIT {lim + 1}"""


def trefwoord_regelingen(onderwerp: str) -> str:
    """Regelingen waaraan de redactie (WTI-thesaurus) een trefwoord met dit onderwerp hangt
    (`dct:subject`). Een redactionele indeling, géén wettelijke duiding – zo hoort hij ook te heten."""
    stammen = [_stam(w) for w in onderwerpwoorden(onderwerp)]
    if not stammen:
        raise ValueError(f"Geen zoekbaar onderwerp in {onderwerp!r}.")
    filters = " && ".join(f"CONTAINS(LCASE(STR(?label)), {_lit(s)})" for s in stammen)
    return PREFIXES + f"""PREFIX dct: <http://purl.org/dc/terms/>
SELECT ?concept ?label ?regeling ?bwbId ?citeertitel WHERE {{
  ?concept a skos:Concept .
  FILTER(STRSTARTS(STR(?concept), "{NS}"))
  ?concept skos:prefLabel ?label .
  FILTER({filters})
  ?regeling dct:subject ?concept ; a bwb:Regeling ; bwb:bwbId ?bwbId .
  OPTIONAL {{ ?regeling bwb:citeertitel ?citeertitel }}
}} ORDER BY ?concept ?bwbId LIMIT 100"""


def zoek_opbouw(onderwerp: str, bwb_id: str | None = None, limit: int = 25, offset: int = 0,
                meer: bool = False) -> str:
    """Welke delen van de opbouw (hoofdstuk, titeldeel, afdeling, paragraaf, divisie) dragen het
    onderwerp in hun opschrift – met per deel de bepalingen die erin staan.

    Een overzichtsvraag ("welke artikelen gaan over invordering?") is een vraag naar de opbouw: de
    wetgever heeft het onderwerp al in de opschriften gegroepeerd. Een tekstzoekactie levert in plaats
    daarvan de bepalingen waarin het woord toevallig voorkomt (Iw art. 4, 63, 68) en mist de
    hoofdstukken die er echt over gaan."""
    lim = max(1, min(int(limit), 50))
    scope = f'\n  FILTER(STRSTARTS(STR(?node), "{NS}{_bwb(bwb_id)}{SEP}"))' if bwb_id else ""
    typen = ", ".join(f"bwb:{t}" for t in OPBOUW_TYPES)
    return PREFIXES + f"""SELECT ?node ?score ?soort (SAMPLE(?lab) AS ?label) (SAMPLE(?dn) AS ?nummer) (SAMPLE(?dbl) AS ?bronlabel) (SAMPLE(?j) AS ?jci) ?bwbId
       (SAMPLE(?ct) AS ?citeertitel) (COUNT(DISTINCT ?b) AS ?aantal)
       (GROUP_CONCAT(DISTINCT ?nr; separator="|") AS ?nummers) WHERE {{
  {{ SELECT ?node ?score WHERE {{
    [] a inst:bwb_tekst ; luc:query {_lit(opbouw_lucene(onderwerp))} ; luc:entities ?node .
    ?node luc:score ?score . }} }}{scope}
  ?node a ?t . FILTER(?t IN ({typen}))
  FILTER(?t != bwb:Divisie || EXISTS {{ ?node bwb:heeftDivisie ?kind }})
  BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort)
  OPTIONAL {{ ?node rdfs:label ?lab }}
  OPTIONAL {{ ?node bwb:nummer ?dn }}
  OPTIONAL {{ ?node bwb:label ?dbl }}
  OPTIONAL {{ ?node bwb:jci ?j }}
  BIND(SUBSTR(STR(?node), {len(NS) + 1}) AS ?rest)
  BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?bwbId)
  OPTIONAL {{ ?reg a bwb:Regeling ; bwb:bwbId ?bwbId ; bwb:citeertitel ?ct }}
  OPTIONAL {{
    {{ ?node ({STRUCTUUR})+ ?b . ?b a bwb:Artikel }} UNION {{ ?node bwb:heeftDivisie ?b }}
    ?b bwb:nummer ?nr
  }}
}} GROUP BY ?node ?score ?soort ?bwbId ORDER BY DESC(?score) ?node {_pagina(lim, offset, meer)}"""


def list_regelingen(limit: int = 100, offset: int = 0, meer: bool = False, naam: str | None = None) -> str:
    """Welke regelingen zitten in de graaf? – met hun officiële afkortingen.

    Die afkortingen (`bwb:afkorting`, uit de WTI-verrijking) zijn er zodat een verwijzing als "Awb"
    of "Leidr. Inv." langs de graaf naar een BWB-id te herleiden is. Zonder dat schrijft een
    aanroeper zijn eigen afkortingentabel, en die verouderde bij nl-sbb-begrip stil: AWR wees naar
    BWBR0002405 (moet BWBR0002320) en "Leidraad Inv" naar BWBR0019237 — dat ís de
    Uitvoeringsregeling Awir. Een fout nummer geeft geen fout maar de tekst van een ándere wet.

    `GROUP_CONCAT` omdat een regeling er meerdere heeft (de Uitvoeringsregeling IW er drie); zonder
    groeperen zou elke regeling net zo vaak terugkomen als ze afkortingen heeft.

    `naam` (toolreview X5 V9) houdt alleen de regelingen over waarvan de citeertitel, het opschrift of een afkorting
    het woord bevat, zonder onderscheid in hoofdletters: "het BWB-id van de Awb" kost dan één rij in plaats van een
    pagina van zestig. De afkortingen in het resultaat blijven alle afkortingen van de regeling.
    """
    filter_naam = ""
    if naam and naam.strip():
        term = _lit(naam.strip().lower())
        filter_naam = f"""
  FILTER EXISTS {{ {{ ?regeling bwb:citeertitel ?n }} UNION {{ ?regeling bwb:opschrift ?n }}
                   UNION {{ ?regeling bwb:afkorting ?n }} FILTER(CONTAINS(LCASE(STR(?n)), {term})) }}"""
    return PREFIXES + f"""SELECT ?regeling ?citeertitel ?soort
       (GROUP_CONCAT(DISTINCT ?afk; separator=" | ") AS ?afkortingen) WHERE {{
  ?regeling a bwb:Regeling .
  FILTER(STRSTARTS(STR(?regeling), "{NS}")){filter_naam}
  OPTIONAL {{ ?regeling bwb:citeertitel ?citeertitel }}
  OPTIONAL {{ ?regeling bwb:soort ?soort }}
  OPTIONAL {{ ?regeling bwb:afkorting ?afk }}
}} GROUP BY ?regeling ?citeertitel ?soort ORDER BY ?citeertitel ?regeling {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def regelingen_overzicht() -> str:
    """Elke regeling in de graaf met wat het lijstcommando `/regelingen` toont (`agent/lijsten.py`): citeertitel,
    opschrift, soort, de geldende toestand en de afkortingen. De artikelen telt `artikelen_per_regeling` apart: in één
    query vermenigvuldigen de afkortingen de artikelen. Eén rij per regeling (`GROUP BY`), op citeertitel."""
    return PREFIXES + f"""SELECT ?regeling ?citeertitel ?opschrift ?soort ?vanaf ?tot ?toestand
       (GROUP_CONCAT(DISTINCT ?afk; separator=" | ") AS ?afkortingen) WHERE {{
  ?regeling a bwb:Regeling .
  FILTER(STRSTARTS(STR(?regeling), "{NS}"))
  OPTIONAL {{ ?regeling bwb:citeertitel ?citeertitel }}
  OPTIONAL {{ ?regeling bwb:opschrift ?opschrift }}
  OPTIONAL {{ ?regeling bwb:soort ?soort }}
  OPTIONAL {{ ?regeling bwb:geldigVanaf ?vanaf }}
  OPTIONAL {{ ?regeling bwb:geldigTot ?tot }}
  OPTIONAL {{ ?regeling bwb:toestandUrl ?toestand }}
  OPTIONAL {{ ?regeling bwb:afkorting ?afk }}
}} GROUP BY ?regeling ?citeertitel ?opschrift ?soort ?vanaf ?tot ?toestand
ORDER BY ?citeertitel ?regeling LIMIT 201"""


#: Een vervallen artikel blijft in de toestand staan ("[Vervallen per …]", `bwb:status "vervallen"`), maar is geen
#: geldend artikel. Op acceptatie (29 nov 2026) waren dat er 1.778 van de 10.435, en "Artikelen" telde ze mee. Nog niet in
#: werking getreden artikelen tellen wel: die staan in de wet.
VERVALLEN_UIT = 'FILTER NOT EXISTS { ?artikel bwb:status "vervallen" }'


def artikelen_per_regeling() -> str:
    """Het aantal artikelen per regeling, langs de opbouw (`STRUCTUUR`; `bwb:bevat` bestaat niet). Een regeling zonder
    artikelen (een beleidsregel met alleen divisies) staat er niet in: die telt 0. Een vervallen artikel telt niet mee
    (`VERVALLEN_UIT`), net als in `graafstand`."""
    return PREFIXES + f"""SELECT ?regeling (COUNT(DISTINCT ?artikel) AS ?artikelen) WHERE {{
  ?regeling a bwb:Regeling .
  FILTER(STRSTARTS(STR(?regeling), "{NS}"))
  ?regeling ({STRUCTUUR})+ ?artikel .
  ?artikel a bwb:Artikel .
  {VERVALLEN_UIT}
}} GROUP BY ?regeling ORDER BY ?regeling LIMIT 201"""


def paragrafen_per_regeling() -> str:
    """Het aantal paragrafen (`bwb:Divisie`) per regeling: een beleidsregel als het Box 3-besluit of de Leidraad
    Invordering 2008 is een circulaire met genummerde paragrafen, en telt anders (bijna) geen artikelen
    (`agent/lijsten.py`)."""
    return PREFIXES + f"""SELECT ?regeling (COUNT(DISTINCT ?paragraaf) AS ?paragrafen) WHERE {{
  ?regeling a bwb:Regeling .
  FILTER(STRSTARTS(STR(?regeling), "{NS}"))
  ?regeling ({STRUCTUUR})+ ?paragraaf .
  ?paragraaf a bwb:Divisie .
}} GROUP BY ?regeling ORDER BY ?regeling LIMIT 201"""


#: De tellingen van `/graaf`, elk een subquery. De registers van de lagen en de kaders schrijft de api; zolang er geen laag
#: of werkgebied is, bestaan ze niet, en dan weigert de GraphDB-MCP elke query die hun IRI noemt ("not used in the data").
GRAAFSTAND = {
    "regelingen": f'SELECT (COUNT(DISTINCT ?r) AS ?regelingen) WHERE {{ ?r a bwb:Regeling . FILTER(STRSTARTS(STR(?r), "{NS}")) }}',
    "artikelen": ("SELECT (COUNT(DISTINCT ?artikel) AS ?artikelen) WHERE {\n"
                  f'       ?artikel a bwb:Artikel . FILTER(STRSTARTS(STR(?artikel), "{NS}")) {VERVALLEN_UIT} }}'),
    "vervallen": ("SELECT (COUNT(DISTINCT ?artikel) AS ?vervallen) WHERE {\n"
                  f'       ?artikel a bwb:Artikel ; bwb:status "vervallen" . FILTER(STRSTARTS(STR(?artikel), "{NS}")) }}'),
    "lagen": ("SELECT (COUNT(DISTINCT ?laag) AS ?lagen) WHERE {\n"
              "       GRAPH <urn:jas:graph:register:v2> { ?laag <urn:jas-ns:inGraaf> ?g } }"),
    "kaders": ("SELECT (COUNT(DISTINCT ?kader) AS ?kaders) WHERE {\n"
               "       GRAPH <urn:wa:graph:register:begrippen> { ?kader <urn:wa-ns:inGraaf> ?k } }"),
}


def graafstand() -> str:
    """De stand van de graaf voor `/graaf`: regelingen, artikelen (zonder de vervallen, die apart), de JAS-annotatielagen (register
    `urn:jas:graph:register:v2`, door de api geprojecteerd) en de begrippenkaders per werkgebied (register
    `urn:wa:graph:register:begrippen`). Eén rij; elke telling is een eigen subquery, zodat ze elkaar niet
    vermenigvuldigen. Weigert de graaf hem, dan telt `graafstand_telling` elke telling apart."""
    delen = "\n".join(f"  {{ {sub} }}" for sub in GRAAFSTAND.values())
    return PREFIXES + f"SELECT {' '.join('?' + n for n in GRAAFSTAND)} WHERE {{\n{delen}\n}} LIMIT 1"


def graafstand_telling(naam: str) -> str:
    """Eén telling uit `GRAAFSTAND`, als eigen query."""
    return PREFIXES + f"SELECT ?{naam} WHERE {{ {{ {GRAAFSTAND[naam]} }} }} LIMIT 1"


def soort_van_regelingen(bwb_ids: list[str]) -> str:
    """De soort (`bwb:soort`: wet, amvb, beleidsregel, …) van de gegeven regelingen; de BWB-id's gaan
    alleen in de vorm `BWBR…`/`BWBV…` de query in."""
    ids = [b for b in dict.fromkeys(bwb_ids) if re.fullmatch(r"BWB[RV]\d+", b or "")]
    if not ids:
        raise ValueError("geen geldige BWB-id's")
    waarden = " ".join(f"<{NS}{b}>" for b in ids)
    return PREFIXES + f"""SELECT ?regeling ?soort WHERE {{
  VALUES ?regeling {{ {waarden} }}
  OPTIONAL {{ ?regeling bwb:soort ?soort }}
}} LIMIT {len(ids) * 4}"""


def get_artikel(bwb_id: str, artikel: str) -> str:
    """Artikel met zijn leden, plus de onderdelen die rechtstreeks onder het artikel hangen, tot in de
    diepte: 'b.' en zijn '1°.' horen allebei bij de tekst.

    Die directe onderdelen (`heeftOnderdeel`) zijn er bij artikelen zónder leden – een opsomming
    a/b/c direct onder het artikel – en ontbraken volledig. Onderdelen die onder een *lid* hangen
    komen bewust niet mee: bij een definitieartikel zijn dat er tientallen. Daarvoor is `get_lid`.
    `?lidonderdelen` zegt wél dát ze er zijn: de eigen tekst van zo'n lid is vaak alleen de aanhef, en
    wie hem als het hele lid toont, laat stil de helft van de wet weg (artikel 9, lid 11 IW 1990).
    """
    iri = artikel_iri(bwb_id, artikel)
    return PREFIXES + f"""SELECT ?bestaat ?tekst ?jci ?status ?lid ?lidnummer ?lidtekst ?lidjci ?lidonderdelen ?o ?onderdeel ?onderdeeltekst WHERE {{
  BIND(EXISTS {{ <{iri}> ?p ?x }} AS ?bestaat)
  OPTIONAL {{ <{iri}> bwb:tekst ?tekst }}
  OPTIONAL {{ <{iri}> bwb:jci ?jci }}
  OPTIONAL {{ <{iri}> bwb:status ?status }}
  OPTIONAL {{
    <{iri}> bwb:heeftLid ?lid .
    FILTER(STRSTARTS(STR(?lid), "{NS}"))
    OPTIONAL {{ ?lid bwb:nummer ?lidnummer }}
    OPTIONAL {{ ?lid bwb:tekst ?lidtekst }}
    OPTIONAL {{ ?lid bwb:jci ?lidjci }}
    BIND(EXISTS {{ ?lid bwb:heeftOnderdeel ?lidonderdeel }} AS ?lidonderdelen)
    # Numeriek sorteren, niet lexicaal: anders staat lid 10 vóór lid 2. SPARQL moet het doen, want
    # de tool levert zijn rijen rechtstreeks aan het model. "1a" telt als 1 en houdt zijn plaats via ?lid.
    BIND(xsd:integer(REPLACE(STR(?lidnummer), "[^0-9].*$", "")) AS ?lidsort)
  }}
  OPTIONAL {{
    <{iri}> bwb:heeftOnderdeel+ ?o .
    FILTER(STRSTARTS(STR(?o), "{NS}"))
    OPTIONAL {{ ?o bwb:nummer ?onderdeel }}
    OPTIONAL {{ ?o bwb:tekst ?onderdeeltekst }}
    # Documentvolgorde: tekst ná een opsomming heeft geen nummer, en de IRI zegt niets over zijn plek.
    OPTIONAL {{ ?o bwb:volgnummer ?ovolg }}
  }}
}} ORDER BY ?lidsort ?lid ?ovolg ?o"""


def get_lid(bwb_id: str, artikel: str, lid: str) -> str:
    """Lid mét zijn onderdelen.

    Zonder de onderdelen is een definitielid nagenoeg leeg: artikel 2, lid 1 IW 1990 heeft als
    eigen tekst alleen "Deze wet verstaat onder:" – de 25 definities zitten in de onderdelen a t/m
    t. De agent ging dat compenseren met een reeks raw_sparql-pogingen (acht beurten voor één
    definitievraag).

    LET OP HET PREDICAAT. Dit stond op `bwb:bevat` met de toelichting "vlak opgeslagen, dus dit
    haalt ook geneste onderdelen op". Dat predicaat bestaat niet: de importer schrijft
    `HEEFT_ONDERDEEL` (`bwb-import/app/collect.py:356`), wat via `rdf_vocab._camel` het predicaat
    `bwb:heeftOnderdeel` wordt, en de ontologie kent geen `bevat` – ook niet af te leiden, want de
    ruleset kan alleen materialiseren wat gedeclareerd is. De subquery matchte dus nooit iets en
    deze tool heeft nooit één onderdeel geleverd; `tests/test_queries.py` toetste alleen de
    querytekst, niet of er data terugkwam.

    En het is géén vlakke opslag maar een boom: `collect.py:361` roept zichzelf recursief aan voor
    `subonderdelen`, dus 'aa.' hangt onder het lid en '1°' onder 'aa.'. Vandaar het pad `+`.
    """
    iri = lid_iri(bwb_id, artikel, lid)
    # Eén rij per onderdeel (de handler zet de lidvelden één keer apart en pagineert op hele
    # onderdelen). Vroeger zaten ze in één GROUP_CONCAT-cel om onder de 8000-tekenkap te blijven –
    # één cel kan niet op een onderdeelgrens worden voortgezet, rijen wel.
    return PREFIXES + f"""SELECT ?bestaat ?nummer ?tekst ?jci ?status ?o ?onummer ?otekst ?ojci ?ovolg WHERE {{
  BIND(EXISTS {{ <{iri}> ?p ?x }} AS ?bestaat)
  OPTIONAL {{ <{iri}> bwb:nummer ?nummer }}
  OPTIONAL {{ <{iri}> bwb:tekst ?tekst }}
  OPTIONAL {{ <{iri}> bwb:jci ?jci }}
  # De bron zet de status op het artikel, niet op het lid.
  OPTIONAL {{ ?artikel bwb:heeftLid <{iri}> ; bwb:status ?status }}
  OPTIONAL {{
    <{iri}> bwb:heeftOnderdeel+ ?o .
    FILTER(STRSTARTS(STR(?o), "{NS}"))
    OPTIONAL {{ ?o bwb:nummer ?onummer }}
    OPTIONAL {{ ?o bwb:tekst ?otekst }}
    # De jci van het onderdeel zélf: anders citeert de agent "onderdeel k" met de vindplaats van
    # het hele definitielid.
    OPTIONAL {{ ?o bwb:jci ?ojci }}
    # Documentvolgorde: 'aa.' staat ná 'z.', en tekst ná een opsomming heeft geen nummer.
    OPTIONAL {{ ?o bwb:volgnummer ?ovolg }}
  }}
}} ORDER BY ?ovolg ?o"""


def get_bepaling(bwb_id: str, nummer: str) -> str:
    """Haal een bepaling op via haar `bwb:nummer` binnen de regeling – werkt voor artikelen ("9",
    "25", "22a") én divisies/decimale nummers ("9.1") van beleidsregels/circulaires (bv. de Leidraad
    Invordering 2008), waar het artikel/lid-IRI-patroon niet opgaat.

    **`bwb:tekst` is OPTIONEEL, en dat is geen finesse.** Eist de query hem hard, dan geeft deze
    tool niets terug voor een bepaling die wél bestaat: Leidraad-bepaling 25.1 heeft nul tekens
    eigen tekst en vijftien subdivisies met 7842 tekens eronder (live gemeten). De ophaal-agent moet
    volgens zijn instructie "eindigen met een geslaagde get_bepaling-call die de tekst teruggaf" –
    en dat kan dan niet, voor precies de bepalingen waar een jurist mee werkt.

    **Een container noemt zijn subdivisies, met hun tekst.** Alleen de eigen tekst teruggeven zou bij zo'n
    bepaling een lege regel opleveren met een `200` eromheen — stil onvolledig, het gevaarlijkste geval.
    De `?sub`-tak levert daarom per subdivisie nummer, label en tekst; `?subdieper` zegt of ze zelf nog
    subdivisies of onderdelen heeft. De tool pagineert op hele subdivisies en zet alleen een te lange
    tekst als begin neer (`tools._h_get_bepaling`). Eerst kwam hier alleen het begin (200 tekens): dan
    las Lex een hele divisie van de Leidraad en was geen passage te citeren (eindmeting spoor X, BK-05).

    De subquery kiest één node, met voorrang voor die mét eigen tekst — een nummer kan binnen een
    regeling meer dan één node raken, en dan wil je de inhoudelijke.
    """
    lit = _lit(_nummer_vrij(nummer))
    scope = f"{NS}{_bwb(bwb_id)}"
    return PREFIXES + f"""SELECT ?node ?nummer ?tekst ?label ?jci ?status ?soort ?sub ?subnummer ?sublabel ?subtekst ?subdieper WHERE {{
  {{ SELECT DISTINCT ?node ?tekst WHERE {{
      ?node bwb:nummer {lit} .
      FILTER(STRSTARTS(STR(?node), "{scope}"))
      OPTIONAL {{ ?node bwb:tekst ?tekst }}
      OPTIONAL {{ ?node {BEVAT} ?kind }}
      FILTER(BOUND(?tekst) || BOUND(?kind))
    }} ORDER BY DESC(BOUND(?tekst)) LIMIT 1 }}
  BIND({lit} AS ?nummer)
  OPTIONAL {{ ?node rdfs:label ?label }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{ ?node a ?t . FILTER(?t IN ({", ".join(CONCRETE_TYPES)})) BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort) }}
  OPTIONAL {{
    ?node (bwb:heeftDivisie|bwb:heeftArtikel) ?sub .
    FILTER(STRSTARTS(STR(?sub), "{scope}"))
    OPTIONAL {{ ?sub bwb:nummer ?subnummer }}
    OPTIONAL {{ ?sub rdfs:label ?sublabel }}
    OPTIONAL {{ ?sub bwb:tekst ?subtekst }}
    BIND(EXISTS {{ ?sub (bwb:heeftDivisie|bwb:heeftArtikel|bwb:heeftOnderdeel) ?dieper }} AS ?subdieper)
  }}
}} ORDER BY ?sub"""


def bepaling_onderdelen(iri: str) -> str:
    """De onderdelen van één bepaling (`heeftOnderdeel+`), met nummer, tekst, jci en volgnummer: de opsomming ván een
    divisie van een beleidsregel ("– conserverende aanslagen, en"). Los van `get_bepaling`, want samen met de subdivisies
    vermenigvuldigen de twee takken elkaar. Zonder deze lezing las Lex bij Leidraad 25.3a.1 alleen de aanhef, en miste de
    contenttoets de uitzonderingen in de opsomming (meting C5, 26 nov 2026)."""
    return PREFIXES + f"""SELECT ?o ?onummer ?otekst ?ojci ?ovolg WHERE {{
  <{iri}> bwb:heeftOnderdeel+ ?o .
  FILTER(STRSTARTS(STR(?o), "{NS}"))
  OPTIONAL {{ ?o bwb:nummer ?onummer }}
  OPTIONAL {{ ?o bwb:tekst ?otekst }}
  OPTIONAL {{ ?o bwb:jci ?ojci }}
  OPTIONAL {{ ?o bwb:volgnummer ?ovolg }}
}} ORDER BY ?ovolg ?o LIMIT 200"""


def get_regeling_info(bwb_id: str) -> str:
    """Metadata van één regeling, inclusief de WTI-verrijking – in ÉÉN rij.

    `afkorting`, `alternatieveTitel`, `eerstverantwoordelijke`, `dossier`, de publicatiegegevens en
    de `toestandUrl` komen mee. Die laatste is niet cosmetisch:
    hij zegt wélke toestand er geïmporteerd is, en dat is de vraag die elke annotatie impliciet
    beantwoordt.

    **Meerwaardige velden worden gebundeld, niet vermenigvuldigd.** Met losse OPTIONALs levert elk
    extra meerwaardig veld een cartesisch product: de Invorderingswet heeft 2 afkortingen ("IW",
    "Iw 1990") en 3 ondertekenaars, en dat geeft **zes** vrijwel identieke rijen (live gemeten).
    Het model krijgt zo zes keer dezelfde wet voorgeschoteld en kan er niet uit aflezen wat nu de
    afkorting ís.

    Dezelfde oplossing als in `get_lid` voor de onderdelen: `GROUP_CONCAT` per meerwaardig veld.
    `SAMPLE` voor de rest is veilig omdat die velden per regeling één waarde hebben — en waar dat
    onverhoopt niet zo is, is één waarde nog altijd beter dan een rijenexplosie.

    """
    iri = regeling_iri(bwb_id)
    return PREFIXES + f"""SELECT
       (SAMPLE(?ct) AS ?citeertitel) (SAMPLE(?op) AS ?opschrift)
       (GROUP_CONCAT(DISTINCT ?afk; separator=" | ") AS ?afkorting)
       (GROUP_CONCAT(DISTINCT ?alt; separator=" | ") AS ?alternatieveTitel)
       (SAMPLE(?srt) AS ?soort) (SAMPLE(?gv) AS ?geldigVanaf) (SAMPLE(?gt) AS ?geldigTot)
       (SAMPLE(?tu) AS ?toestandUrl)
       (GROUP_CONCAT(DISTINCT ?orgl; separator=" | ") AS ?organisatie)
       (SAMPLE(?ev) AS ?eerstverantwoordelijke)
       (GROUP_CONCAT(DISTINCT ?ondl; separator=" | ") AS ?ondertekenaar)
       (SAMPLE(?od) AS ?ondertekeningsdatum) (SAMPLE(?ud) AS ?uitgiftedatum)
       (SAMPLE(?pj) AS ?publicatiejaar) (SAMPLE(?pn) AS ?publicatienr) (SAMPLE(?ds) AS ?dossier)
    WHERE {{
  OPTIONAL {{ <{iri}> bwb:citeertitel ?ct }}
  OPTIONAL {{ <{iri}> bwb:opschrift ?op }}
  OPTIONAL {{ <{iri}> bwb:afkorting ?afk }}
  OPTIONAL {{ <{iri}> bwb:alternatieveTitel ?alt }}
  OPTIONAL {{ <{iri}> bwb:soort ?srt }}
  OPTIONAL {{ <{iri}> bwb:geldigVanaf ?gv }}
  OPTIONAL {{ <{iri}> bwb:geldigTot ?gt }}
  OPTIONAL {{ <{iri}> bwb:toestandUrl ?tu }}
  OPTIONAL {{ <{iri}> bwb:eerstverantwoordelijke ?ev }}
  OPTIONAL {{ <{iri}> bwb:ondertekeningsdatum ?od }}
  OPTIONAL {{ <{iri}> bwb:uitgiftedatum ?ud }}
  OPTIONAL {{ <{iri}> bwb:publicatiejaar ?pj }}
  OPTIONAL {{ <{iri}> bwb:publicatienr ?pn }}
  OPTIONAL {{ <{iri}> bwb:dossier ?ds }}
  OPTIONAL {{ <{iri}> bwb:uitgegevenDoor ?org . OPTIONAL {{ ?org rdfs:label ?orgl }} }}
  OPTIONAL {{ <{iri}> bwb:ondertekendDoor ?ond . OPTIONAL {{ ?ond rdfs:label ?ondl }} }}
}}"""


def follow_verwijzingen(bwb_id: str, artikel: str, lid: str | None = None, limit: int = 50,
                        offset: int = 0, meer: bool = False) -> str:
    """Uitgaande verwijzingen — van de bepaling ZELF én van haar leden en onderdelen.

    **Waarom die uitbreiding.** Verwijzingen hangen in deze graaf overwegend aan het lid, niet aan
    het artikel. Graafbreed gemeten: 1386 op leden, 940 op divisies, 589 op onderdelen, 431 op
    artikelen, 142 op bijlagen. Wie alleen naar het artikel kijkt, ziet dus ongeveer een zesde van
    alles wat er staat. Voor artikel 36 IW 1990 — het aansprakelijkheidsartikel — betekent dat: nul
    verwijzingen gemeld, vijf aanwezig.

    Dat is geen randgeval maar de hoofdvraag van het volg-beleid ("waar verwijst deze bepaling
    naartoe"), en het antwoord zou stil onvolledig zijn: geen fout, geen lege tool, gewoon "niets
    gevonden" op een artikel dat vol verwijzingen staat.

    `?vanuit` zegt uit welk lid of onderdeel de verwijzing komt, want zonder die kolom kan het model
    de vindplaats niet noemen en lijkt het alsof het artikel als geheel verwijst. Geef je een `lid`
    mee, dan blijft de tool scherp op dat lid en zijn onderdelen.

    `?naar` is daarnaast een kale IRI; om het model niet per verwijzing te laten raden waar hij
    heen wijst, komen label, jci, BWB-id en citeertitel van het doel mee. Het doel hoeft niet in de
    graaf te zitten (open-world: een verwijzing naar een nog niet geïmporteerde wet), vandaar dat
    alles OPTIONAL is — een verwijzing met alleen een IRI is nog steeds een verwijzing.
    """
    return PREFIXES + f"""SELECT ?vanuit ?ankerTekst ?naar ?soort ?doelSoort ?doelLabel ?doelJci ?doelBwb ?doelRegeling WHERE {{
  {node_patroon(bwb_id, artikel, lid)}
  {{ ?node bwb:heeftVerwijzing ?v . BIND("de bepaling zelf" AS ?vanuit) }}
  UNION {{ ?node (bwb:heeftLid|bwb:heeftOnderdeel)+ ?deel . ?deel bwb:heeftVerwijzing ?v .
    FILTER(STRSTARTS(STR(?deel), "{NS}"))
    OPTIONAL {{ ?deel rdfs:label ?deellabel }}
    BIND(COALESCE(?deellabel, STR(?deel)) AS ?vanuit) }}
  OPTIONAL {{ ?v bwb:ankerTekst ?ankerTekst }}
  OPTIONAL {{ ?v bwb:soort ?soort }}
  OPTIONAL {{ ?v bwb:doelSoort ?doelSoort }}
  OPTIONAL {{
    ?v bwb:naar ?naar .
    # COALESCE(rdfs:label, bwb:doelLabel): een geïmporteerd doel draagt zijn eigen naam, een
    # nog-niet-geïmporteerd doel het leesbare fallback-label dat de importer meegaf. Die fallback
    # staat bewust niet op rdfs:label: omdat elke wet in een eigen named graph zit, verschijnt hij
    # daar náást het echte label — en levert deze query elke verwijzing dubbel op.
    OPTIONAL {{ ?naar rdfs:label ?eigenLabel }}
    OPTIONAL {{ ?naar bwb:doelLabel ?stubLabel }}
    BIND(COALESCE(?eigenLabel, ?stubLabel) AS ?doelLabel)
    OPTIONAL {{ ?naar bwb:jci ?doelJci }}
    # Het BWB-id staat als property alléén op de Regeling, niet op het artikel. Afleiden uit de
    # IRI is hier betrouwbaar omdat `rdf_vocab.by_ref_key` het altijd als eerste segment na de
    # basis zet: urn:bwb:BWBR0002471:artikel:9 → BWBR0002471.
    BIND(SUBSTR(STR(?naar), {len(NS) + 1}) AS ?rest)
    BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?doelBwb)
    OPTIONAL {{ ?dr a bwb:Regeling ; bwb:bwbId ?doelBwb ; bwb:citeertitel ?doelRegeling }}
  }}
}} ORDER BY ?vanuit ?naar ?ankerTekst ?soort ?doelSoort ?doelLabel ?doelJci ?doelRegeling {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def verwijst_naar_deze(bwb_id: str, artikel: str, lid: str | None = None, limit: int = 50,
                       offset: int = 0, meer: bool = False) -> str:
    """INKOMENDE verwijzingen op bepalingniveau: welke tekstdelen citeren dit artikel/lid?

    Dit is niet hetzelfde als `referenced_by`, en het verschil is het hele punt. `referenced_by`
    bevraagt `bwb:verwijzingDoor`, een WTI-relatie die naar een **Regeling** wijst: "de
    Uitvoeringsregeling verwijst ergens naar dit artikel". Bruikbaar, maar het antwoord op
    "wáár dan" ontbreekt.

    Deze query loopt de feitelijke citatiegraaf terug — `?bron bwb:verwijstNaar <node>` en de
    gereïficeerde vorm `?v bwb:naar <node>` — en levert de citerende bepaling zelf, mét haar
    ankertekst. Dat is de vraag die het volg-beleid voor verwijzingen stelt bij het afbakenen van
    een werkgebied.

    Beide vormen in één UNION omdat de importer ze allebei schrijft en ze niet altijd samenvallen:
    de directe `verwijstNaar` staat op het citerende tekstdeel, de reïficatie draagt de metadata.
    `DISTINCT` vangt de overlap.
    """
    lim = max(1, min(int(limit), 200))
    return PREFIXES + f"""SELECT DISTINCT ?bron ?bronLabel ?bronJci ?ankerTekst ?soort WHERE {{
  {node_patroon(bwb_id, artikel, lid)}
  # Een verwijzing wijst naar het lid of onderdeel dat ze noemt: wie een artikel vraagt, wil die ook.
  ?node (bwb:heeftLid|bwb:heeftOnderdeel)* ?doel .
  {{
    ?bron bwb:verwijstNaar ?doel .
  }} UNION {{
    ?v bwb:naar ?doel .
    ?bron bwb:heeftVerwijzing ?v .
    OPTIONAL {{ ?v bwb:ankerTekst ?ankerTekst }}
    OPTIONAL {{ ?v bwb:soort ?soort }}
  }}
  FILTER(STRSTARTS(STR(?bron), "{NS}"))
  OPTIONAL {{ ?bron rdfs:label ?eigenLabel }}
  OPTIONAL {{ ?bron bwb:doelLabel ?stubLabel }}
  BIND(COALESCE(?eigenLabel, ?stubLabel) AS ?bronLabel)
  OPTIONAL {{ ?bron bwb:jci ?bronJci }}
}} ORDER BY ?bron ?ankerTekst ?soort ?bronLabel ?bronJci {_pagina(lim, offset, meer)}"""


#: Het BWB-id vooraan een graaf-IRI (`urn:bwb:BWBR…:…`).
_BWB_UIT_IRI = re.compile(rf"^{re.escape(NS)}(BWB[RV]\d+)")

#: De `bwb:soort` van een regeling die gepubliceerd beleid is (rang 2); gelijk aan `bronmodel.rang.BELEIDSSOORTEN`.
BELEIDSSOORTEN = ("beleidsregel", "circulaire")


def verwezen_door_per_rang(bwb_id: str, artikel: str, lid: str | None = None, *, beleid: bool, limit: int = 50,
                           offset: int = 0, meer: bool = False) -> str:
    """De bepalingen die naar deze verwijzen (zoals `verwijst_naar_deze`), gesplitst op de soort van hun regeling:
    met `beleid` alleen beleidsregels en circulaires, anders de rest. Eén rij per citerende bepaling.

    Waarom gesplitst in de graaf en niet achteraf (omgevingstool, X2b): de inkomende verwijzingen staan op IRI-volgorde,
    en de Leidraad bij art. 25 Iw stond in `verwijst_naar_deze` pas op pagina 6 (meting X0b zonder model). Een telling
    over de eerste 200 rijen zou haar bij een veelgenoemd artikel missen. De regeling van de bron volgt uit haar IRI
    (het BWB-id is het eerste segment na de basis, `rdf_vocab.by_ref_key`)."""
    lim = max(1, min(int(limit), 200))
    soorten = ", ".join(f'"{x}"' for x in BELEIDSSOORTEN)
    filter_ = (f"FILTER(BOUND(?rs) && LCASE(STR(?rs)) IN ({soorten}))" if beleid
               else f"FILTER(!BOUND(?rs) || LCASE(STR(?rs)) NOT IN ({soorten}))")
    return PREFIXES + f"""SELECT ?bron (SAMPLE(?bl) AS ?bronLabel) (SAMPLE(?bj) AS ?bronJci) (SAMPLE(?at) AS ?ankerTekst)
       (SAMPLE(?ct) AS ?citeertitel) (SAMPLE(?bn) AS ?bepalingNummer) (SAMPLE(?bs) AS ?bepalingSoort) WHERE {{
  {node_patroon(bwb_id, artikel, lid)}
  ?node (bwb:heeftLid|bwb:heeftOnderdeel)* ?doel .
  {{ ?bron bwb:verwijstNaar ?doel . }}
  UNION {{ ?v bwb:naar ?doel . ?bron bwb:heeftVerwijzing ?v . OPTIONAL {{ ?v bwb:ankerTekst ?at }} }}
  FILTER(STRSTARTS(STR(?bron), "{NS}"))
  BIND(IRI(CONCAT("{NS}", STRBEFORE(SUBSTR(STR(?bron), {len(NS) + 1}), "{SEP}"))) AS ?reg)
  OPTIONAL {{ ?reg bwb:soort ?rs }}
  OPTIONAL {{ ?reg bwb:citeertitel ?ct }}
  {filter_}
  OPTIONAL {{ ?bron rdfs:label ?eigenLabel }}
  OPTIONAL {{ ?bron bwb:doelLabel ?stubLabel }}
  BIND(COALESCE(?eigenLabel, ?stubLabel) AS ?bl)
  OPTIONAL {{ ?bron bwb:jci ?bj }}
  # De bepaling (artikel of divisie) waarin de verwijzing staat, met haar nummer: daarmee is de volgende stap één
  # leesaanroep (`get_artikel` of `get_bepaling`), ook als de verwijzing in een lid of onderdeel staat.
  OPTIONAL {{ ?bep (bwb:heeftLid|bwb:heeftOnderdeel)* ?bron . ?bep a ?bt .
    FILTER(?bt IN (bwb:Artikel, bwb:Divisie)) ?bep bwb:nummer ?bn . BIND(STRAFTER(STR(?bt), "{ONTOLOGIE}") AS ?bs) }}
}} GROUP BY ?bron ORDER BY ?bron {_pagina(lim, offset, meer)}"""


def omgeving_plaats(bwb_id: str, artikel: str, lid: str | None = None) -> str:
    """De plaats van een bepaling (omgevingstool, X2b): de twee delen erboven, haar leden (alleen het nummer) en de
    bepaling ervoor en erna. Dezelfde takken als `context` (4, 5, 9), zonder tekst en zonder de verwijzingen, die in
    hun eigen soort staan; zo blijft het een handvol rijen."""
    return PREFIXES + f"""SELECT ?relatie ?a ?b WHERE {{
  {node_patroon(bwb_id, artikel, lid)}
  {{ BIND("1-staat-in" AS ?relatie) ?p {BEVAT} ?node .
    FILTER(STRSTARTS(STR(?p), "{NS}"))
    OPTIONAL {{ ?p rdfs:label ?pl }} OPTIONAL {{ ?p bwb:titel ?pt }}
    BIND(COALESCE(?pl, ?pt) AS ?a) BIND(STR(?p) AS ?b) }}
  UNION {{ BIND("2-staat-in" AS ?relatie) ?g {BEVAT} ?tussen . ?tussen {BEVAT} ?node .
    FILTER(STRSTARTS(STR(?g), "{NS}"))
    OPTIONAL {{ ?g rdfs:label ?gl }} OPTIONAL {{ ?g bwb:titel ?gt }}
    BIND(COALESCE(?gl, ?gt) AS ?a) BIND(STR(?g) AS ?b) }}
  UNION {{ BIND("3-lid" AS ?relatie) ?node bwb:heeftLid ?l .
    FILTER(STRSTARTS(STR(?l), "{NS}")) OPTIONAL {{ ?l bwb:nummer ?a }} BIND(STR(?l) AS ?b) }}
  UNION {{ BIND("4-vorige" AS ?relatie) ?node bwb:volgtOp ?vorige .
    OPTIONAL {{ ?vorige rdfs:label ?a }} BIND(STR(?vorige) AS ?b) }}
  UNION {{ BIND("5-volgende" AS ?relatie) ?volgende bwb:volgtOp ?node .
    OPTIONAL {{ ?volgende rdfs:label ?a }} BIND(STR(?volgende) AS ?b) }}
}} ORDER BY ?relatie ?b ?a LIMIT 101"""


def referenced_by(bwb_id: str, artikel: str, limit: int = 50, offset: int = 0, meer: bool = False) -> str:
    """Welke REGELINGEN naar dit tekstdeel verwijzen (WTI-relatie `verwijzingDoor`).

    Regelingniveau, bewust: dit is de vogelvlucht. Wil je de citerende bepaling zelf zien, gebruik
    dan `verwijst_naar_deze`.
    """
    return PREFIXES + f"""SELECT DISTINCT ?regeling ?citeertitel WHERE {{
  {node_patroon(bwb_id, artikel)}
  ?node bwb:verwijzingDoor ?regeling .
  FILTER(STRSTARTS(STR(?regeling), "{NS}"))
  OPTIONAL {{ ?regeling bwb:citeertitel ?citeertitel }}
}} ORDER BY ?citeertitel ?regeling {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def resolve_begrip(term: str, limit: int = 25, offset: int = 0, meer: bool = False) -> str:
    """Thesaurustermen (`urn:bwb:begrip:…`) waarvan het label de term bevat.

    Het filter op de eigen IRI-ruimte is nodig omdat de JAS-annotatielagen in dezelfde graaf staan:
    hun ontologie brengt de dertien JAS-klassen én alle reviewwaarden ("voorgesteld",
    "rood", …) als `skos:Concept` mee. Zonder filter antwoordt "recht" met Rechtssubject en
    Rechtsobject – methodebegrippen, geen wettelijke. `tests/test_annotatielaag_isolatie.py`.
    """
    return PREFIXES + f"""SELECT DISTINCT ?concept ?label ?related WHERE {{
  ?concept a skos:Concept .
  FILTER(STRSTARTS(STR(?concept), "{NS}"))
  {{ ?concept skos:prefLabel ?label }} UNION {{ ?concept rdfs:label ?label }}
  FILTER(CONTAINS(LCASE(STR(?label)), LCASE({_lit(term)})))
  OPTIONAL {{ ?concept skos:related|skos:broader|skos:narrower ?related }}
}} ORDER BY ?concept ?label ?related {_pagina(max(1, min(int(limit), 100)), offset, meer)}"""


def count_by_type() -> str:
    return PREFIXES + f"""SELECT ?type (COUNT(DISTINCT ?s) AS ?aantal) WHERE {{
  ?s a ?type .
  FILTER(STRSTARTS(STR(?s), "{NS}"))
}} GROUP BY ?type ORDER BY DESC(?aantal)"""


def context(bwb_id: str, artikel: str, lid: str | None = None, limit: int = 100, offset: int = 0,
            meer: bool = False) -> str:
    """GraphRAG-subgraaf: de bepaling met haar structurele buurt in één query.

    Levert per relatie-soort (?relatie) een rij: de bepaling zelf (label/tekst/jci), de bevattende
    structuurdelen, de leden, de uitgaande verwijzingen, wie ernaar verwijst en de buren in het
    document. Zo ziet het model de bepaling ingebed in samenhang i.p.v. losse triples. Eén
    round-trip via UNION.

    TWEE REPARATIES die je moet kennen bij het lezen van oude antwoorden:

    1. **`4-bevat-door` matchte nooit iets.** De tak stond op `?p bwb:bevat <node>`, en `bwb:bevat`
       bestaat niet — de importer schrijft per niveau een eigen `heeft…`-predicaat. Van alle takken
       was juist die de reden dat deze tool "context" heet, en hij is altijd leeg geweest. Nu loopt
       hij over `BEVAT`, met een tweede tak voor de grootouder: het hoofdstuk waar het artikel in
       zit is voor een jurist relevanter dan de vaststelling dat een lid in een artikel zit.
    2. **Divisies deden niet mee.** `artikel_iri` weigert een punt, dus voor elke Leidraad-bepaling
       gaf deze tool niets. Nu via `node_patroon`.

    `7-verwezen-door` blijft op het ARTIKEL staan (`?art`), niet op het lid: `verwijzingDoor` is een
    WTI-relatie die de redactie op artikelniveau legt. Bij een divisie valt `?art` samen met `?node`.
    """
    node = node_patroon(bwb_id, artikel, lid)
    # Het artikel als aparte binding: bij een lid wil je de verwijzingen náár het ARTIKEL zien,
    # want `verwijzingDoor` legt de redactie op artikelniveau. Bij een divisie of zonder lid valt
    # het artikel samen met de node zelf.
    art = (
        f"BIND(<{artikel_iri(bwb_id, artikel)}> AS ?art)"
        if lid and is_artikelnummer(artikel)
        else "BIND(?node AS ?art)"
    )
    return PREFIXES + f"""SELECT ?relatie ?a ?b WHERE {{
  {node}
  {art}
  {{ BIND("1-zelf-label" AS ?relatie) ?node rdfs:label ?a . }}
  UNION {{ BIND("2-zelf-tekst" AS ?relatie) ?node bwb:tekst ?a . }}
  UNION {{ BIND("3-zelf-jci" AS ?relatie) ?node bwb:jci ?a . }}
  UNION {{ BIND("4-bevat-door" AS ?relatie) ?p {BEVAT} ?node .
    FILTER(STRSTARTS(STR(?p), "{NS}"))
    OPTIONAL {{ ?p rdfs:label ?pl }} OPTIONAL {{ ?p bwb:titel ?pt }}
    BIND(COALESCE(?pl, ?pt) AS ?a) BIND(STR(?p) AS ?b) }}
  UNION {{ BIND("4-bevat-door-2" AS ?relatie) ?g {BEVAT} ?tussen . ?tussen {BEVAT} ?node .
    FILTER(STRSTARTS(STR(?g), "{NS}"))
    OPTIONAL {{ ?g rdfs:label ?gl }} OPTIONAL {{ ?g bwb:titel ?gt }}
    BIND(COALESCE(?gl, ?gt) AS ?a) BIND(STR(?g) AS ?b) }}
  UNION {{ BIND("5-lid" AS ?relatie) ?node bwb:heeftLid ?l .
    FILTER(STRSTARTS(STR(?l), "{NS}")) OPTIONAL {{ ?l bwb:nummer ?a }} OPTIONAL {{ ?l bwb:tekst ?b }} }}
  UNION {{ BIND("6-verwijst-naar" AS ?relatie) ?node bwb:heeftVerwijzing ?v .
    OPTIONAL {{ ?v bwb:ankerTekst ?a }} OPTIONAL {{ ?v bwb:naar ?b }} }}
  # Verwijzingen hangen overwegend aan het LID, niet aan het artikel (1386 tegen 431, live
  # gemeten). Keek deze tak alleen naar de node zelf, dan meldde `get_context` op artikel 36 IW
  # nul verwijzingen terwijl er vijf zijn — precies de blinde vlek die `follow_verwijzingen` al
  # had. Een aparte relatie-naam houdt zichtbaar dat ze uit een onderliggend lid komen; wélk lid
  # vertelt `follow_verwijzingen` met zijn ?vanuit-kolom.
  UNION {{ BIND("6-verwijst-naar-uit-lid" AS ?relatie)
    ?node (bwb:heeftLid|bwb:heeftOnderdeel)+ ?deel . ?deel bwb:heeftVerwijzing ?v2 .
    FILTER(STRSTARTS(STR(?deel), "{NS}"))
    OPTIONAL {{ ?v2 bwb:ankerTekst ?a }} OPTIONAL {{ ?v2 bwb:naar ?b }} }}
  UNION {{ BIND("7-verwezen-door" AS ?relatie) ?art bwb:verwijzingDoor ?r .
    FILTER(STRSTARTS(STR(?r), "{NS}")) OPTIONAL {{ ?r bwb:citeertitel ?a }} BIND(STR(?r) AS ?b) }}
  UNION {{ BIND("8-verwezen-door-bepaling" AS ?relatie)
    ?node (bwb:heeftLid|bwb:heeftOnderdeel)* ?doel . ?bron bwb:verwijstNaar ?doel .
    FILTER(STRSTARTS(STR(?bron), "{NS}"))
    OPTIONAL {{ ?bron rdfs:label ?a }} BIND(STR(?bron) AS ?b) }}
  UNION {{ BIND("9-volgt-op" AS ?relatie) ?node bwb:volgtOp ?vorige .
    OPTIONAL {{ ?vorige rdfs:label ?a }} BIND(STR(?vorige) AS ?b) }}
  UNION {{ BIND("9-gevolgd-door" AS ?relatie) ?volgende bwb:volgtOp ?node .
    OPTIONAL {{ ?volgende rdfs:label ?a }} BIND(STR(?volgende) AS ?b) }}
}} ORDER BY ?relatie ?b ?a {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


# ------------------------------------------------------------------
# Structuur, begrippen, herkomst en tijd
#
# Deze bouwers ontsluiten wat de importer wél schrijft maar de toollaag lang niet bevroeg. De
# ontologie van `tools/bwb-import` telt ~24 object- en ~45 dataproperties; de agent raakte er een
# kleine helft van. Wat niet in een tool zit, bestaat voor het model niet — en `raw_sparql` hielp
# daar niet tegen, want de predicaatnamen stonden nergens waar het model ze kon lezen.
# ------------------------------------------------------------------

def _structuur_iri(bwb_id: str, iri: str) -> str:
    """Een graaf-IRI als ingang voor `inhoudsopgave(vanaf=…)`, gecontroleerd: hij moet een bronnode
    van déze regeling zijn (`bronmodel.vindplaats`). Een nummer als "1" is dubbelzinnig (afdeling 1
    komt in elk hoofdstuk terug); de IRI die een ingeklapt deel in het resultaat draagt niet."""
    from bronmodel.vindplaats import vindplaats

    vp = vindplaats(iri)
    if vp is None or vp.bwb_id != _bwb(bwb_id) or vp.soort == "regeling":
        raise ValueError(f"Geen deel van {bwb_id}: {iri!r}")
    return vp.bron_iri


def _inhoud_wortel(bwb_id: str, vanaf: str | None) -> str:
    """Het patroon dat `?node` bindt aan het deel waar de inhoudsopgave begint: een IRI, een nummer of de regeling."""
    return (f"BIND(<{_structuur_iri(bwb_id, vanaf)}> AS ?node)" if vanaf and vanaf.startswith(NS)
            else node_patroon(bwb_id, vanaf) if vanaf else f'BIND(<{regeling_iri(bwb_id)}> AS ?node)')


def structuurdeel(bwb_id: str, vanaf: str) -> str:
    """Het deel zelf waar `inhoudsopgave(vanaf=…)` begint, met zijn directe ouder: één rij, of geen als het deel niet in
    de regeling staat.

    Nodig omdat de inhoudsopgave alleen containerniveaus volgt (`STRUCTUUR`). Onder een bepaling – een artikel van een
    wet, een divisie als 1.1.2 van de Leidraad Invordering 2008 – hangen alleen leden en onderdelen, dus geeft de
    inhoudsopgave daar nul rijen. Dat is geen fout maar een antwoord: dit deel is een bepaling, zijn tekst lees je met
    `get_bepaling`/`get_artikel`. Deze vraag onderscheidt dat van een deel dat er niet is (acceptatie 23 nov 2026:
    "bekijkt de opbouw van Leidraad Invordering 2008 · gaf een fout", terwijl 1.1.2 er gewoon stond)."""
    typen = ", ".join(CONCRETE_TYPES)
    return PREFIXES + f"""SELECT ?node ?soort ?nummer ?titel ?ouder ?oudersoort ?oudernummer WHERE {{
  {_inhoud_wortel(bwb_id, vanaf)}
  ?node a ?t . FILTER(?t IN ({typen})) BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort)
  OPTIONAL {{ ?node bwb:nummer ?nummer }}
  OPTIONAL {{ ?node bwb:titel ?titel }}
  OPTIONAL {{ ?o {STRUCTUUR} ?node . BIND(STR(?o) AS ?ouder)
             OPTIONAL {{ ?o bwb:nummer ?oudernummer }}
             OPTIONAL {{ ?o a ?ot . FILTER(?ot IN ({typen})) BIND(STRAFTER(STR(?ot), "{ONTOLOGIE}") AS ?oudersoort) }} }}
}} LIMIT 1"""


#: De soortwoorden waarmee een jurist of het model een structuurdeel noemt ("hoofdstuk VIIIA", "afdeling 2.3"), naar het
#: type in de graaf.
STRUCTUURWOORDEN = {"hoofdstuk": "Hoofdstuk", "titel": "Titeldeel", "titeldeel": "Titeldeel", "afdeling": "Afdeling",
                    "paragraaf": "Paragraaf", "§": "Paragraaf", "divisie": "Divisie"}
_STRUCTUURNUMMER_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.]{0,19}$")


def structuurdelen_op_nummer(bwb_id: str, nummer: str, soort: str | None = None) -> str:
    """De structuurdelen van één regeling (hoofdstuk, titeldeel, afdeling, paragraaf, divisie) met dit `bwb:nummer`,
    eventueel van één soort. Een hoofdstuk als "VIIIA" (AWR) is geen bepalingsnummer en geen artikel: `inhoudsopgave`
    zocht het als bepaling en weigerde het als tikfout (eindmeting spoor X, BK-19). Een nummer kan in meer delen
    terugkomen (afdeling 1 in elk hoofdstuk); de aanroeper kiest pas als er precies één is."""
    if not _STRUCTUURNUMMER_RE.match(nummer):
        raise ValueError(f"Ongeldig nummer van een structuurdeel: {nummer!r}")
    typen = [f"bwb:{soort}"] if soort else ["bwb:Hoofdstuk", "bwb:Titeldeel", "bwb:Afdeling", "bwb:Paragraaf", "bwb:Divisie"]
    return PREFIXES + f"""SELECT DISTINCT ?node ?soort ?titel WHERE {{
  ?node bwb:nummer {_lit(nummer)} ; a ?t .
  FILTER(?t IN ({", ".join(typen)}))
  FILTER(STRSTARTS(STR(?node), "{NS}{_bwb(bwb_id)}:"))
  BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort)
  OPTIONAL {{ ?node bwb:titel ?titel }}
}} ORDER BY ?node LIMIT 6"""


def inhoudsopgave(bwb_id: str, vanaf: str | None = None, diepte: int = 4) -> str:
    """De structuur van een regeling (of van één structuurdeel): wat zit waarin?

    Er was geen enkele manier om een regeling te verkennen. Een jurist die een werkgebied afbakent
    begint bij "welke hoofdstukken heeft deze wet en welke artikelen zitten in hoofdstuk VI" — en de
    agent kon dat niet beantwoorden, terwijl `heeftHoofdstuk`/`heeftAfdeling`/`heeftArtikel` gewoon
    in de graaf staan. Hij moest dan full-text gaan zoeken naar iets waarvan hij de naam nog niet wist.

    Alleen containerniveaus (`STRUCTUUR`): leden en onderdelen horen bij de tekst van een bepaling,
    niet bij de kaart van de regeling. Die haal je met `get_artikel`/`get_lid`.

    **Diepte is een UNION per niveau, geen `+`-pad.** Een transitief pad geeft geen niveau terug en
    dus geen boom, alleen een platte verzameling waarin een artikel en een hoofdstuk naast elkaar
    staan. Met een tak per niveau draagt elke rij haar `?niveau` en haar `?ouder`, en is de boom te
    reconstrueren. De prijs is dat de diepte begrensd moet zijn — vandaar de cap op 4.

    `?volgtOp` komt mee omdat de documentvolgorde niet uit de IRI valt af te leiden: `ORDER BY` is
    hier lexicaal (artikel 10 vóór artikel 2) en dat is een bekende valkuil in dit project. De
    consument sorteert zelf numeriek.
    """
    d = max(1, min(int(diepte), 4))
    wortel = _inhoud_wortel(bwb_id, vanaf)
    takken = []
    for n in range(1, d + 1):
        pad = " . ".join(f"?t{i} {STRUCTUUR} ?t{i + 1}" for i in range(n))
        pad = pad.replace("?t0", "?node").replace(f"?t{n}", "?deel")
        ouder = "?node" if n == 1 else f"?t{n - 1}"
        takken.append(
            f'  {{ BIND("{n}" AS ?niveau) {pad} .\n'
            f"    FILTER(STRSTARTS(STR(?deel), \"{NS}\"))\n"
            f"    BIND(STR({ouder}) AS ?ouder) }}"
        )
    return PREFIXES + f"""SELECT ?niveau ?ouder ?deel ?soort ?nummer ?titel ?volgtOp WHERE {{
  {wortel}
{chr(10).join('  UNION ' + t.lstrip() if i else t for i, t in enumerate(takken))}
  OPTIONAL {{ ?deel bwb:nummer ?nummer }}
  OPTIONAL {{ ?deel bwb:titel ?titel }}
  OPTIONAL {{ ?deel bwb:volgtOp ?v . BIND(STR(?v) AS ?volgtOp) }}
  OPTIONAL {{ ?deel a ?t . FILTER(?t IN ({", ".join(CONCRETE_TYPES)})) BIND(STRAFTER(STR(?t), "{ONTOLOGIE}") AS ?soort) }}
}} ORDER BY ?niveau ?deel"""


#: De formule staat vooraan; de langste aanhef boven een definitie in de graaf was 113 tekens (6 nov 2026).
AANHEF_TEKENS = 200


def zoek_definitie(term: str, bwb_id: str | None = None, limit: int = 25,
                   offset: int = 0, meer: bool = False, binnen: str | None = None) -> str:
    """Waar DEFINIEERT de wet dit begrip? – via `bwb:definieertBegrip`.

    De parser haalt per lid en per onderdeel op welke begrippen daar worden gedefinieerd
    (`parser.py:_definities`), en het is bovendien een geïndexeerd FTS-veld. Geen tool bevroeg het.
    De definitie-specialist moest dus definitieartikelen raden ("staat meestal in artikel 1 of 2")
    in plaats van te vragen waar het begrip wordt gedefinieerd.

    Dit is iets anders dan `resolve_begrip`: dat gaat over de SKOS-thesaurus uit de WTI — de
    trefwoorden die de redactie aan een regeling hangt — en niet over de wettelijke definitie zelf.
    Twee vragen, twee bronnen; verwar ze niet, want alleen deze levert een citeerbare vindplaats.

    De vindplaats komt van het ONDERDEEL waar de definitie staat, niet van het definitielid: dat is
    dezelfde regel die `get_lid` volgt, en de reden is dat "onderdeel k" citeren met de jci van het
    hele lid naar de verkeerde tekst wijst.

    `?aanhef` is de tekst boven een onderdeel ("Deze wet verstaat onder:"): daar staat voor wie de definitie
    geldt, en de rij is hier compleet genoeg dat het model het lid vaak niet meer ophaalt.

    `binnen` beperkt tot de definities in één bepaling (die IRI en wat eronder hangt): de andere begrippen van
    hetzelfde definitieartikel, die een definitie zelf kan gebruiken (`sjablonen/begrip.vooraf`).
    """
    lim = max(1, min(int(limit), 100))
    scope = f'\n  FILTER(STRSTARTS(STR(?node), "{NS}{_bwb(bwb_id)}"))' if bwb_id else ""
    if binnen:
        scope += f"\n  FILTER(STR(?node) = {_lit(binnen)} || STRSTARTS(STR(?node), {_lit(binnen + ':')}))"
    return PREFIXES + f"""SELECT ?node ?begrip ?tekst ?aanhef ?jci ?bwbId ?citeertitel ?nummer ?inLabel WHERE {{
  ?node bwb:definieertBegrip ?begrip .
  FILTER(CONTAINS(LCASE(STR(?begrip)), LCASE({_lit(term)}))){scope}
  OPTIONAL {{ ?node bwb:tekst ?tekst }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{ ?node bwb:nummer ?nummer }}
  OPTIONAL {{ ?houder bwb:heeftOnderdeel+ ?node ; bwb:tekst ?houdertekst BIND(SUBSTR(STR(?houdertekst), 1, {AANHEF_TEKENS}) AS ?aanhef) }}
  OPTIONAL {{ ?in {BEVAT} ?node . OPTIONAL {{ ?in rdfs:label ?inLabel }} }}
  BIND(SUBSTR(STR(?node), {len(NS) + 1}) AS ?rest)
  BIND(IF(CONTAINS(?rest, "{SEP}"), STRBEFORE(?rest, "{SEP}"), ?rest) AS ?bwbId)
  OPTIONAL {{ ?reg a bwb:Regeling ; bwb:bwbId ?bwbId ; bwb:citeertitel ?citeertitel }}
}} ORDER BY ?node ?begrip ?inLabel {_pagina(lim, offset, meer)}"""


def grondslagen(bwb_id: str, aanduiding: str | None = None, limit: int = 50, offset: int = 0,
                meer: bool = False) -> str:
    """Waar berust dit op, en wat berust hierop? – de WTI-delegatierelaties.

    `heeftGrondslag`, `grondslagVoor`, `bevoegdheidVoor` en `inFamilie` lagen ongebruikt in de
    graaf. Dat is niet zomaar metadata: `grondslagVoor` en `bevoegdheidVoor` hangen aan een
    **tekstdeel**, en de vraag die ze beantwoorden – "welke regeling berust op dit artikel" – is
    exact de vraag achter de JAS-klasse *Delegatiebevoegdheid*. Het platform kon hem niet stellen.

    Zonder `aanduiding` gaat het over de regeling (waarop berust zij, en wie berust op haar); mét
    een aanduiding over die ene bepaling. De richting staat in `?relatie`, want beide kanten zijn
    even relevant en ze in twee tools splitsen zou betekenen dat het model de goede moet raden.
    """
    if not aanduiding:
        return _grondslagen_regeling(bwb_id, limit, offset, meer)
    node = node_patroon(bwb_id, aanduiding)
    return PREFIXES + f"""SELECT ?relatie ?doel ?citeertitel ?label WHERE {{
  {node}
  {{ BIND("berust-op" AS ?relatie) ?node bwb:heeftGrondslag ?doel . }}
  UNION {{ BIND("grondslag-voor" AS ?relatie) ?node bwb:grondslagVoor ?doel . }}
  UNION {{ BIND("bevoegdheid-voor" AS ?relatie) ?node bwb:bevoegdheidVoor ?doel . }}
  UNION {{ BIND("in-familie" AS ?relatie) ?node bwb:inFamilie ?doel . }}
  UNION {{ BIND("berust-op-mij" AS ?relatie) ?doel bwb:heeftGrondslag ?node . }}
  FILTER(STRSTARTS(STR(?doel), "{NS}"))
  OPTIONAL {{ ?doel bwb:citeertitel ?citeertitel }}
  OPTIONAL {{ ?doel rdfs:label ?label }}
}} ORDER BY ?relatie ?citeertitel ?doel ?label {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


#: De relaties die aan een tekstdeel hangen: welke regeling berust op dít artikel.
_PER_TEKSTDEEL = '(bwb:grondslagVoor "grondslag-voor") (bwb:bevoegdheidVoor "bevoegdheid-voor")'


def _grondslagen_regeling(bwb_id: str, limit: int, offset: int, meer: bool) -> str:
    """De delegatierelaties van een regeling als geheel, in één keer.

    `grondslagVoor` en `bevoegdheidVoor` hangen aan de artikelen, niet aan de regeling. Wie naar de regeling vroeg, kreeg
    ze dus niet en moest ze artikel voor artikel ophalen: bij "welke regelingen berusten op de Invorderingswet 1990, en
    op welke artikelen?" negen aanroepen naast elkaar en daarna eigen SPARQL (meting ADR-016 ronde 3, B02). Nu draagt
    een regeling die op deze berust haar artikelen in `?vanuit` (de labels) en `?vanuitIri`.

    Alleen regelingen die zelf in de graaf staan worden een rij: aan de artikelen van de Invorderingswet 1990 hangen
    ook ruim honderd regelingen waarvan de graaf alleen het BWB-id kent. Die telt een losse subquery, die als kolom
    `?buitenGraaf` op elke rij staat (zo blijft het één query en telt de paginering gewoon rijen); per artikel zijn ze
    op te vragen. De regeling staat letterlijk in de query, niet in een BIND: een deelpatroon in een UNION rekent de
    graaf los uit (zie `geldigheid`)."""
    reg = regeling_iri(bwb_id)
    vanuit = f"""?deel ?p ?doel . FILTER(STRSTARTS(STR(?deel), "{reg}{SEP}"))
      OPTIONAL {{ ?deel rdfs:label ?deelLabel }}"""
    return PREFIXES + f"""SELECT ?relatie ?doel (SAMPLE(?ct) AS ?citeertitel) (SAMPLE(?lb) AS ?label)
       (GROUP_CONCAT(DISTINCT STR(?deelLabel); separator=" | ") AS ?vanuit)
       (GROUP_CONCAT(DISTINCT STR(?deel); separator=" | ") AS ?vanuitIri) (SAMPLE(?nBuiten) AS ?buitenGraaf) WHERE {{
  {{ SELECT (COUNT(DISTINCT ?stub) AS ?nBuiten) WHERE {{
      VALUES ?q {{ bwb:grondslagVoor bwb:bevoegdheidVoor }}
      ?tekstdeel ?q ?stub . FILTER(STRSTARTS(STR(?tekstdeel), "{reg}{SEP}"))
      FILTER(STRSTARTS(STR(?stub), "{NS}"))
      FILTER NOT EXISTS {{ ?stub bwb:citeertitel ?stubtitel }} }} }}
  {{ BIND("berust-op" AS ?relatie) <{reg}> bwb:heeftGrondslag ?doel . }}
  UNION {{ BIND("grondslag-voor" AS ?relatie) <{reg}> bwb:grondslagVoor ?doel . }}
  UNION {{ BIND("bevoegdheid-voor" AS ?relatie) <{reg}> bwb:bevoegdheidVoor ?doel . }}
  UNION {{ BIND("in-familie" AS ?relatie) <{reg}> bwb:inFamilie ?doel . }}
  UNION {{ BIND("berust-op-mij" AS ?relatie) ?doel bwb:heeftGrondslag <{reg}> .
    OPTIONAL {{ VALUES (?p ?soort) {{ {_PER_TEKSTDEEL} }}
      {vanuit} }} }}
  UNION {{ VALUES (?p ?relatie) {{ {_PER_TEKSTDEEL} }}
      {vanuit}
      ?doel bwb:citeertitel ?inGraaf .
      FILTER NOT EXISTS {{ ?doel bwb:heeftGrondslag <{reg}> }} }}
  FILTER(STRSTARTS(STR(?doel), "{NS}"))
  OPTIONAL {{ ?doel bwb:citeertitel ?ct }}
  OPTIONAL {{ ?doel rdfs:label ?lb }}
}} GROUP BY ?relatie ?doel
ORDER BY ?relatie ?citeertitel ?doel {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def geldigheid(bwb_id: str, aanduiding: str | None = None, lid: str | None = None, limit: int = 50,
               offset: int = 0, meer: bool = False) -> str:
    """Welke TOESTAND lees ik, en wanneer kreeg deze tekst zijn huidige inhoud?

    Per tekstdeel staan `inwerking`, `terugwerkendTot`, `wijzigingsbronnen`, `bron`, `effect` en
    `status` in de graaf; per regeling `geldigVanaf`/`geldigTot` en `toestandUrl`. Alleen die
    laatste twee waren zichtbaar. Voor een platform waarvan brongetrouwheid het uitgangspunt is, is
    "welke toestand annoteer ik" geen randinformatie: een annotatie zonder toestand is niet
    reproduceerbaar, en terugwerkende kracht verandert wat er op een peildatum gold.

    De regelinggegevens komen altijd mee, ook als je naar één bepaling vraagt: een inwerkingsdatum
    zonder het geldigheidsvenster van de toestand waarin hij staat is geen antwoord.

    Uit de brondata van het artikel (bij een lid: het artikel erboven) komen het Kamerdossier van de
    wet die de tekst zijn huidige inhoud gaf (`dossiersBepaling`, meerwaardig en dus samengevoegd: anders
    vermenigvuldigen de rijen zich), de Stb van het inwerkingtredingsbesluit en de redactionele
    opmerking (vaak: waar het overgangsrecht staat). Met dat dossier vindt de Kamerstukken-connector de
    toelichting bij déze bepaling; `?dossier` blijft het dossier van de oorspronkelijke regeling.
    """
    node = node_patroon(bwb_id, aanduiding, lid) if aanduiding else f'BIND(<{regeling_iri(bwb_id)}> AS ?node)'
    reg = regeling_iri(bwb_id)
    # De drager is de bepaling zelf, of bij een lid of onderdeel de bepaling erboven: de voorouder langs
    # heeftLid/heeftOnderdeel die zelf geen lid of onderdeel is. Alles over de drager staat in dezelfde OPTIONAL, en de
    # dossiers worden op het buitenste niveau samengevoegd.
    #
    # Eerst stond hier `BIND(COALESCE(?artikel, ?node) AS ?drager)` met een subquery die de dossiers per drager
    # samenvoegde. Die subquery sloot in de graaf niet aan op de bepaling: voor artikel 28 van de Invorderingswet 1990
    # kwamen er 974 rijen terug in plaats van één, elk met de dossiers van een ándere bepaling (meting ADR-016 ronde 3,
    # B01 en K17: pagina na pagina, en daarna eigen SPARQL). Een nepgraaf ziet dat niet; `eval/retrieval_smoke.py`
    # toetst het nu tegen de echte graaf (`max_rijen`).
    vast = ("?bepalingInwerking ?terugwerkendTot ?bron ?effect ?status ?wijzigingsbron ?inwerkingtredingsbron ?opmerking "
            "?geldigVanaf ?geldigTot ?toestandUrl ?ondertekeningsdatum ?uitgiftedatum ?dossier")
    return PREFIXES + f"""SELECT ?bepalingInwerking ?terugwerkendTot ?bron ?effect ?status ?wijzigingsbron
       (GROUP_CONCAT(DISTINCT ?ds; separator=" | ") AS ?dossiersBepaling) ?inwerkingtredingsbron ?opmerking
       ?geldigVanaf ?geldigTot ?toestandUrl ?ondertekeningsdatum ?uitgiftedatum ?dossier WHERE {{
  {node}
  OPTIONAL {{
    ?drager (bwb:heeftLid|bwb:heeftOnderdeel)* ?node .
    FILTER NOT EXISTS {{ ?boven (bwb:heeftLid|bwb:heeftOnderdeel) ?drager }}
    FILTER(STRSTARTS(STR(?drager), "{NS}"))
    OPTIONAL {{ ?drager bwb:dossier ?ds }}
    OPTIONAL {{ ?drager bwb:inwerkingtredingsbron ?inwerkingtredingsbron }}
    OPTIONAL {{ ?drager bwb:opmerking ?opmerking }}
  }}
  OPTIONAL {{ ?node bwb:inwerking ?bepalingInwerking }}
  OPTIONAL {{ ?node bwb:terugwerkendTot ?terugwerkendTot }}
  OPTIONAL {{ ?node bwb:bron ?bron }}
  OPTIONAL {{ ?node bwb:effect ?effect }}
  OPTIONAL {{ ?node bwb:status ?status }}
  OPTIONAL {{ ?node bwb:wijzigingsbronnen ?wijzigingsbron }}
  OPTIONAL {{ <{reg}> bwb:geldigVanaf ?geldigVanaf }}
  OPTIONAL {{ <{reg}> bwb:geldigTot ?geldigTot }}
  OPTIONAL {{ <{reg}> bwb:toestandUrl ?toestandUrl }}
  OPTIONAL {{ <{reg}> bwb:ondertekeningsdatum ?ondertekeningsdatum }}
  OPTIONAL {{ <{reg}> bwb:uitgiftedatum ?uitgiftedatum }}
  OPTIONAL {{ <{reg}> bwb:dossier ?dossier }}
}} GROUP BY {vast}
ORDER BY ?wijzigingsbron ?bron ?effect ?status ?bepalingInwerking ?terugwerkendTot {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def bijlagen(bwb_id: str, sleutel: str | None = None, limit: int = 50, offset: int = 0,
             meer: bool = False) -> str:
    """De bijlagen van een regeling, of de inhoud van één bijlage.

    `Bijlage` zit in de FTS-index en `heeftBijlage` in de ontologie, maar geen tool haalde ze op:
    een zoekactie kon dus in een bijlage landen waarna de tekst onbereikbaar was. Een bijlage is
    bovendien citeerbaar (eigen jci) en kan eigen artikelen en onderdelen dragen — met tarieven en
    tabellen die inhoudelijk meetellen.

    **De sleutel is een nummer óf een stuk van het label**, want niet elke bijlage heeft een nummer.
    Live gemeten: de Awb heeft er drie mét nummer (1, 2, 3), de Uitvoeringsregeling
    Invorderingswet één **zonder** — "Bijlage – behorend bij artikel 1cb". Sleutelen op alleen
    `bwb:nummer` maakt die bijlage onbereikbaar: hij staat in de lijst en is niet te openen.
    """
    if sleutel is None:
        return PREFIXES + f"""SELECT ?bijlage ?nummer ?titel ?label ?jci WHERE {{
  <{regeling_iri(bwb_id)}> bwb:heeftBijlage ?bijlage .
  FILTER(STRSTARTS(STR(?bijlage), "{NS}"))
  OPTIONAL {{ ?bijlage bwb:nummer ?nummer }}
  OPTIONAL {{ ?bijlage bwb:titel ?titel }}
  OPTIONAL {{ ?bijlage rdfs:label ?label }}
  OPTIONAL {{ ?bijlage bwb:jci ?jci }}
}} ORDER BY ?bijlage ?nummer ?titel ?label ?jci {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""
    lit = _lit(str(sleutel).strip())
    scope = f"{NS}{_bwb(bwb_id)}"
    return PREFIXES + f"""SELECT ?nummer ?titel ?label ?tekst ?jci ?deel ?deelnummer ?deeltekst WHERE {{
  {{ SELECT DISTINCT ?node WHERE {{
      <{regeling_iri(bwb_id)}> bwb:heeftBijlage ?node .
      OPTIONAL {{ ?node bwb:nummer ?n }}
      OPTIONAL {{ ?node rdfs:label ?l }}
      OPTIONAL {{ ?node bwb:titel ?t }}
      FILTER(?n = {lit}
             || CONTAINS(LCASE(STR(COALESCE(?l, ""))), LCASE({lit}))
             || CONTAINS(LCASE(STR(COALESCE(?t, ""))), LCASE({lit})))
    }} LIMIT 1 }}
  OPTIONAL {{ ?node bwb:nummer ?nummer }}
  OPTIONAL {{ ?node bwb:titel ?titel }}
  OPTIONAL {{ ?node rdfs:label ?label }}
  OPTIONAL {{ ?node bwb:tekst ?tekst }}
  OPTIONAL {{ ?node bwb:jci ?jci }}
  OPTIONAL {{
    ?node (bwb:heeftHoofdstuk|bwb:heeftArtikel|bwb:heeftLid|bwb:heeftOnderdeel|bwb:heeftDivisie)+ ?deel .
    FILTER(STRSTARTS(STR(?deel), "{scope}"))
    OPTIONAL {{ ?deel bwb:nummer ?deelnummer }}
    OPTIONAL {{ ?deel bwb:tekst ?deeltekst }}
  }}
}} ORDER BY ?deel ?deelnummer ?deeltekst {_pagina(max(1, min(int(limit), 200)), offset, meer)}"""


def ontologie() -> str:
    """De T-Box: welke klassen en predicaten bestaan er, en wat betekenen ze?

    De ontologie staat als named graph ín de kennisgraaf, met `rdfs:label` en `rdfs:comment` per
    klasse en per property — precies de landkaart die `raw_sparql` nodig heeft. Zonder deze query
    moest het model predicaatnamen raden, en een geraden predicaat matcht niets zónder foutmelding.
    Dat is dezelfde stille onvolledigheid als de `bwb:bevat`-bug, alleen dan door het model
    veroorzaakt in plaats van door ons.

    `?soort` scheidt klassen van object- en dataproperties, zodat het model weet of een term aan de
    positie van een type of van een predicaat hoort.
    """
    return PREFIXES + f"""PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?soort ?term ?label ?comment WHERE {{
  {{ ?t a owl:Class . BIND("klasse" AS ?soort) }}
  UNION {{ ?t a owl:ObjectProperty . BIND("relatie" AS ?soort) }}
  UNION {{ ?t a owl:DatatypeProperty . BIND("eigenschap" AS ?soort) }}
  FILTER(STRSTARTS(STR(?t), "{ONTOLOGIE}"))
  BIND(CONCAT("bwb:", STRAFTER(STR(?t), "{ONTOLOGIE}")) AS ?term)
  OPTIONAL {{ ?t rdfs:label ?label }}
  OPTIONAL {{ ?t rdfs:comment ?comment }}
}} ORDER BY ?soort ?term"""
