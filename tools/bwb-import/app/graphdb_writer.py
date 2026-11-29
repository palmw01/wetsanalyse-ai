"""Wegschrijven van het BWB-model naar GraphDB (RDF/SPARQL).

Consumeert de :class:`~app.collect.Batch` en vertaalt die naar triples volgens
het custom vocabulaire (:mod:`app.rdf_vocab`). Elke wet
komt in een eigen named graph; bij (her)import wordt die graaf integraal
vervangen (RDF4J Graph Store ``PUT``) → idempotent.

Cross-referenties (``verwijstNaar``) wijzen naar de ref_key-afgeleide doel-IRI.
Die doel-IRI hoeft nog niet te bestaan: RDF is open-world, dus de node krijgt
vanzelf inhoud zodra de doelwet later wordt geïmporteerd.
"""

from __future__ import annotations

import hashlib
import json
import logging

import requests
from bronmodel.bwb.models import ImportSummary, VerwijzingSoort, Wet
from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace, URIRef

from app import tooi
from app.collect import (
    Batch,
    collect,
    koppel_deelverwijzingen,
    koppel_structuurverwijzingen,
)
from app.collect import (
    bepalingsindex as bepalingsindex_van,
)
from app.collect import (
    structuurindex as structuurindex_van,
)
from app.dekking import Stand
from app.ontology import build_ontology
from app.rdf_vocab import Vocab
from app.wti_parser import WtiInfo

logger = logging.getLogger(__name__)

DCTERMS = Namespace("http://purl.org/dc/terms/")
SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")

_STRUCTUUR = {"Hoofdstuk", "Titeldeel", "Afdeling", "Paragraaf"}

# bwb:soort (letterlijke bronwaarde, incl. casing) -> subklasse van bwb:Regeling.
# Onbekende soorten krijgen alleen het generieke type bwb:Regeling.
_SOORT_KLASSE = {
    "wet": "Wet",
    "AMvB": "AMvB",
    "KB": "KoninklijkBesluit",
    "ministeriele-regeling": "MinisterieleRegeling",
    "beleidsregel": "Beleidsregel",
    "circulaire": "Circulaire",
}


def _rdfs_label(entiteit: str, props: dict) -> str:
    """Leesbaar label per node (voor GraphDB's Visual Graph en de 3D-viewer)."""
    nummer = props.get("nummer")
    if entiteit == "Regeling":
        return (
            props.get("citeertitel") or props.get("opschrift") or props.get("bwb_id") or "Regeling"
        )
    if entiteit in _STRUCTUUR:
        basis = props.get("label") or entiteit
        if nummer:
            basis = f"{basis} {nummer}"
        titel = props.get("titel")
        return f"{basis} – {titel}" if titel else basis
    if entiteit == "Artikel":
        return props.get("label") or (f"Artikel {nummer}" if nummer else "Artikel")
    if entiteit == "Divisie":
        return (
            props.get("titel")
            or props.get("label")
            or (f"Divisie {nummer}" if nummer else "Divisie")
        )
    if entiteit == "Bijlage":
        basis = props.get("label") or (f"Bijlage {nummer}" if nummer else "Bijlage")
        titel = props.get("titel")
        return f"{basis} – {titel}" if titel else basis
    if entiteit == "Illustratie":
        return props.get("naam") or props.get("alt") or "Illustratie"
    if entiteit == "Ondertekenaar":
        return (
            props.get("naam") or props.get("achternaam") or props.get("functie") or "Ondertekenaar"
        )
    if entiteit == "Lid":
        return f"Lid {nummer}" if nummer else "Lid"
    if entiteit == "Onderdeel":
        return f"Onderdeel {nummer}" if nummer else props.get("label") or "Onderdeel"
    return props.get("label") or props.get("titel") or entiteit


def _doel_label(row: dict) -> str | None:
    """Leesbaar fallback-label voor een (nog) niet-geïmporteerd verwijsdoel."""
    soort, bwb, nummer = row.get("doel_soort"), row.get("to_bwb"), row.get("to_nummer")
    if not bwb:
        return None
    if soort in ("artikel", "lid", "onderdeel") and nummer:
        return f"art. {nummer} ({bwb})"
    if soort == "wet":
        return bwb
    if nummer:
        return f"{soort} {nummer} ({bwb})"
    return None


#: Hoeveel tekens van een foutmelding van GraphDB in de log komen.
_MAX_MELDING = 500

# Naam van de Lucene-FTS-connector (GraphDB Connectors).
_FTS_CONNECTOR_NAAM = "bwb_tekst"
_LUC = "http://www.ontotext.com/connectors/lucene#"  # NOSONAR: namespace-id, geen verbinding
_LUC_INST = "http://www.ontotext.com/connectors/lucene/instance#"  # NOSONAR: namespace-id, geen verbinding

# Entiteiten en tekstprops die full-text doorzoekbaar moeten zijn.
_FTS_TYPES = (
    "Regeling",
    "Hoofdstuk",
    "Titeldeel",
    "Afdeling",
    "Paragraaf",
    "Artikel",
    "Lid",
    "Onderdeel",
    "Divisie",
    "Bijlage",
)
_FTS_VELDEN = (
    "tekst",
    "titel",
    "citeertitel",
    "opschrift",
    "aanhef",
    "considerans",
    "voetnoot",
    "definieertBegrip",
)


def _fts_connector_config(vocab: Vocab) -> dict:
    """createConnector-JSON voor de Lucene-index over de BWB-tekstvelden."""
    ns = str(vocab.ns)
    velden = [
        {"fieldName": naam, "propertyChain": [f"{ns}{naam}"], "analyzed": True}
        for naam in _FTS_VELDEN
    ]
    velden.append({"fieldName": "label", "propertyChain": [str(RDFS.label)], "analyzed": True})
    return {
        "types": [f"{ns}{t}" for t in _FTS_TYPES],
        "fields": velden,
        # Zowel @nl-getagde als ongetagde literals indexeren.
        "languages": ["nl", ""],
        "analyzer": "org.apache.lucene.analysis.nl.DutchAnalyzer",
    }


# Naam van de native GraphDB text-similarity-index (voor graph-qa's `semantic_search`).
# Moet gelijk zijn aan SIMILARITY_INDEX in deploy/azure/main.bicep.
_SIMILARITY_NAAM = "bwb_similarity"

# De standaard-searchQuery van de similarity-plugin; alleen de indexnaam is variabel. Geen f-string:
# de query staat vol accolades die dan allemaal verdubbeld zouden moeten worden.
_SIMILARITY_SEARCH_QUERY = """\
PREFIX :<http://www.ontotext.com/graphdb/similarity/>
PREFIX inst:<http://www.ontotext.com/graphdb/similarity/instance/>
SELECT ?documentID ?score {
    ?search a inst:__INDEX__ ;
        :searchTerm ?searchTerm ;
        :documentResult ?result .
    ?result :value ?documentID ;
        :score ?score .
}""".replace("__INDEX__", _SIMILARITY_NAAM)


def _similarity_index_config(vocab: Vocab) -> dict:
    """REST-body voor de text-similarity-index over de BWB-tekstliterals.

    Eén-op-één de config die in juli 2026 handmatig is aangemaakt en live geverifieerd; zie
    `tools/graph-qa/docs/embeddings-runbook.md` (*Route A – uitgevoerd*). Let op `-dimension`:
    SemanticVectors kent geen `-vectorsize`.

    De STRSTARTS-filter houdt het bij onze eigen IRI-ruimte, zodat `sameAs` geen dubbels
    binnenhaalt.
    """
    return {
        "name": _SIMILARITY_NAAM,
        "type": "text",
        "infer": True,
        "sameAs": True,
        "analyzerClass": "org.apache.lucene.analysis.nl.DutchAnalyzer",
        "options": "-trainingcycles 5 -dimension 200",
        "selectQuery": (
            "SELECT ?documentID ?documentText {\n"
            f"    ?documentID <{vocab.ns}tekst> ?documentText .\n"
            f'    FILTER(STRSTARTS(STR(?documentID), "{vocab.base}"))\n'
            "}"
        ),
        "searchQuery": _SIMILARITY_SEARCH_QUERY,
        "stopList": "",
    }


def _config_omvat(gewenst, bestaand) -> bool:
    """Is de gewenste config (recursief) vervat in de bestaande?

    GraphDB's ``listConnectors`` geeft de config terug aangevuld met defaults
    (per veld o.a. ``indexed``/``multivalued``); die extra sleutels mogen geen
    herindexering triggeren.
    """
    if isinstance(gewenst, dict):
        return isinstance(bestaand, dict) and all(
            _config_omvat(waarde, bestaand.get(sleutel)) for sleutel, waarde in gewenst.items()
        )
    if isinstance(gewenst, list):
        return (
            isinstance(bestaand, list)
            and len(gewenst) == len(bestaand)
            and all(_config_omvat(a, b) for a, b in zip(gewenst, bestaand, strict=True))
        )
    return gewenst == bestaand


# Minimale repository-config (RDF4J/GraphDB SAIL) voor auto-aanmaak.
_REPO_CONFIG_TTL = """\
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#>.
@prefix rep: <http://www.openrdf.org/config/repository#>.
@prefix sr: <http://www.openrdf.org/config/repository/sail#>.
@prefix sail: <http://www.openrdf.org/config/sail#>.
@prefix graphdb: <http://www.ontotext.com/config/graphdb#>.

[] a rep:Repository ;
    rep:repositoryID "{repo}" ;
    rdfs:label "{repo}" ;
    rep:repositoryImpl [
        rep:repositoryType "graphdb:SailRepository" ;
        sr:sailImpl [
            sail:sailType "graphdb:Sail" ;
            graphdb:ruleset "rdfsplus-optimized" ;
            graphdb:base-URL "http://example.org/{repo}#" ;
            graphdb:repository-type "file-repository" ;
            graphdb:storage-folder "storage" ;
            graphdb:enable-context-index "true" ;
            graphdb:enablePredicateList "true" ;
            graphdb:enable-literal-index "true" ;
        ]
    ].
"""


def inhoud_hash(graph: Graph) -> str:
    """sha256 over de gesorteerde N-Triples: dezelfde inhoud geeft dezelfde hash, ongeacht de volgorde."""
    return hashlib.sha256("\n".join(sorted(graph.serialize(format="nt").splitlines())).encode("utf-8")).hexdigest()


class GraphDbWriter:
    """Schrijft een :class:`~bronmodel.bwb.models.Wet` als RDF naar een GraphDB-repository."""

    def __init__(
        self,
        *,
        url: str,
        repository: str,
        vocab: Vocab,
        user: str | None = None,
        password: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 60.0,
        tekstuele_refs: bool = True,
    ) -> None:
        self._url = url.rstrip("/")
        self._repo = repository
        self._vocab = vocab
        self._auth = (user, password) if user else None
        self._http = session or requests.Session()
        self._timeout = timeout
        self._tekstuele_refs = tekstuele_refs

    # ------------------------------------------------------------------ endpoints
    @property
    def _statements(self) -> str:
        return f"{self._url}/repositories/{self._repo}/statements"

    @property
    def _graph_store(self) -> str:
        return f"{self._url}/repositories/{self._repo}/rdf-graphs/service"

    # ------------------------------------------------------------- repo waarborgen
    def ensure_constraints(self) -> None:
        """Zorg dat de repository bestaat (maak 'm anders aan). RDF heeft geen
        constraints/indexen nodig; de naam sluit aan op de importpijplijn."""
        resp = self._http.get(
            f"{self._url}/rest/repositories", auth=self._auth, timeout=self._timeout
        )
        resp.raise_for_status()
        bestaand = {r.get("id") for r in resp.json()}
        if self._repo in bestaand:
            logger.info("GraphDB-repository %s bestaat al", self._repo)
            return
        config = _REPO_CONFIG_TTL.format(repo=self._repo)
        create = self._http.post(
            f"{self._url}/rest/repositories",
            files={"config": (f"{self._repo}.ttl", config, "text/turtle")},
            auth=self._auth,
            timeout=self._timeout,
        )
        create.raise_for_status()
        logger.info("GraphDB-repository %s aangemaakt", self._repo)

    # ------------------------------------------------------------------ schrijven
    def build_graph(
        self,
        wet: Wet,
        wti: WtiInfo | None = None,
        *,
        verzameld: tuple[Batch, ImportSummary] | None = None,
        structuurindex: dict[str, str] | None = None,
        bepalingsindex: set[str] | None = None,
    ) -> tuple[Graph, ImportSummary]:
        """Bouw de RDF-graaf voor één wet uit de gedeelde ``Batch`` (geen HTTP).

        `verzameld` laat de aanroeper een al verzamelde batch meegeven. Dat is wat de batch-import
        doet: die verzamelt éérst alle wetten, bouwt daaruit de `structuurindex` en schrijft pas
        daarna — zodat een verwijzing naar een structuurdeel van een ándere wet in dezelfde run
        alsnog op de juiste node uitkomt. Zonder die volgorde is dat onmogelijk, want tijdens de
        import van de citerende wet is de doelwet nog niet gezien.

        Zonder `verzameld` verzamelt hij zelf (één wet, losse aanroep). `bepalingsindex` doet
        hetzelfde voor leden en onderdelen: zie `koppel_deelverwijzingen`.
        """
        batch, summary = verzameld if verzameld is not None else collect(
            wet, tekstuele_refs=self._tekstuele_refs
        )
        koppel_structuurverwijzingen(batch, structuurindex or structuurindex_van([batch]))
        koppel_deelverwijzingen(
            batch, bepalingsindex if bepalingsindex is not None else bepalingsindex_van([batch])
        )
        v = self._vocab
        g = Graph()
        g.bind("bwb", v.ns)
        g.bind("dcterms", DCTERMS)
        g.bind("skos", SKOS)

        iri_by_id, label_iri = self._schrijf_nodes(g, wet, batch)

        # Toestand-identiteit (versie) op wetten.overheid.nl: ander FRBR-niveau
        # dan de wet zelf, dus een eigen property i.p.v. owl:sameAs.
        if wet.vast_deel_url:
            g.add((v.wet(wet.bwb_id), v.ns.toestandUrl, URIRef(wet.vast_deel_url)))

        # WTI-verrijking (citeertitels, thesaurustermen, grondslagen) – in
        # dezelfde named graph, dus atomair mee-vervangen bij re-import.
        if wti is not None:
            self._wti_verrijking(g, v.wet(wet.bwb_id), wti)
            self._wti_element_relaties(g, label_iri, wti)

        self._schrijf_relaties(g, batch, iri_by_id, summary)
        self._schrijf_verwijzingen(g, batch, set(iri_by_id.values()), summary)

        # Een vingerafdruk van wat er in deze graph staat. De api cachet de bronboom erop: een herimport met een
        # andere parser verandert de tekst zonder nieuwe toestand, en dan moet de cache dat zien (F4).
        g.add((v.wet(wet.bwb_id), v.ns.inhoudHash, Literal(inhoud_hash(g))))
        return g, summary

    def _node_iri(self, wet: Wet, entiteit: str, row: dict, bezet: dict[URIRef, str]) -> URIRef:
        """De IRI van één node, met de twee weigeringen die een onleesbare bronboom voorkomen."""
        v = self._vocab
        ref_key = row.get("ref_key")
        # Een wet-overstijgende entiteit (ondertekenaar/organisatie/…)
        # krijgt een deterministische slug-IRI zodat dezelfde entiteit over
        # wetten heen samenvalt; anders de ref_key-IRI (JuriConnect-
        # adresseerbaar) of een wet-lokale by_id-IRI.
        if row.get("iri_soort"):
            iri = v.entiteit(row["iri_soort"], row["iri_sleutel"])
        elif ref_key:
            iri = v.by_ref_key(ref_key)
        else:
            iri = v.by_id(wet.bwb_id, row["id"])
        if iri == v.wet(wet.bwb_id) and entiteit != "Regeling":
            # Een deel op de regeling-IRI maakt de bronboom van de hele regeling
            # onleesbaar (bronmodel: "Dubbelzinnige bronnode"). Liever geen import.
            raise ValueError(
                f"{entiteit} {row['id']} krijgt de IRI van de regeling zelf ({iri})"
            )
        # Twee verschillende bepalingen op één IRI vloeien stil samen tot één node met de
        # tekst van allebei (bijlage-artikelen die `artikel:1` deelden).
        if ref_key and bezet.setdefault(iri, row["id"]) != row["id"]:
            raise ValueError(f"{row['id']} en {bezet[iri]} krijgen dezelfde IRI ({iri})")
        return iri

    def _schrijf_node(self, g: Graph, wet: Wet, entiteit: str, row: dict, iri: URIRef) -> None:
        """De typen, de identiteiten op wetten.overheid.nl, het label en de literals van één node."""
        v = self._vocab
        ref_key = row.get("ref_key")
        g.add((iri, RDF.type, v.klasse(entiteit)))
        # Documenttype als subklasse van bwb:Regeling; expliciet
        # geassert (naast de inferentie) zodat exports zonder
        # inferentie het type zien.
        if entiteit == "Regeling":
            subklasse = _SOORT_KLASSE.get(row.get("soort") or "")
            if subklasse:
                g.add((iri, RDF.type, v.klasse(subklasse)))
        if ref_key:
            g.add((iri, RDF.type, v.klasse("Citeerbaar")))
            # Canonieke identiteit op wetten.overheid.nl (jci-resolver).
            canoniek = v.canonieke_url(ref_key)
            if canoniek is not None:
                g.add((iri, OWL.sameAs, canoniek))
            # Vindplaats – ook waar er géén jci is. Op élke citeerbare node, ook die mét
            # jci: zou hij alleen bij de jci-lozen staan, dan wordt zijn aanwezigheid zelf
            # een signaal ("deze heeft geen jci") waarop consumenten gaan redeneren.
            bron = v.bron_url(ref_key, wet.geldig_vanaf)
            if bron is not None:
                g.add((iri, v.ns.bronUrl, bron))
        g.add((iri, RDFS.label, Literal(_rdfs_label(entiteit, row), lang="nl")))
        for key, value in row.items():
            if v.skip_prop(key) or value is None:
                continue
            pred = v.predicaat_prop(key)
            waarden = value if isinstance(value, list) else [value]
            for item in waarden:
                if item is None or item == "":
                    continue
                g.add((iri, pred, v.literal(key, item)))

    def _schrijf_nodes(
        self, g: Graph, wet: Wet, batch: Batch
    ) -> tuple[dict[str, URIRef], dict[str, URIRef]]:
        """Nodes -> klassen + literals; geeft id -> IRI (voor de relaties) en label-id -> IRI terug.

        Een node mét ref_key is JuriConnect-adresseerbaar: IRI uit de ref_key (= verwijs-doel-IRI,
        open-world) + het Citeerbaar-type. Het label-id koppelt de WTI-regelingelementen aan hun node.
        """
        iri_by_id: dict[str, URIRef] = {}
        bezet: dict[URIRef, str] = {}
        label_iri: dict[str, URIRef] = {}
        for entiteit, rows in batch.nodes.items():
            for row in rows:
                iri = self._node_iri(wet, entiteit, row, bezet)
                iri_by_id[row["id"]] = iri
                if row.get("label_id"):
                    label_iri[row["label_id"]] = iri
                self._schrijf_node(g, wet, entiteit, row, iri)
        return iri_by_id, label_iri

    def _schrijf_relaties(
        self, g: Graph, batch: Batch, iri_by_id: dict[str, URIRef], summary: ImportSummary
    ) -> None:
        """Structuur- en volgrelaties."""
        v = self._vocab
        for (_src, rel_type, _dst), rows in batch.rels.items():
            pred = v.predicaat_rel(rel_type)
            for row in rows:
                a, b = iri_by_id.get(row["from"]), iri_by_id.get(row["to"])
                if a is None or b is None:
                    continue
                g.add((a, pred, b))
            summary.relaties += len(rows)

    def _schrijf_verwijzingen(
        self, g: Graph, batch: Batch, node_iris: set[URIRef], summary: ImportSummary
    ) -> None:
        """Verwijzingen: directe edge + tussenresource met doel-metadata."""
        v = self._vocab
        for row in batch.verwijzingen:
            bron = v.by_ref_key(row["from"])
            doel = v.by_ref_key(row["to"])
            # Een tekstuele treffer (betrouwbaarheid "laag") naar de eigen regeling is alleen een verwijzing als het
            # artikel er ook is. Die regeling is hier volledig bekend, dus een doel dat niet bestaat is een
            # misdetectie: "artikel 3, onder 10, van Verordening (EU) nr. 910/2014" in de Awb, "artikel 1.3, onderdeel
            # ee, van de Kaderregeling" in de Wva. Zo'n edge wijst naar een knoop zonder inhoud en suggereert een
            # samenhang die er niet is (graafcontrole acceptatie 29 nov 2026: 9 van de 347 tekstuele verwijzingen).
            if (row["soort"] == VerwijzingSoort.TEKSTUEEL.value and doel not in node_iris
                    and row.get("to_bwb") == row["from"].partition("#")[0]):
                continue
            # Extern doel (andere, nog niet geïmporteerde wet): geef het een leesbaar
            # label zodat het in de viewers niet als kaal nummer/IRI verschijnt.
            #
            # NIET op rdfs:label, en dat is een geleerde les. De guard hieronder houdt alleen
            # binnen DEZE import stand: elke wet staat in een eigen named graph, dus schrijft de
            # import van de Leidraad een fallback-label op `…IW:artikel:36` — een node die in de
            # graaf van de Invorderingswet zijn échte label al draagt. In de union staan er dan
            # twee ("Artikel 36" én "art. 36 (BWBR0004770)"), en elke query die een label ophaalt
            # verdubbelt daarmee haar rijen.
            #
            # Een eigen predicaat kan niet botsen. Lees het aan de queryzijde als
            # COALESCE(rdfs:label, bwb:doelLabel): een geïmporteerde node houdt zijn echte naam,
            # een stub blijft leesbaar.
            label = _doel_label(row) if doel not in node_iris else None
            if label:
                g.add((doel, v.ns.doelLabel, Literal(label, lang="nl")))
            g.add((bron, v.ns.verwijstNaar, doel))
            vw = v.verwijzing(bron, doel, row["soort"])
            g.add((bron, v.ns.heeftVerwijzing, vw))
            g.add((vw, RDF.type, v.klasse("Verwijzing")))
            g.add((vw, v.ns.naar, doel))
            g.add((vw, v.ns.soort, Literal(row["soort"])))
            for key, prop in (
                ("doc", v.ns.doc),
                ("doel_lid", v.ns.doelLid),
                ("doel_soort", v.ns.doelSoort),
                ("doel_pad", v.ns.doelPad),
                ("verwijzing_id", v.ns.verwijzingId),
                ("betrouwbaarheid", v.ns.betrouwbaarheid),
            ):
                if row.get(key):
                    g.add((vw, prop, Literal(row[key])))
            if row.get("anker_tekst"):
                g.add((vw, v.ns.ankerTekst, Literal(row["anker_tekst"], lang="nl")))
            summary.relaties += 1

    def graaf_stand(self, bwb_ids: list[str]) -> dict[str, Stand]:
        """Wat staat er nu per regeling in de graaf: tekens, en of de WTI-verrijking erbij zit.

        Eén query, voor de importpoort én de graafwacht. Een regeling die niet in de uitkomst staat
        heeft geen named graph, of een zonder tekst: `Stand()`. Fouten gaan naar de aanroeper, want
        daar verschillen ze: de wacht importeert dan, de poort schrijft dan juist niet.
        """
        grafen = " ".join(f"<{self._vocab.graph(bwb_id)}>" for bwb_id in bwb_ids)
        ns = self._vocab.ns
        bindings = self._select_bindings(
            'SELECT ?g (SUM(STRLEN(STR(COALESCE(?t, "")))) AS ?tekens) (COUNT(?o) AS ?wti) WHERE { '
            f"VALUES ?g {{ {grafen} }} GRAPH ?g {{ "
            f"{{ ?s <{ns.tekst}> ?t }} UNION {{ ?w <{ns.uitgegevenDoor}> ?o }} "
            "} } GROUP BY ?g"
        )
        rijen = {b.get("g", {}).get("value", ""): b for b in bindings}
        stand: dict[str, Stand] = {}
        for bwb_id in bwb_ids:
            rij = rijen.get(str(self._vocab.graph(bwb_id)), {})
            stand[bwb_id] = Stand(
                tekens=int(rij.get("tekens", {}).get("value", 0)),
                wti=int(rij.get("wti", {}).get("value", 0)) > 0,
            )
        return stand

    def graaf_is_compleet(self, bwb_ids: list[str]) -> bool:
        """Staat elke gevraagde regeling met tekst in de repository?

        De goedkope peiling waarop de *graafwacht* draait (`--alleen-bij-verlies`). Eén SELECT, geen
        download bij overheid.nl: dat is wat hem elk kwartier betaalbaar maakt.

        **Waarom dit bestaat.** GraphDB draait op Azure zonder persistente opslag en komt na een
        herstart leeg op — geen repository `inning`, geen data. Die repository wordt door precies
        één ding aangemaakt: deze importer. Draait die alleen na een deploy en wekelijks via cron,
        dan maakt een onverwachte herstart de graaf tot bijna zeven dagen onbruikbaar. Lex meldt
        dan eerlijk `Repository inning doesn't exist` en weigert terecht uit eigen geheugen te
        citeren, maar niemand ziet het en niets herstelt het.

        **Tekens, geen marker.** Een graph met triples maar zonder tekst telt als verlies. Meer dan
        "tekens > 0" hoeft niet: een named-graph PUT is atomair en de opslag verdwijnt in zijn
        geheel, dus een graph kan niet half leeglopen. Een opgeslagen verwachting zou in dezelfde
        graph staan en nooit afwijken van de inhoud.

        Elke fout telt als "niet compleet" en niet als crash: een ontbrekende repository geeft een
        HTTP 404, precies de toestand waarvoor deze controle bedoeld is. Wie hier zou opwerpen dat
        een netwerkstoring dan een onnodige import uitlokt heeft gelijk — dat kost één import, en
        het alternatief kost een graaf die leeg blijft.
        """
        try:
            stand = self.graaf_stand(bwb_ids)
        except (requests.RequestException, ValueError) as exc:
            logger.warning("graafpeiling mislukt (%s); de graaf geldt als incompleet", exc)
            return False
        ontbreekt = [bwb_id for bwb_id in bwb_ids if stand[bwb_id].tekens <= 0]
        if ontbreekt:
            logger.info(
                "graaf incompleet: %d van %d regelingen ontbreken (%s)",
                len(ontbreekt),
                len(bwb_ids),
                ", ".join(sorted(ontbreekt)),
            )
            return False
        logger.info("graaf compleet: alle %d regelingen aanwezig", len(bwb_ids))
        return True

    def ensure_fts_connector(self) -> None:
        """Waarborg de Lucene-FTS-connector (zelfherstellend, idempotent).

        Bestaat de connector niet, dan wordt hij aangemaakt; wijkt zijn
        configuratie af van de gewenste, dan wordt hij opnieuw aangemaakt
        (drop + create = volledige herindexering; gelogd als waarschuwing).
        """
        gewenst = _fts_connector_config(self._vocab)
        bestaand = self._fts_bestaande_config()
        # Subset-vergelijking: GraphDB vult de opgeslagen config aan met
        # defaults; alleen afwijkingen in wat wíj instellen tellen.
        if bestaand is not None and _config_omvat(gewenst, bestaand):
            logger.info("FTS-connector %s bestaat al (config actueel)", _FTS_CONNECTOR_NAAM)
            return
        if bestaand is not None:
            logger.warning(
                "FTS-connector %s heeft een verouderde config; opnieuw aanmaken "
                "(volledige herindexering)",
                _FTS_CONNECTOR_NAAM,
            )
            self._sparql_update(
                f"INSERT DATA {{ <{_LUC_INST}{_FTS_CONNECTOR_NAAM}> <{_LUC}dropConnector> [] }}"
            )
        config_json = json.dumps(gewenst)
        self._sparql_update(
            f"INSERT DATA {{ <{_LUC_INST}{_FTS_CONNECTOR_NAAM}> "
            f"<{_LUC}createConnector> '''{config_json}''' }}"
        )
        logger.info("FTS-connector %s aangemaakt", _FTS_CONNECTOR_NAAM)

    def ensure_similarity_index(self, *, herbouw: bool = False) -> None:
        """Waarborg de text-similarity-index (zelfherstellend, idempotent, nooit fataal).

        De tegenhanger van :meth:`ensure_fts_connector` voor `semantic_search`. De index overleeft
        een GraphDB-herstart niet, en een ontbrekende index valt niemand op: graph-qa laat
        `semantic_search` dan *stil* terugvallen op `search_wetgeving` (`agent/tools/__init__.py`),
        terwijl `SIMILARITY_INDEX` gewoon is gezet en `get_similarity_options` `{}` teruggeeft.

        **Een mislukking is hier geen importfout.** De wettekst staat dan al in de graaf en is
        volledig bevraagbaar; alleen het semantisch zoeken degradeert. Rood worden zou een geslaagde
        import weggooien om een hulpindex.

        Een bestaande index herbouwt hij alleen met `herbouw`, als er een wet bijkwam. Een similarity-index
        is een momentopname, dus na een wekelijkse herimport blijft hij op de vorige wettekst staan. Dat is
        de goedkope kant van de afweging — herbouwen kost bij elke run een training, terwijl de wettekst
        zelden verandert. Een ontbrekende wet is iets anders: na een run waarin ze mislukte, stond de index
        anders tot de volgende herstart op een onvolledige graaf.
        """
        try:
            if _SIMILARITY_NAAM in self._bestaande_similarity_indexen():
                if not herbouw:
                    logger.info("similarity-index %s bestaat al", _SIMILARITY_NAAM)
                    return
                self._http.delete(
                    f"{self._url}/rest/similarity",
                    params={"name": _SIMILARITY_NAAM},
                    headers={"X-GraphDB-Repository": self._repo},
                    auth=self._auth,
                    timeout=self._timeout,
                ).raise_for_status()
                logger.info("similarity-index %s weg, er kwam een wet bij", _SIMILARITY_NAAM)
            resp = self._http.post(
                f"{self._url}/rest/similarity",
                json=_similarity_index_config(self._vocab),
                headers={"X-GraphDB-Repository": self._repo},
                auth=self._auth,
                timeout=self._timeout,
            )
            resp.raise_for_status()
            logger.info("similarity-index %s aangemaakt", _SIMILARITY_NAAM)
        except Exception as exc:  # noqa: BLE001 – een hulpindex mag de import nooit rood maken
            logger.warning(
                "similarity-index %s niet aangemaakt (%s); semantic_search valt terug op "
                "tekstueel zoeken",
                _SIMILARITY_NAAM,
                exc,
            )

    def _bestaande_similarity_indexen(self) -> set[str]:
        """Namen van de similarity-indexen op deze repository."""
        resp = self._http.get(
            f"{self._url}/rest/similarity",
            headers={"X-GraphDB-Repository": self._repo},
            auth=self._auth,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        # GraphDB geeft een lijst indexen; oudere versies wikkelen 'm in een object.
        rijen = payload if isinstance(payload, list) else payload.get("indexes", [])
        return {r.get("name", "") for r in rijen if isinstance(r, dict)}

    def _select_bindings(self, query: str) -> list[dict]:
        """Voer een SELECT uit op de repository en geef de ruwe bindings terug."""
        resp = self._http.post(
            f"{self._url}/repositories/{self._repo}",
            data={"query": query},
            headers={"Accept": "application/sparql-results+json"},
            auth=self._auth,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json().get("results", {}).get("bindings", [])

    def _fts_bestaande_config(self) -> dict | None:
        """Huidige createConnector-config van de connector, of ``None``."""
        query = (
            f"SELECT ?createString {{ <{_LUC_INST}{_FTS_CONNECTOR_NAAM}> "
            f"<{_LUC}listConnectors> ?createString }}"
        )
        bindings = self._select_bindings(query)
        if not bindings:
            return None
        raw = bindings[0].get("createString", {}).get("value", "")
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            # Sommige GraphDB-versies geven via listConnectors niet de JSON-config
            # maar bv. de connector-naam terug. De connector bestáát dan wél, maar we
            # weten niet wáárop hij indexeert.
            #
            # De gewenste config teruggeven zou de subset-check laten slagen en een
            # herindexering besparen, maar dan blijft een connector op verouderde
            # predicaten staan en leveren de full-text-zoekopdrachten stil nul
            # treffers. Stille zoekuitval is erger dan een herindexering van enkele
            # seconden, dus bij twijfel bouwen we hem opnieuw.
            logger.warning(
                "FTS-connector %s bestaat maar de config is niet uitleesbaar (%r); "
                "opnieuw aanmaken om te voorkomen dat hij op verouderde predicaten blijft staan",
                _FTS_CONNECTOR_NAAM,
                raw,
            )
            return {}

    def _sparql_update(self, update: str) -> None:
        resp = self._http.post(
            f"{self._statements}",
            data={"update": update},
            auth=self._auth,
            timeout=self._timeout,
        )
        resp.raise_for_status()

    def write_ontology(self) -> None:
        """Vervang de ontologie-graaf (T-Box) in GraphDB (PUT = idempotent)."""
        graph = build_ontology(self._vocab)
        self._put_graph(self._vocab.ontology_graph(), graph)
        logger.info("Ontologie naar GraphDB geschreven (%d triples)", len(graph))

    def _put_graph(self, graph_iri: URIRef, graph: Graph) -> None:
        """RDF4J Graph Store PUT: vervang één named graph integraal."""
        resp = self._http.put(
            self._graph_store,
            params={"graph": str(graph_iri)},
            data=graph.serialize(format="turtle").encode("utf-8"),
            headers={"Content-Type": "text/turtle"},
            auth=self._auth,
            timeout=self._timeout,
        )
        if not resp.ok:
            # De melding van GraphDB zelf mee: `raise_for_status` noemt alleen status en URL, en daarmee was niet te zien
            # waarom de PUT van de Uitvoeringsbeschikking OB 1968 op acceptatie faalde (29 nov 2026).
            raise requests.HTTPError(
                f"PUT {graph_iri} gaf HTTP {resp.status_code}: {(resp.text or '').strip()[:_MAX_MELDING]}",
                response=resp,
            )

    def _wti_verrijking(self, g: Graph, wet_iri: URIRef, wti: WtiInfo) -> None:
        """WTI-triples op de wet-node: titels, thesaurustermen, grondslagen."""
        v = self._vocab
        # Eén citeertitel: lezers (api, Lex) gaan daarvan uit. Gelden er toch meer, dan zijn de andere alternatieve titels.
        for i, titel in enumerate(wti.citeertitels):
            g.add((wet_iri, v.ns.citeertitel if i == 0 else v.ns.alternatieveTitel, Literal(titel, lang="nl")))
        for titel in wti.niet_officiele_titels:
            g.add((wet_iri, v.ns.alternatieveTitel, Literal(titel, lang="nl")))
        for afkorting in wti.afkortingen:
            g.add((wet_iri, v.ns.afkorting, Literal(afkorting)))
        if wti.eerstverantwoordelijke:
            g.add((wet_iri, v.ns.eerstverantwoordelijke, Literal(wti.eerstverantwoordelijke)))
            # Spoor I6: hetzelfde ministerie als TOOI-URI, naast de tekst (die blijft voor wie hem al leest).
            if org := tooi.ministerie(wti.eerstverantwoordelijke):
                g.add((wet_iri, v.ns.eerstverantwoordelijkeOrganisatie, URIRef(org[0])))
                g.add((URIRef(org[0]), RDFS.label, Literal(org[1], lang="nl")))
        if wti.authority:
            # Verantwoordelijke organisatie als wet-overstijgende node (dezelfde
            # organisatie valt over regelingen heen samen op de slug-IRI).
            org = v.entiteit("organisatie", wti.authority)
            g.add((org, RDF.type, v.klasse("Organisatie")))
            g.add((org, RDFS.label, Literal(wti.authority, lang="nl")))
            g.add((org, v.ns.naam, Literal(wti.authority, lang="nl")))
            g.add((wet_iri, v.ns.uitgegevenDoor, org))
        for bwb_id in wti.wetsfamilie:
            g.add((wet_iri, v.ns.inFamilie, v.wet(bwb_id)))
        for hoofd, specifiek in wti.rechtsgebieden:
            hoofd_iri = self._begrip(g, hoofd)
            g.add((wet_iri, DCTERMS.subject, hoofd_iri))
            if specifiek:
                specifiek_iri = self._begrip(g, specifiek)
                g.add((specifiek_iri, SKOS.broader, hoofd_iri))
                g.add((wet_iri, DCTERMS.subject, specifiek_iri))
        for domein in wti.overheidsdomeinen:
            g.add((wet_iri, DCTERMS.subject, self._begrip(g, domein)))
        for bwb_id in wti.grondslagen:
            g.add((wet_iri, v.ns.heeftGrondslag, v.wet(bwb_id)))

    def _wti_element_relaties(self, g: Graph, label_iri: dict[str, URIRef], wti: WtiInfo) -> None:
        """Per-regelingelement uitgaande relaties uit de WTI: koppel het
        tekstdeel (via ``label-id``) aan de regelingen waarvoor het grondslag/
        bevoegdheid is, of die ernaar verwijzen. Doelen zijn open-world wet-IRI's."""
        v = self._vocab
        for label_id, rel in wti.element_relaties.items():
            bron = label_iri.get(label_id)
            if bron is None:
                continue  # geen node met dit label-id in deze wet
            for pred, bwb_ids in (
                (v.ns.grondslagVoor, rel.grondslag_voor),
                (v.ns.bevoegdheidVoor, rel.bevoegdheid_voor),
                (v.ns.verwijzingDoor, rel.verwijzing_door),
            ):
                for bwb_id in bwb_ids:
                    g.add((bron, pred, v.wet(bwb_id)))

    def _begrip(self, g: Graph, label: str) -> URIRef:
        """skos:Concept voor een thesaurusterm; convergeert open-world op slug-IRI."""
        iri = self._vocab.begrip(label)
        g.add((iri, RDF.type, SKOS.Concept))
        g.add((iri, SKOS.prefLabel, Literal(label, lang="nl")))
        g.add((iri, RDFS.label, Literal(label, lang="nl")))
        return iri

    def tel_tekens(self, graph: Graph) -> int:
        """De `bwb:tekst`-tekens van een gebouwde graph: de graafkant van de dekking."""
        return sum(len(str(o)) for o in graph.objects(None, self._vocab.ns.tekst))

    def vervang_wet(self, bwb_id: str, graph: Graph) -> None:
        """Vervang de named graph van deze wet. Pas na de importpoort: dit overschrijft alles."""
        self._put_graph(self._vocab.graph(bwb_id), graph)
        logger.info("Wet %s naar GraphDB geschreven (%d triples)", bwb_id, len(graph))
