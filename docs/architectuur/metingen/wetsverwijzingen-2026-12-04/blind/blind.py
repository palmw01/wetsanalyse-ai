"""Blinde controle van X1a: de herkenning op echte publicaties, zonder labels (zie README.md in deze map).

    cd tools/graph-qa && uv run python ../../docs/architectuur/metingen/wetsverwijzingen-2026-12-04/blind/blind.py \\
        tests/fixtures/koop ../../api/scripts/wetsverwijzingen_set.json <uit.json>

De KOOP-opnamen van graph-qa (Staatsblad en Staatscourant, openbaar) als tekst per alinea; de namen van de regelingen uit
de graafstand van de meetset. Elke koppeling (een verwijzing met een BWB-id) is daarna met de hand beoordeeld
(`oordeel.json`). Draait in graph-qa omdat de api lxml niet heeft.
"""
import glob
import hashlib
import json
import sys

from lxml import etree
from bronmodel.wetsverwijzingen import Namen, Regeling, herken, met_context, regeling_uit
root = sys.argv[1]
s = json.load(open(sys.argv[2]))
namen = Namen([Regeling(r["bwb_id"], r["citeertitel"], tuple(r["afkortingen"])) for r in s["graaf"]["regelingen"]])
titels = {r["bwb_id"]: r["citeertitel"] for r in s["graaf"]["regelingen"]}
gezien = set(); uit = []
for pad in sorted(glob.glob(root + "/*.xml") + glob.glob(root + "/vragenset/*.xml")):
    data = open(pad, "rb").read()
    h = hashlib.sha256(data).hexdigest()
    if h in gezien or len(data) < 6000:
        continue
    gezien.add(h)
    try:
        doc = etree.fromstring(data)
    except etree.XMLSyntaxError:
        print(f"{pad}: geen XML, overgeslagen", file=sys.stderr)
        continue
    if doc.tag.endswith("searchRetrieveResponse"):
        continue
    titel = " ".join(doc.xpath("string(//*[local-name()='titel'][1])").split()) or " ".join(doc.xpath("string(//*[local-name()='intitule'][1])").split())
    alineas = [" ".join("".join(e.itertext()).split()) for e in doc.iter() if isinstance(e.tag, str) and etree.QName(e).localname in ("al", "intitule", "kop", "tussenkop")]
    ctx = regeling_uit([titel], namen)
    for a in alineas:
        for v in met_context(herken(a, namen), ctx):
            uit.append({"bestand": pad.rsplit("/", 1)[1], "titel": titel[:80], "tekst": a[v.start:v.eind],
                        "context": a[max(0, v.start - 60):v.eind + 40], "soort": v.soort, "bwb": v.bwb_id,
                        "regeling": titels.get(v.bwb_id, ""), "artikel": v.artikel, "lid": v.lid, "afgeleid": v.afgeleid})
json.dump(uit, open(sys.argv[3], "w"), ensure_ascii=False, indent=0)
print(len(uit), "herkend;", sum(1 for u in uit if u["bwb"]), "met bwb;", len(gezien), "documenten")
