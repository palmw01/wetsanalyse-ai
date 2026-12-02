"""Lokale pre-baselineaudit. Geen modelaanroepen, geen referentiemutaties.

S1 is een diagnostisch meetmodel: lege klassen zijn géén productie-Candidates.
S2 verwijdert generieke bijdragen uit de juridische kandidaatruimte, zonder een
nieuwe contextgenerator te simuleren. De syntactische spans blijven in S1 beschikbaar.
De conceptcasussen (`referentieset/concept/`) lopen mee als diagnostiek: hun elementen staan apart in
`diagnostiek_ankers` en tellen nooit mee in de v1-scenario's.
Gebruik: python -m eval.detector_audit --json <bestand> [--vergelijk <voor.json>] [--concept concept[:ID]|geen]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from bronmodel.padcontrole import veilig_pad
from agent.jas_pipeline.besluit import STERK_BEWIJS, deterministisch
from agent.jas_pipeline.bewijssterkte import generiek_bewijs
from agent.jas_pipeline.classificatie import batches, systeemprompt, toolschema, userprompt
from agent.jas_pipeline.detectoren import BronTekst, detecteer_alles
from agent.jas_pipeline.fusie import _samen, fuseer
from agent.jas_pipeline.kandidaten import label_kandidaten
from agent.jas_pipeline.specificiteit import pas_toe
from agent.jas_pipeline.taal import SpacyProvider
from agent.jas_pipeline.taal.grenzen import VERSIE as GRENS_VERSIE
from agent.jas_pipeline.taal.structuur import VERSIE as STRUCTUUR_VERSIE
from agent.jas_pipeline.taal.verwijzingen import VERSIE as VERWIJZING_VERSIE
from eval import casusbron, manifest
from eval.kandidaat_eval import meet as kandidaatmeting
from eval.manifest import sha
from eval.metrieken import controleer_status, kern, laagste_status

# Uit de regeldefinities (`bewijs: generiek`), niet als losse lijst: een nieuwe generieke code verschuift
# anders stil de ablatie van S2.
GENERIEK = generiek_bewijs()
ROOT = manifest.ROOT
DIAGNOSTIEK = Path(__file__).resolve().parents[1] / "tests/fixtures/detector_audit_diagnostiek.json"


def generiek(k):
    codes = {e.code for e in k.evidence} - {"PRIORITY_APPLIED"}
    return bool(codes) and codes <= GENERIEK


def rij(k):
    b = deterministisch(k)
    return {"id": k.id, "bron": k.span.bron_iri, "start": k.span.start, "eind": k.span.eind,
            "tekst": k.span.tekst, "possible_classes": list(k.possible_classes),
            "bewijs": [e.model_dump() for e in k.evidence],
            "opties": [{"start": o.span.start, "eind": o.span.eind, "soort": o.soort} for o in k.span_options],
            "status": k.status.value, "route": b.door if b else "model"}


def samen_voordat_specificiteit(resultaten):
    samen = {}
    for r in resultaten:
        for k in r.kandidaten:
            samen[k.id] = _samen(samen[k.id], k) if k.id in samen else _samen(k, k)
    return samen


def scenario(resultaten, naam):
    if naam == "S0":
        return [rij(k) for k in fuseer(resultaten).kandidaten]
    if naam == "S2":
        rs = [r.model_copy(update={"kandidaten": tuple(k for k in r.kandidaten if not generiek(k))})
              for r in resultaten]
        return [rij(k) for k in fuseer(rs).kandidaten]
    if naam != "S1":
        raise ValueError(naam)
    onafhankelijk = defaultdict(list)
    for r in resultaten:
        for k in r.kandidaten:
            if not generiek(k):
                onafhankelijk[k.id].extend(k.possible_classes)
    met_klasse, leeg = [], []
    for kid, k in samen_voordat_specificiteit(resultaten).items():
        klassen = tuple(dict.fromkeys(onafhankelijk[kid]))
        if klassen:
            met_klasse.append(k.model_copy(update={"possible_classes": klassen}))
        else:
            leeg.append({**rij(k), "possible_classes": [], "route": "zonder_hypothese"})
    # Geen lege Candidate, ook niet via model_copy. Alleen echte hypotheses gaan door specificiteit.
    return sorted([rij(k) for k in label_kandidaten(pas_toe(tuple(met_klasse)))] + leeg,
                  key=lambda r: (r["bron"], r["start"], -r["eind"]))


def plekken(r, teksten, opties=False):
    grenzen = [(r["start"], r["eind"])]
    if opties:
        grenzen += [(o["start"], o["eind"]) for o in r["opties"]]
    return {(r["bron"], *kern(teksten[r["bron"]], s, e)) for s, e in grenzen}


def samenvatting(rijen, refs, teksten):
    core, opties = set(), set()
    met_klasse = set()
    for r in rijen:
        ps = plekken(r, teksten)
        core |= ps
        opties |= plekken(r, teksten, True)
        if r.get("status") != "REJECTED":
            met_klasse.update((*p, c) for p in ps for c in r["possible_classes"])
    gedekt = [r["id"] for r in refs if (r["bron"], r["start"], r["eind"]) in core]
    route = Counter(r["route"] for r in rijen)
    return {"kandidaten": len(rijen), "referenties": len(refs), "ankers_core": len(gedekt),
            "ankers_opties": sum((r["bron"], r["start"], r["eind"]) in opties for r in refs),
            "ankers_met_klasse": sum((r["bron"], r["start"], r["eind"], r["klasse"]) in met_klasse for r in refs),
            "gedekte_ankers": gedekt, "gemiddeld_klassen": sum(len(r["possible_classes"]) for r in rijen) / len(rijen)
                if rijen else None,
            "deterministisch": route["regel"], "specificiteit_afgewezen": route["specificiteit"],
            "classifier_kandidaten": route["model"], "zonder_hypothese": route["zonder_hypothese"],
            "classifier_batches_universeel": len({r["bron"] for r in rijen if r["route"] == "model"})}


def ankers(cases):
    return [{"id": c["id"] + "/" + g["gid"], "bron": c["id"], "klasse": g["klasse"],
             "start": kern(c["tekst"], g["start"], g["eind"])[0],
             "eind": kern(c["tekst"], g["start"], g["eind"])[1]}
            for c in cases for g in c["gold"]]


def meet(concept: str = "concept"):
    provider = SpacyProvider("nl_core_news_md")
    cases = casusbron.laad()
    status = laagste_status(controleer_status(c) for c in cases)
    concepten = casusbron.laad(concept) if concept != "geen" else []
    diagnostiek = json.loads(DIAGNOSTIEK.read_text()) + concepten
    teksten = {c["id"]: c["tekst"] for c in [*cases, *diagnostiek]}
    refs = ankers(cases)
    per_case = {}
    for c in [*cases, *diagnostiek]:
        a = provider.analyseer(c["tekst"])
        if a.gedegradeerd:
            raise RuntimeError(f"Audit vereist echte parse: {c['id']}: {a.fout}")
        rs = detecteer_alles(BronTekst.van_tekst(c["id"], c["tekst"], analyse=a))
        raw = [{**rij(k), "detector": r.detector, "versie": r.versie} for r in rs for k in r.kandidaten]
        f = fuseer(rs)
        model = [k for k in f.kandidaten if deterministisch(k) is None]
        payload = [{"system": systeemprompt(b), "user": userprompt(b, c["tekst"]), "tool": toolschema(b)}
                   for b in batches(model, "universeel")]
        before = samen_voordat_specificiteit(rs)
        per_case[c["id"]] = {
            "familie": c.get("familie"), "tekstsoort": c.get("tekstsoort"), "tekst": c["tekst"],
            "diagnostisch": bool(c.get("diagnostisch")),
            "bron_sha256": sha(c["tekst"].encode()), "raw": raw,
            "voor_specificiteit": [rij(k) for k in before.values()],
            "scenario": {s: scenario(rs, s) for s in ("S0", "S1", "S2")},
            "classifier_input_sha256": sha(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()),
            "parse_sha256": sha(repr(a).encode()),
            "detectiebijdragen": [b.model_dump(mode="json") for b in getattr(f, "bijdragen", ())],
            "detectoren": [{"naam": r.detector, "versie": r.versie, "n": len(r.kandidaten),
                            "overgeslagen": r.overgeslagen} for r in rs]}
    ids = [c["id"] for c in cases]
    raw = [r for cid in ids for r in per_case[cid]["raw"]]
    s0 = [r for cid in ids for r in per_case[cid]["scenario"]["S0"]]
    generic = [r for r in raw if {e["code"] for e in r["bewijs"]} <= GENERIEK]
    other = [r for r in raw if r not in generic]
    details = []
    for r in s0:
        gs = [x for x in generic if x["id"] == r["id"]]
        if not gs:
            continue
        os = [x for x in other if x["id"] == r["id"]]
        gc = {c for x in gs for c in x["possible_classes"]}
        oc = {c for x in os for c in x["possible_classes"]}
        ocodes = {e["code"] for x in os for e in x["bewijs"]}
        sterk_overlap = [x for x in other if x["bron"] == r["bron"] and x["id"] != r["id"]
                        and any(e["code"] in STERK_BEWIJS for e in x["bewijs"])
                        and x["start"] < r["eind"] and r["start"] < x["eind"]]
        s2 = next((x for x in per_case[r["bron"]]["scenario"]["S2"] if x["id"] == r["id"]), None)
        details.append({"id": r["id"], "bron": r["bron"], "tekst": r["tekst"],
                        "ook_andere_detector": bool(os), "ook_sterk_bewijs": bool(ocodes & STERK_BEWIJS),
                        "sterke_overlap_andere_grens": [
                            {"id": x["id"], "relatie": "binnen_sterk" if x["start"] <= r["start"] and r["eind"] <= x["eind"]
                             else "bevat_sterk" if r["start"] <= x["start"] and x["eind"] <= r["eind"] else "overlap"}
                            for x in sterk_overlap],
                        "toegevoegde_klassen_voor_specificiteit": sorted(gc - oc),
                        "toegevoegde_klassen_na_specificiteit": sorted(set(r["possible_classes"]) -
                            set(s2["possible_classes"] if s2 else [])),
                        "blokkeert_deterministisch": r["route"] == "model" and s2 is not None and bool(s2)
                                                     and s2["route"] == "regel"})
    uniek = {}
    for opts in (False, True):
        gp = set().union(*(plekken(r, teksten, opts) for r in generic))
        op = set().union(*(plekken(r, teksten, opts) for r in other))
        uniek["incl_opties" if opts else "core"] = [r["id"] for r in refs
                    if (r["bron"], r["start"], r["eind"]) in gp - op]
    m = manifest.maak(casusbron.STANDAARD, extra=[DIAGNOSTIEK, *casusbron.bestanden(concept)] if concepten
                      else [DIAGNOSTIEK])
    concept_refs = ankers(concepten)
    return {
        "schema_versie": 1, "manifest": m, "git_sha": m["git_sha"],
        "python": m["python"], "spacy": m["spacy"], "taalmodel": provider.model,
        "referentie_status": status, "ontwikkeling": ids, "diagnostiek": [c["id"] for c in diagnostiek],
        "referentieankers": refs,
        "config": {"deterministisch_accepteren": True, "classifier_granulariteit": "universeel",
                   "classifier_spankeuze": False, "modelaanroepen": 0,
                   "tekstgrenzen_versie": GRENS_VERSIE, "tekststructuur_versie": STRUCTUUR_VERSIE,
                   "verwijzingen_versie": VERWIJZING_VERSIE},
        "hashes": {**m["code"], **m["referentie"]},
        "kandidaat_eval": kandidaatmeting(),
        "scenario": {s: samenvatting([r for cid in ids for r in per_case[cid]["scenario"][s]], refs, teksten)
                     for s in ("S0", "S1", "S2")},
        # Diagnostisch: de conceptcasussen tegen hun eigen (niet beoordeelde) elementen. Nooit in een
        # v1-totaal; S0 is wat de keten nu doet.
        "diagnostiek_ankers": {"casussen": [c["id"] for c in concepten], "referentieankers": concept_refs,
                               "S0": samenvatting([r for c in concepten for r in per_case[c["id"]]["scenario"]["S0"]],
                                                  concept_refs, teksten) if concepten else None},
        "generic_np": {"raw_kandidaten": len(raw), "raw_generiek": len(generic),
                       "codes": dict(Counter(e["code"] for r in generic for e in r["bewijs"])),
                       "unieke_ankers": uniek, "kandidaten": details},
        "per_casus": per_case,
    }


def _per_plek(rijen, tekst):
    """S0-kandidaten op kernpositie: id's veranderen mee met de span, posities zijn vergelijkbaar.
    Oudere audits dragen de brontekst niet; daar is de ruwe positie de sleutel."""
    uit = {}
    for r in rijen:
        s, e = kern(tekst, r["start"], r["eind"]) if tekst else (r["start"], r["eind"])
        uit.setdefault((s, e), {"tekst": tekst[s:e] if tekst else r["tekst"], "klassen": set()})["klassen"].update(
            r["possible_classes"])
    return uit


def klassenverschil(voor_rijen, na_rijen, tekst):
    """Per kernpositie: nieuw, verdwenen, en welke klassen erbij of eraf gingen."""
    v, n = _per_plek(voor_rijen, tekst), _per_plek(na_rijen, tekst)
    uit = []
    for plek in sorted(v.keys() | n.keys()):
        a, b = v.get(plek), n.get(plek)
        if a and b and a["klassen"] == b["klassen"]:
            continue
        uit.append({"start": plek[0], "eind": plek[1], "tekst": (a or b)["tekst"],
                    "soort": "nieuw" if not a else "verdwenen" if not b else "klassen",
                    "klassen_bij": sorted((b or {"klassen": set()})["klassen"] - (a or {"klassen": set()})["klassen"]),
                    "klassen_af": sorted((a or {"klassen": set()})["klassen"] - (b or {"klassen": set()})["klassen"])})
    return uit


def vergelijk(voor, na):
    wijzigingen = {}
    for cid in voor["per_casus"].keys() & na["per_casus"].keys():
        v, n = voor["per_casus"][cid], na["per_casus"][cid]
        vr, nr = ({r["id"]: r for r in x["scenario"]["S0"]} for x in (v, n))
        verschillen = [{"id": kid, "voor": vr.get(kid), "na": nr.get(kid)} for kid in sorted(vr.keys() | nr.keys())
                       if vr.get(kid) != nr.get(kid)]
        wijzigingen[cid] = {"kandidaten": verschillen,
                           "plekken": klassenverschil(v["scenario"]["S0"], n["scenario"]["S0"], n.get("tekst") or v.get("tekst")),
                           "classifier_input_gelijk": v["classifier_input_sha256"] == n["classifier_input_sha256"],
                           "parse_gelijk": v["parse_sha256"] == n["parse_sha256"]}
    return {"voor": voor["scenario"], "na": na["scenario"], "per_casus": dict(sorted(wijzigingen.items())),
            "alleen_voor": sorted(voor["per_casus"].keys() - na["per_casus"].keys()),
            "alleen_na": sorted(na["per_casus"].keys() - voor["per_casus"].keys()),
            "verloren_devankers": sorted(set(voor["scenario"]["S0"]["gedekte_ankers"]) -
                                         set(na["scenario"]["S0"]["gedekte_ankers"]))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", required=True)
    ap.add_argument("--vergelijk")
    ap.add_argument("--concept", default="concept", help="concept[:ID,…] of 'geen'")
    args = ap.parse_args()
    m = meet(args.concept)
    if args.vergelijk:
        m["vergelijking"] = vergelijk(json.loads(veilig_pad(args.vergelijk).read_text()), m)
    veilig_pad(args.json).write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"scenario": m["scenario"], "generic_codes": m["generic_np"]["codes"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
