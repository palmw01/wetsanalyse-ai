import sys, re, xml.etree.ElementTree as ET
xml, pas = sys.argv[1], open(sys.argv[2]).read().strip().rstrip("…")
root = ET.parse(xml).getroot()
n = lambda s: " ".join(s.split())
als = [n("".join(e.itertext())) for e in root.iter("al")]
als = [a for a in als if a]
rest, gebruikt = n(pas), []
while rest:
    hit = [(i, a) for i, a in enumerate(als) if rest.startswith(a)]
    if not hit:
        # laatste stuk: afgekapt begin van een alinea?
        pre = [(i, a) for i, a in enumerate(als) if a.startswith(rest)]
        if pre: gebruikt.append((pre[0][0], "afgekapt")); rest = ""; break
        print("NIET LETTERLIJK vanaf:", rest[:120]); break
    i, a = max(hit, key=lambda x: len(x[1])); gebruikt.append((i, len(a))); rest = rest[len(a):].lstrip()
print("alineas:", gebruikt, "totaal", len(als))
print("aaneengesloten:", all(b[0]-a[0]==1 for a,b in zip(gebruikt, gebruikt[1:])))
