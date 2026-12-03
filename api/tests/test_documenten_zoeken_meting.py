"""De retrieval-eval van de eigen documenten (ADR-019 fase 5a, `scripts/meet_documenten_zoeken.py`): de set is
bruikbaar (elke verwachte tekst staat letterlijk op zijn pagina), de maten rekenen goed, en de meting draait van begin
tot eind op SQLite en, met `ANNOTATIE_TEST_DSN`, op Postgres."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path

from conftest import POSTGRES_DSN, vereis_postgres

_PAD = Path(__file__).resolve().parent.parent / "scripts" / "meet_documenten_zoeken.py"
_spec = importlib.util.spec_from_file_location("meet_documenten_zoeken", _PAD)
meting = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(meting)


def test_de_set_is_bruikbaar():
    s = meting.laad_set()
    assert meting.vormfouten(s) == []
    soorten = {v["soort"] for v in s["vragen"]}
    assert soorten == set(s["soorten"]), "elke soort heeft vragen"


def test_vormfouten_noemen_wat_niet_klopt():
    s = copy.deepcopy(meting.laad_set())
    v = s["vragen"]
    v[0]["verwacht"][0]["tekst"] = "dit staat er niet"
    v[1]["soort"] = "onbekend"
    v[2]["id"] = v[3]["id"]
    v[4]["zoekwoorden"] = " "
    v[5]["document"] = "bestaat-niet"
    v[6]["verwacht"][0]["pagina"] = 99
    geen = next(x for x in v if x["soort"] == "geen_antwoord")
    geen["verwacht"] = [{"pagina": 1, "tekst": "x"}]
    s["documenten"]["leeg"] = {"titel": ""}
    fouten = "\n".join(meting.vormfouten(s))
    for stuk in ("staat niet op p. 2", "onbekende soort", f"dubbel id {v[3]['id']}", "zoekwoorden zijn verplicht",
                 "onbekend document", "pagina 99 bestaat niet", "geen_antwoord heeft geen verwachting",
                 "leeg: titel en paginas"):
        assert stuk in fouten, stuk


def test_een_treffer_raakt_op_pagina_en_tekst_ook_over_een_afbreekteken():
    verwacht = [{"pagina": 3, "tekst": "betalingsachterstand van de aanvrager"}]
    t = {"document_id": "d", "pagina": 3, "tekst": "de betalings￾achterstand  van de\naanvrager liep op"}
    assert meting.raakt(t, "d", verwacht)
    assert not meting.raakt({**t, "pagina": 2}, "d", verwacht)
    assert not meting.raakt(t, "ander", verwacht)
    assert meting.rang([{**t, "pagina": 1}, t], "d", verwacht) == 2
    assert meting.rang([], "d", verwacht) is None


def test_het_kennisbankdeel_staat_in_de_kennisbank_en_noemt_zijn_bestand():
    s = meting.laad_set()
    kb = [v for v in s["vragen"] if meting.corpus(v) == "kennisbank"]
    assert len(kb) >= 30
    assert {"context", "verdringing", "zeldzaam", "nummer"} <= {v["soort"] for v in kb}
    bestanden = [d for d in s["documenten"].values() if d.get("bestand")]
    assert len(bestanden) >= 20 and all(d["kennisbank"] and d["tekst"] for d in bestanden)


def test_vormfouten_van_het_kennisbankdeel():
    s = copy.deepcopy(meting.laad_set())
    kb = [v for v in s["vragen"] if meting.corpus(v) == "kennisbank" and v["verwacht"]]
    kb[0]["verwacht"][0]["tekst"] = "dit staat er niet"
    kb[1]["corpus"] = "eigen"
    kb[2]["corpus"] = "elders"
    fouten = "\n".join(meting.vormfouten(s))
    for stuk in (f"{kb[0]['id']}: de verwachte tekst staat niet in {kb[0]['document']}",
                 f"{kb[1]['id']}: het corpus past niet bij het document", f"{kb[2]['id']}: onbekend corpus 'elders'"):
        assert stuk in fouten, stuk


def test_een_bestand_dat_ontbreekt_heeft_geen_tekst(tmp_path):
    (tmp_path / "set.json").write_text(json.dumps({"documenten": {"d": {"titel": "D", "bestand": "weg.md"}}}),
                                       encoding="utf-8")
    s = meting.laad_set(tmp_path / "set.json")
    assert s["documenten"]["d"]["tekst"] == ""
    assert "d: titel en paginas (of bron of bestand) zijn verplicht" in meting.vormfouten(s)


def test_zonder_pagina_raakt_elk_blok_van_het_document():
    verwacht = [{"tekst": "vier weken"}]
    assert meting.raakt({"document_id": "d", "pagina": 7, "tekst": "binnen vier weken"}, "d", verwacht)
    assert not meting.raakt({"document_id": "d", "pagina": 7, "tekst": "drie maanden"}, "d", verwacht)
    s = {"vragen": [{"id": "K1", "document": "d", "verwacht": verwacht}]}
    assert meting.tekstfouten(s, "d", ["kop", "binnen vier\nweken"]) == []
    assert meting.tekstfouten(s, "d", ["kop"]) == ["K1: de verwachte tekst staat in geen enkel blok van het document"]


def test_maten():
    assert meting.maten([1, 2, None, 6]) == {"n": 4, "recall@5": 0.5, "recall@10": 0.75,
                                             "mrr": round((1 + 0.5 + 1 / 6) / 4, 3)}
    assert meting.maten([]) == {"n": 0, "recall@5": None, "recall@10": None, "mrr": None}


def test_rapport_noemt_de_missers_en_wat_er_bij_geen_antwoord_terugkwam():
    s = {"soorten": ["letterlijk", "geen_antwoord"]}
    uitslagen = [
        {"id": "A", "soort": "letterlijk", "vorm": "vraag", "tekst": "wat?", "aantal": 0, "rang": None},
        {"id": "A", "soort": "letterlijk", "vorm": "zoekwoorden", "tekst": "wat", "aantal": 2, "rang": 1},
        {"id": "G", "soort": "geen_antwoord", "vorm": "vraag", "tekst": "x", "aantal": 3, "rang": None},
        {"id": "G", "soort": "geen_antwoord", "vorm": "zoekwoorden", "tekst": "x", "aantal": 0, "rang": None},
    ]
    md = meting.rapport(s, uitslagen, "test")
    assert "## Corpus: eigen" in md and "## Corpus: kennisbank" not in md
    assert "niet gevonden: A (letterlijk: 'wat?')" in md
    assert "geen antwoord (treffers die toch terugkwamen): G 3" in md
    assert "recall@5 100%" in md and "recall@5 0%" in md


def test_een_openbaar_document_noemt_bron_en_sha256():
    s = copy.deepcopy(meting.laad_set())
    extern = [k for k, d in s["documenten"].items() if d.get("bron")]
    assert extern, "de set heeft openbare documenten"
    s["documenten"][extern[0]]["sha256"] = "kort"
    v = next(x for x in s["vragen"] if x["document"] == extern[1])
    v["verwacht"][0]["tekst"] = ""
    fouten = "\n".join(meting.vormfouten(s))
    assert f"{extern[0]}: een bron is een https-adres met een sha256" in fouten
    assert f"{v['id']}: pagina en tekst zijn verplicht" in fouten
    zonder = meting.zonder_extern(s)
    assert not set(extern) & set(zonder["documenten"])
    assert all(x.get("document") not in extern for x in zonder["vragen"])


def test_tekstfouten_na_de_extractie():
    s = {"vragen": [{"id": "E1", "document": "d", "verwacht": [{"pagina": 1, "tekst": "staat er"},
                                                                 {"pagina": 3, "tekst": "x"}]},
                    {"id": "E2", "document": "ander", "verwacht": [{"pagina": 1, "tekst": "y"}]}]}
    assert meting.tekstfouten(s, "d", ["dit staat\ner", "twee"]) == [
        "E1: de verwachte tekst staat niet op p. 3 van het opgehaalde document"]


def _pdf(tekst_per_pagina: list[str]) -> bytes:
    import io

    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for tekst in tekst_per_pagina:
        c.drawString(72, 720, tekst)
        c.showPage()
    c.save()
    return buf.getvalue()


def test_haal_toetst_de_sha256_en_bewaart_in_de_cache(tmp_path):
    inhoud = _pdf(["een"])
    doc = {"bron": "https://voorbeeld.invalid/a.pdf", "sha256": hashlib.sha256(inhoud).hexdigest()}
    (tmp_path / f"{doc['sha256']}.pdf").write_bytes(inhoud)
    assert meting.haal(doc, tmp_path) == inhoud
    (tmp_path / f"{doc['sha256']}.pdf").write_bytes(b"anders")
    try:
        meting.haal(doc, tmp_path)
    except RuntimeError as fout:
        assert "sha256 klopt niet" in str(fout)
    else:
        raise AssertionError("een andere inhoud is een fout")
    try:
        meting.haal({"bron": "http://voorbeeld.invalid/b.pdf", "sha256": "0" * 64}, tmp_path / "leeg")
    except RuntimeError as fout:
        assert "alleen https" in str(fout)
    else:
        raise AssertionError("alleen https")


def _externe_set(tmp_path, tekst_p2: str) -> Path:
    inhoud = _pdf(["Brochure over uitstel", "De termijn is zes maanden na ontvangst"])
    sha = hashlib.sha256(inhoud).hexdigest()
    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / f"{sha}.pdf").write_bytes(inhoud)
    s = {"soorten": ["letterlijk", "geen_antwoord"],
         "documenten": {"brochure": {"titel": "Brochure", "bron": "https://voorbeeld.invalid/b.pdf", "sha256": sha}},
         "vragen": [{"id": "B1", "soort": "letterlijk", "document": "brochure", "vraag": "termijn",
                     "zoekwoorden": "zes maanden", "verwacht": [{"pagina": 2, "tekst": tekst_p2}]}]}
    pad = tmp_path / "set.json"
    pad.write_text(json.dumps(s), encoding="utf-8")
    return pad


def test_een_openbaar_document_gaat_door_de_echte_extractie(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNOTATIE_TEST_DSN", raising=False)
    pad = _externe_set(tmp_path, "zes maanden na ontvangst")
    assert meting.main(["--set", str(pad), "--dsn", "", "--cache", str(tmp_path / "cache"),
                        "--uit", str(tmp_path / "uit")]) == 0
    uit = json.loads((tmp_path / "uit" / "uitslagen.json").read_text(encoding="utf-8"))
    assert [u["rang"] for u in uit["uitslagen"]] == [1, 1]


def test_een_verwachte_tekst_die_niet_in_het_document_staat_meet_niet(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANNOTATIE_TEST_DSN", raising=False)
    pad = _externe_set(tmp_path, "staat er niet")
    assert meting.main(["--set", str(pad), "--dsn", "", "--cache", str(tmp_path / "cache")]) == 2
    assert "B1: de verwachte tekst staat niet op p. 2" in capsys.readouterr().err


def _draai(tmp_path, *extra) -> dict:
    assert meting.main(["--uit", str(tmp_path), "--zonder-extern", *extra]) == 0
    uit = json.loads((tmp_path / "uitslagen.json").read_text(encoding="utf-8"))
    assert (tmp_path / "rapport.md").read_text(encoding="utf-8").startswith("# Retrieval-eval")
    vragen = len(meting.zonder_extern(meting.laad_set())["vragen"])
    assert len(uit["uitslagen"]) == 2 * vragen
    return uit


def test_de_meting_draait_op_sqlite(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNOTATIE_TEST_DSN", raising=False)
    uit = _draai(tmp_path, "--dsn", "")
    # Op SQLite telt `_zoek_python` de termen (een OF): een letterlijke vraag in zoekwoorden vindt zijn passage.
    letterlijk = uit["samenvatting"]["eigen"]["zoekwoorden"]["per_soort"]["letterlijk"]
    assert letterlijk["recall@10"] == 1.0
    # De kennisbank (5g): de Markdown-stukken gaan door de echte extractie en de zoekvraag zoekt in de kennisbank.
    zeldzaam = uit["samenvatting"]["kennisbank"]["zoekwoorden"]["per_soort"]["zeldzaam"]
    assert zeldzaam["n"] and zeldzaam["recall@10"] > 0.5


def test_een_set_met_fouten_meet_niet(tmp_path, capsys):
    s = meting.laad_set()
    s["vragen"][0]["soort"] = "onbekend"
    pad = tmp_path / "set.json"
    pad.write_text(json.dumps(s), encoding="utf-8")
    assert meting.main(["--set", str(pad), "--dsn", ""]) == 2
    assert "onbekende soort" in capsys.readouterr().err


@vereis_postgres()
def test_de_meting_draait_op_postgres(tmp_path):
    uit = _draai(tmp_path, "--dsn", POSTGRES_DSN)
    # Een nummer in zoekwoorden ("vraag 25a", "artikel 26 Invorderingswet 1990") vindt de fulltext altijd.
    assert uit["samenvatting"]["eigen"]["zoekwoorden"]["per_soort"]["nummer"]["recall@5"] == 1.0
    assert uit["samenvatting"]["kennisbank"]["zoekwoorden"]["totaal"]["n"] > 20
