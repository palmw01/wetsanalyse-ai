"""Het traceerbaarheidsoverzicht van een werkgebied (G4, `docs/architectuur/plan-methode-gaten-fase3.md` §4).

Elk resultaat van de analyse – begrip, afleidingsregel, open punt en scenariostap – tot de primaire bron herleid: één rij
per resultaat met de ketens (paden) die van het resultaat naar een bronnode lopen, met de jci of de vindplaats van die
bronnode (`annotatie_v2_store.bronreferenties`, in één batch voor het hele werkgebied).

- **Afgeleid, niet opgeslagen** (K4): de module leest wat er is, in een vast aantal queries per werkgebied, ongeacht hoeveel
  koppelingen of dragers er zijn (geen N+1; `tests/test_werkgebied_herleiding.py` telt ze).
- **Per rij** de stand van het resultaat, per bronnode de rol in de bronselectie van het werkgebied (`analyseren` of
  `context`; de meest specifieke selectie die de bronnode omvat, leeg = buiten de bronselectie), `zonder_bron` als geen
  keten bij een bronnode eindigt (die rijen staan bovenaan), en `rust_op_contextbron` met de regel van de afleidingsregels
  (`regel_store.contextbronnen`, dezelfde functie, niet nagebouwd).
- **Twee ingangen** op dezelfde rijen: `soort` (begrippen, regels, open punten, stappen) en `scenario` (per scenario de
  stappen; bij elke stap ook de begrippen en regels die het naspelen ernaast zet, uit `scenario_naspelen.stapselectie`).
- **Open punten** volgen hun aanhakingen (`AANHAKINGEN`: elke soort van `open_punt_contracts.Aanhaking` heeft hier een
  keten; `tests/poort/test_herleiding_aanhakingen.py` maakt een nieuwe soort zonder keten rood) en de grondslag van de
  gekozen lezing.

Een afgewezen koppeling of drager draagt niets en telt niet mee; een vervangen of afgewezen begrip of regel is historie en
staat er niet in. Lex leest dit niet (geen regel in `agent_toegang.TOEGESTAAN`): het is een werkweergave en een csv.
"""
from __future__ import annotations

import csv
import io
import json
from typing import Any, Literal

from bronmodel.vindplaats import vindplaats
from fastapi import APIRouter, Depends
from sqlalchemy import select

from . import annotatie_v2_store as annotaties, bestandsnaam, db
from .annotatie_export import cel
from .auth import require_client
from .begrip_store import in_werkgebied
from .regel_store import contextbronnen
from .routers.auth import actieve_userid
from .scenario_naspelen import stapselectie
from .scenario_store import sid
from .werkgebied_store import omvat, werkgebied_rij

router = APIRouter(prefix="/werkgebieden/{werkgebied_id}", tags=["herleiding"], dependencies=[Depends(require_client)])

SCHEMA = "herleiding-v1"
Ingang = Literal["soort", "scenario"]
INGANGEN: tuple[str, ...] = ("soort", "scenario")
#: De groepen van de ingang `soort`, in deze volgorde.
SOORTEN: dict[str, str] = {"begrip": "Begrippen", "regel": "Afleidingsregels", "open_punt": "Open punten",
                           "stap": "Scenariostappen"}
KOLOMMEN = ("groep", "resultaat_id", "resultaat", "soort", "stand", "zonder_bron", "pad", "schakel", "element_id",
            "label", "jci", "artikel", "lid", "rol_bronselectie")
_WEG_BEGRIP = ("vervangen",)
_WEG_REGEL = ("afgewezen", "vervangen")


def _kort(tekst: str, n: int = 120) -> str:
    tekst = " ".join((tekst or "").split())
    return tekst if len(tekst) <= n else tekst[: n - 1].rstrip() + "…"


def _artikel_lid(bron_iri: str) -> tuple[str, str]:
    v = vindplaats(bron_iri)
    if v is None:
        return "", ""
    pad = dict(v.pad)
    return pad.get("artikel", ""), pad.get("lid", "")


class _Gegevens:
    """Alles wat de herleiding leest, in een vast aantal queries; daarna rekent ze zonder database."""

    def __init__(self) -> None:
        self.werkgebied: Any = None
        self.selecties: list[dict] = []
        self.begrippen: dict[str, dict] = {}
        self.koppelingen: dict[str, list[dict]] = {}
        self.regels: dict[str, dict] = {}
        self.dragers: dict[str, list[dict]] = {}
        self.open_punten: list[dict] = []
        self.scenarios: list[dict] = []
        self.stapselecties: dict[str, list[dict]] = {}
        self.deelvragen: dict[str, dict] = {}
        self.elementen: dict[str, dict] = {}
        self.bron: dict[tuple[str, str], dict] = {}

    # --- lezen ------------------------------------------------------------------------------------------------------

    async def lees(self, conn, werkgebied_id: str, ingang: str) -> None:
        self.werkgebied = await werkgebied_rij(conn, werkgebied_id)
        s = db.werkgebied_bronselecties
        self.selecties = [{"id": r.id, "bron_iri": r.bron_iri, "bereik": r.bereik, "rol": r.rol,
                           "label": r.label or r.bron_iri, "snapshot_id": r.snapshot_id or ""}
                          for r in (await conn.execute(select(s).where(
                              s.c.werkgebied_id == werkgebied_id, s.c.verwijderd.is_(None)))).all()]
        b = db.begrippen
        self.begrippen = {r.id: {"id": r.id, "naam": (r.inhoud or {}).get("naam", ""), "status": r.status}
                          for r in (await conn.execute(select(b.c.id, b.c.status, b.c.inhoud).where(
                              in_werkgebied(werkgebied_id)))).all()}
        k = db.begrip_koppelingen
        for r in (await conn.execute(select(k.c.begrip_id, k.c.element_id, k.c.rol, k.c.bewijs).where(
                k.c.werkgebied_id == werkgebied_id, k.c.verwijderd.is_(None), k.c.beoordeling != "afgewezen")
                .order_by(k.c.toegevoegd, k.c.id))).all():
            self.koppelingen.setdefault(r.begrip_id, []).append(
                {"element_id": r.element_id, "rol": r.rol, "bewijs": r.bewijs or {}})
        rt = db.regels
        self.regels = {r.id: {"id": r.id, "status": r.status, "inhoud": r.inhoud or {}}
                       for r in (await conn.execute(select(rt.c.id, rt.c.status, rt.c.inhoud).where(
                           rt.c.werkgebied_id == werkgebied_id))).all()}
        d = db.regel_dragers
        for r in (await conn.execute(select(d.c.regel_id, d.c.element_id, d.c.rol, d.c.geval, d.c.bewijs).where(
                d.c.werkgebied_id == werkgebied_id, d.c.verwijderd.is_(None), d.c.beoordeling != "afgewezen")
                .order_by(d.c.toegevoegd, d.c.id))).all():
            self.dragers.setdefault(r.regel_id, []).append(
                {"element_id": r.element_id, "rol": r.rol, "geval": r.geval or "", "bewijs": r.bewijs or {}})
        o = db.open_punten
        self.open_punten = [{"id": r.id, "status": r.status, "inhoud": r.inhoud or {}, "keuze": r.keuze or {}}
                            for r in (await conn.execute(select(o.c.id, o.c.status, o.c.inhoud, o.c.keuze).where(
                                o.c.werkgebied_id == werkgebied_id).order_by(o.c.aangemaakt, o.c.id))).all()]
        sc = db.scenarios
        self.scenarios = [{"id": r.id, "sid": sid(r.nr), "status": r.status, "inhoud": r.inhoud or {}}
                          for r in (await conn.execute(select(sc.c.id, sc.c.nr, sc.c.status, sc.c.inhoud).where(
                              sc.c.werkgebied_id == werkgebied_id).order_by(sc.c.volgorde, sc.c.nr))).all()]
        if ingang == "scenario":
            # Eén selectie per scenario (drie queries elk); een werkgebied heeft een handvol scenario's, geen honderden.
            for x in self.scenarios:
                self.stapselecties[x["id"]] = await stapselectie(conn, werkgebied_id, x["inhoud"])
        dv, dk = db.werkgebied_deelvragen, db.werkgebied_deelvraag_koppelingen
        self.deelvragen = {r.id: {"id": r.id, "vraag": r.vraag, "bronnen": []} for r in (await conn.execute(
            select(dv.c.id, dv.c.vraag).where(dv.c.werkgebied_id == werkgebied_id, dv.c.verwijderd.is_(None)))).all()}
        if self.deelvragen:
            for r in (await conn.execute(select(dk.c.deelvraag_id, dk.c.doel_id).where(
                    dk.c.deelvraag_id.in_(sorted(self.deelvragen)), dk.c.soort == "bron"))).all():
                self.deelvragen[r.deelvraag_id]["bronnen"].append(r.doel_id)
        await self._lees_elementen(conn)
        await self._lees_bronnen(conn)

    def _markering_ids(self) -> set[str]:
        """Elke markering die de herleiding noemt: via een koppeling of drager (die dragen hun bewijs) en los, in een
        stap, een aanhaking of een grondslag (die zoeken hun bronnode via hun laag)."""
        ids = {x["element_id"] for xs in (*self.koppelingen.values(), *self.dragers.values()) for x in xs}
        for x in self.scenarios:
            for st in x["inhoud"].get("stappen", []):
                ids |= _stapmarkeringen(st)
        for p in self.open_punten:
            ids |= {a["id"] for a in p["inhoud"].get("hangt_aan", []) if a.get("soort") == "markering"}
            ids |= {g["id"] for lz in p["inhoud"].get("lezingen", []) for g in lz.get("grondslag", [])
                    if g.get("soort") == "markering"}
        return ids

    async def _lees_elementen(self, conn) -> None:
        ids = self._markering_ids()
        if not ids:
            return
        e, laag = db.annotatie_v2_elementen, db.annotatie_v2_lagen
        q = (select(e.c.id, e.c.inhoud, laag.c.bron_iri, laag.c.snapshot_id)
             .select_from(e.outerjoin(laag, laag.c.id == e.c.laag_id)).where(e.c.id.in_(sorted(ids))))
        for r in (await conn.execute(q)).all():
            el = r.inhoud or {}
            self.elementen[r.id] = {"klasse": el.get("klasse", ""), "tekst": el.get("tekst", ""),
                                    "bron_iri": r.bron_iri or "", "snapshot_id": r.snapshot_id or ""}

    async def _lees_bronnen(self, conn) -> None:
        """De bronreferenties van alle bronnodes in één batch."""
        paren: set[tuple[str, str]] = set()
        for xs in (*self.koppelingen.values(), *self.dragers.values()):
            paren |= {_bronpaar(x["bewijs"]) for x in xs}
        paren |= {(el["snapshot_id"], el["bron_iri"]) for el in self.elementen.values()}
        paren |= {(sel["snapshot_id"], sel["bron_iri"]) for sel in self.selecties}
        for p in self.open_punten:
            paren |= {("", g["id"]) for lz in p["inhoud"].get("lezingen", []) for g in lz.get("grondslag", [])
                      if g.get("soort") == "bron"}
        self.bron = await annotaties.bronreferenties(conn, {x for x in paren if x[1]})

    # --- schakels ---------------------------------------------------------------------------------------------------

    def rol_in_selectie(self, bron_iri: str) -> str:
        """De rol van de meest specifieke bronselectie die deze bronnode omvat; leeg = buiten de bronselectie."""
        omvattend = [s for s in self.selecties if omvat(s, bron_iri)]
        return max(omvattend, key=lambda s: len(s["bron_iri"]))["rol"] if omvattend else ""

    def bronnode(self, snapshot_id: str, bron_iri: str) -> dict:
        ref = self.bron.get((snapshot_id, bron_iri)) or annotaties.bronreferentie({"bron_iri": bron_iri})
        artikel, lid = _artikel_lid(bron_iri)
        return {"soort": "bronnode", "id": bron_iri, "label": ref.get("label") or ref.get("vindplaats") or bron_iri,
                "jci": ref.get("jci", ""), "url": ref.get("bron_url") or ref.get("url") or "",
                "vindplaats": ref.get("vindplaats", ""), "artikel": artikel, "lid": lid,
                "rol_bronselectie": self.rol_in_selectie(bron_iri)}

    def markering(self, element_id: str, bewijs: dict | None = None, rol: str = "") -> list[list[dict]]:
        el = self.elementen.get(element_id, {})
        tekst = el.get("tekst") or (bewijs or {}).get("tekst", "")
        klasse = el.get("klasse") or (bewijs or {}).get("klasse", "")
        schakel = {"soort": "markering", "id": element_id, "label": _kort(f"{klasse} “{tekst}”" if tekst else klasse
                                                                           or element_id), "rol": rol}
        snapshot, iri = _bronpaar(bewijs) if bewijs and _bronpaar(bewijs)[1] else (el.get("snapshot_id", ""),
                                                                                   el.get("bron_iri", ""))
        return [[schakel, self.bronnode(snapshot, iri)]] if iri else [[schakel]]

    def selectie(self, selectie_id: str, rol: str = "") -> list[list[dict]]:
        sel = next((s for s in self.selecties if s["id"] == selectie_id), None)
        if sel is None:
            return [[{"soort": "bronselectie", "id": selectie_id, "label": "(niet meer in de bronselectie)", "rol": rol}]]
        schakel = {"soort": "bronselectie", "id": selectie_id, "label": sel["label"], "rol": rol or sel["rol"]}
        return [[schakel, self.bronnode(sel["snapshot_id"], sel["bron_iri"])]]

    # --- ketens per resultaat ---------------------------------------------------------------------------------------

    def begrip(self, begrip_id: str) -> list[list[dict]]:
        return [pad for k in self.koppelingen.get(begrip_id, [])
                for pad in self.markering(k["element_id"], k["bewijs"], k["rol"])]

    def regel(self, regel_id: str, geval: str | None = None) -> list[list[dict]]:
        dragers = self.dragers.get(regel_id, [])
        if geval is not None:
            dragers = [d for d in dragers if d["geval"] in ("", geval)]
        return [[{**pad[0], "geval": d["geval"]} if d["geval"] else pad[0], *pad[1:]]
                for d in dragers for pad in self.markering(d["element_id"], d["bewijs"], d["rol"])]

    def stap(self, scenario: dict, stap: dict, selectie: dict | None = None) -> list[list[dict]]:
        """De keten van een stap: het rechtsfeit, de bronnen van de stap en van haar toestanden, de verwijzingen in de
        toestanden; met `selectie` (ingang scenario) ook de begrippen en regels die het naspelen bij de stap zet."""
        paden: list[list[dict]] = []
        feit = stap.get("rechtsfeit") or {}
        if feit.get("markering_id"):
            paden += [[{**p[0], "rol": "rechtsfeit"}, *p[1:]] for p in self.markering(feit["markering_id"])]
        if feit.get("begrip_id"):
            paden += self._via("begrip", feit["begrip_id"], "rechtsfeit")
        from .scenario_controle import _betrekkingen
        for rb in _betrekkingen(stap):
            v = rb.get("verwijzing") or {}
            if v.get("soort") == "markering":
                paden += [[{**p[0], "rol": "toestand"}, *p[1:]] for p in self.markering(v["id"])]
            elif v.get("soort") == "begrip":
                paden += self._via("begrip", v["id"], "toestand")
        for bron in [*stap.get("bronnen", []), *(x for rb in _betrekkingen(stap) for x in rb.get("bronnen", []))]:
            paden += (self.markering(bron["id"], rol="bron") if bron["soort"] == "markering"
                      else self.selectie(bron["id"]))
        if selectie is not None:
            al = {p[0]["id"] for p in paden if p[0]["soort"] == "begrip"}
            for b in sorted(selectie["begrip_ids"] - al):
                if b in self.begrippen and self.begrippen[b]["status"] not in _WEG_BEGRIP:
                    paden += self._via("begrip", b, "bij de stap")
            for r in sorted(selectie["regel_ids"]):
                if r in self.regels and self.regels[r]["status"] not in _WEG_REGEL:
                    paden += self._via("regel", r, "bij de stap")
        return _uniek(paden)

    def _via(self, soort: str, id_: str, rol: str = "") -> list[list[dict]]:
        """Een resultaat als schakel, met zijn eigen ketens erachter (een begrip in een stap, een regel aan een punt)."""
        schakel = {**self.schakel(soort, id_), "rol": rol}
        onder = self.begrip(id_) if soort == "begrip" else self.regel(id_)
        return [[schakel, *pad] for pad in onder] or [[schakel]]

    def schakel(self, soort: str, id_: str) -> dict:
        if soort == "begrip":
            b = self.begrippen.get(id_, {})
            return {"soort": "begrip", "id": id_, "label": b.get("naam") or id_, "stand": b.get("status", "")}
        r = self.regels.get(id_, {})
        return {"soort": "regel", "id": id_, "label": self.regelnaam(id_), "stand": r.get("status", "")}

    def regelnaam(self, regel_id: str) -> str:
        inhoud = self.regels.get(regel_id, {}).get("inhoud", {})
        return self.begrippen.get(inhoud.get("regelbegrip_id", ""), {}).get("naam") or regel_id

    def stap_vinden(self, scenario_id: str, stap_id: str) -> tuple[dict | None, dict | None, str]:
        sc = next((x for x in self.scenarios if x["id"] == scenario_id), None)
        for n, st in enumerate((sc or {}).get("inhoud", {}).get("stappen", []), start=1):
            if st.get("id") == stap_id:
                return sc, st, f"{sc['sid']}.{n}"  # type: ignore[index]
        return sc, None, ""

    def stapschakel(self, sc: dict, st: dict, nr: str) -> dict:
        return {"soort": "stap", "id": st.get("id", ""), "scenario_id": sc["id"],
                "label": f"{nr} {st.get('gebeurtenis', '')}".strip(), "stand": sc["status"]}

    def open_punt(self, p: dict) -> list[list[dict]]:
        paden: list[list[dict]] = []
        for a in p["inhoud"].get("hangt_aan", []):
            paden += AANHAKINGEN[a["soort"]](self, a)
        gekozen = (p["keuze"] or {}).get("gekozen", "")
        lezing = next((lz for lz in p["inhoud"].get("lezingen", []) if gekozen and lz.get("label") == gekozen), None)
        if lezing is not None:
            schakel = {"soort": "lezing", "id": f"{p['id']}#{gekozen}", "label": f"Lezing {gekozen}",
                       "rol": "grondslag"}
            for g in lezing.get("grondslag", []):
                paden += [[schakel, *pad] for pad in _grondslag(self, g)]
        return _uniek(paden)


def _bronpaar(bewijs: dict | None) -> tuple[str, str]:
    b = bewijs or {}
    return b.get("snapshot_id", ""), b.get("eigenaar_iri", "")


def _stapmarkeringen(stap: dict) -> set[str]:
    from .scenario_controle import _betrekkingen, genoemd
    ids = set(genoemd(stap)[1])
    ids |= {b["id"] for b in [*stap.get("bronnen", []), *(x for rb in _betrekkingen(stap) for x in rb.get("bronnen", []))]
            if b.get("soort") == "markering"}
    return ids


def _uniek(paden: list[list[dict]]) -> list[list[dict]]:
    gezien, uit = set(), []
    for p in paden:
        sleutel = tuple((s["soort"], s["id"], s.get("rol", "")) for s in p)
        if sleutel not in gezien:
            gezien.add(sleutel)
            uit.append(p)
    return uit


def _grondslag(g: _Gegevens, grond: dict) -> list[list[dict]]:
    if grond["soort"] == "markering":
        return g.markering(grond["id"])
    if grond["soort"] == "begrip":
        return g._via("begrip", grond["id"])
    if grond["soort"] == "bron":
        return [[g.bronnode("", grond["id"])]]
    # Een stuk naast de wet (Kamerstuk, beleid): een bron, maar geen bronnode in de graaf.
    return [[{"soort": "stuk", "id": grond["id"], "label": grond.get("label") or grond["id"]}]]


# --- de aanhakingen van een open punt: elke soort van `open_punt_contracts.Aanhaking` heeft hier een keten ------------

def _aan_regel(g: _Gegevens, a: dict) -> list[list[dict]]:
    return g._via("regel", a["id"])


def _aan_geval(g: _Gegevens, a: dict) -> list[list[dict]]:
    schakel = {**g.schakel("regel", a["id"]), "geval": a.get("geval", "")}
    return [[schakel, *pad] for pad in g.regel(a["id"], a.get("geval", ""))] or [[schakel]]


def _aan_markering(g: _Gegevens, a: dict) -> list[list[dict]]:
    return g.markering(a["id"], rol=a.get("rol", ""))


def _aan_begrip(g: _Gegevens, a: dict) -> list[list[dict]]:
    return g._via("begrip", a["id"])


def _aan_deelvraag(g: _Gegevens, a: dict) -> list[list[dict]]:
    dv = g.deelvragen.get(a["id"])
    schakel = {"soort": "deelvraag", "id": a["id"], "label": _kort(dv["vraag"]) if dv else "(deelvraag bestaat niet meer)"}
    return [[schakel, *pad] for b in (dv or {}).get("bronnen", []) for pad in g.selectie(b)] or [[schakel]]


def _aan_werkgebied(g: _Gegevens, a: dict) -> list[list[dict]]:
    schakel = {"soort": "werkgebied", "id": a["id"], "label": g.werkgebied.naam if g.werkgebied is not None else a["id"]}
    return [[schakel, *pad] for s in g.selecties if s["rol"] == "analyseren" for pad in g.selectie(s["id"])] or [[schakel]]


def _aan_stap(g: _Gegevens, a: dict) -> list[list[dict]]:
    sc, st, nr = g.stap_vinden(a.get("scenario", ""), a["id"])
    if sc is None or st is None:
        return [[{"soort": "stap", "id": a["id"], "scenario_id": a.get("scenario", ""),
                  "label": "(stap staat niet meer in het scenario)"}]]
    schakel = g.stapschakel(sc, st, nr)
    return [[schakel, *pad] for pad in g.stap(sc, st)] or [[schakel]]


#: Per soort aanhaking de keten. De vormtest leest de sleutels van dit woordenboek en vergelijkt ze met de soorten van
#: `Aanhaking.soort`: komt er een soort bij zonder keten, dan wordt hij rood.
AANHAKINGEN = {
    "regel": _aan_regel,
    "geval": _aan_geval,
    "markering": _aan_markering,
    "begrip": _aan_begrip,
    "deelvraag": _aan_deelvraag,
    "werkgebied": _aan_werkgebied,
    "stap": _aan_stap,
}


# --- de rijen ---------------------------------------------------------------------------------------------------------

def _rij(g: _Gegevens, soort: str, id_: str, label: str, stand: str, paden: list[list[dict]], **extra) -> dict:
    bronnen: dict[str, dict] = {}
    for pad in paden:
        if pad and pad[-1]["soort"] == "bronnode":
            bronnen.setdefault(pad[-1]["id"], pad[-1])
    context = {s["bron_iri"]: s["label"] for s in g.selecties if s["rol"] == "context"}
    rust = contextbronnen(list(bronnen), list(context))
    return {"soort": soort, "id": id_, "label": label, "stand": stand, **extra,
            "zonder_bron": not bronnen, "rust_op_contextbron": [context[c] for c in rust],
            "bronnen": list(bronnen.values()), "ketens": paden}


def _zonder_bron_eerst(rijen: list[dict]) -> list[dict]:
    return sorted(rijen, key=lambda r: not r["zonder_bron"])  # stabiel: verder de volgorde van het werkgebied


def _per_soort(g: _Gegevens) -> list[dict]:
    rijen: dict[str, list[dict]] = {s: [] for s in SOORTEN}
    for b in sorted(g.begrippen.values(), key=lambda b: (b["naam"].lower(), b["id"])):
        if b["status"] not in _WEG_BEGRIP:
            rijen["begrip"].append(_rij(g, "begrip", b["id"], b["naam"] or b["id"], b["status"], g.begrip(b["id"])))
    for r in sorted(g.regels.values(), key=lambda r: (g.regelnaam(r["id"]).lower(), r["id"])):
        if r["status"] not in _WEG_REGEL:
            rijen["regel"].append(_rij(g, "regel", r["id"], g.regelnaam(r["id"]), r["status"], g.regel(r["id"])))
    for p in g.open_punten:
        rijen["open_punt"].append(_rij(g, "open_punt", p["id"], _kort(p["inhoud"].get("vraag", "")), p["status"],
                                       g.open_punt(p)))
    for sc in g.scenarios:
        for n, st in enumerate(sc["inhoud"].get("stappen", []), start=1):
            schakel = g.stapschakel(sc, st, f"{sc['sid']}.{n}")
            rijen["stap"].append(_rij(g, "stap", schakel["id"], schakel["label"], schakel["stand"], g.stap(sc, st),
                                      scenario_id=sc["id"]))
    return [{"soort": s, "id": s, "label": naam, "rijen": _zonder_bron_eerst(rijen[s])} for s, naam in SOORTEN.items()]


def _per_scenario(g: _Gegevens) -> list[dict]:
    uit = []
    for sc in g.scenarios:
        selectie = {x["stap_id"]: x for x in g.stapselecties.get(sc["id"], [])}
        rijen = []
        for n, st in enumerate(sc["inhoud"].get("stappen", []), start=1):
            schakel = g.stapschakel(sc, st, f"{sc['sid']}.{n}")
            rijen.append(_rij(g, "stap", schakel["id"], schakel["label"], schakel["stand"],
                              g.stap(sc, st, selectie.get(st.get("id", ""), {"begrip_ids": set(), "regel_ids": set()})),
                              scenario_id=sc["id"]))
        uit.append({"soort": "scenario", "id": sc["id"], "label": f"{sc['sid']} {sc['inhoud'].get('naam', '')}".strip(),
                    "stand": sc["status"], "rijen": _zonder_bron_eerst(rijen)})
    return uit


async def herleiding(werkgebied_id: str, ingang: str = "soort") -> dict:
    """Het traceerbaarheidsoverzicht van een werkgebied, langs de ingang `soort` of `scenario`."""
    g = _Gegevens()
    async with db.get_engine().connect() as conn:
        await g.lees(conn, werkgebied_id, ingang)
    groepen = _per_scenario(g) if ingang == "scenario" else _per_soort(g)
    rijen = [r for gr in groepen for r in gr["rijen"]]
    return {"schema": SCHEMA, "werkgebied_id": werkgebied_id, "werkgebied": g.werkgebied.naam, "ingang": ingang,
            "op": db.utcnow().isoformat(),
            "telling": {"rijen": len(rijen), "zonder_bron": sum(r["zonder_bron"] for r in rijen),
                        "rust_op_contextbron": sum(bool(r["rust_op_contextbron"]) for r in rijen)},
            "groepen": groepen}


def csv_export(data: dict) -> bytes:
    """Eén regel per schakel; een rij zonder keten krijgt één regel zonder schakel, zodat ze in de csv blijft staan.
    Elke cel met de formuleverdediging van de exports."""
    tekst = io.StringIO()
    w = csv.writer(tekst)
    w.writerow(KOLOMMEN)
    for gr in data["groepen"]:
        for r in gr["rijen"]:
            basis = {"groep": gr["label"], "resultaat_id": r["id"], "resultaat": r["label"], "soort": r["soort"],
                     "stand": r["stand"], "zonder_bron": "ja" if r["zonder_bron"] else "nee"}
            leeg = {k: "" for k in KOLOMMEN}
            if not r["ketens"]:
                w.writerow([cel({**leeg, **basis}[k]) for k in KOLOMMEN])
            for n, pad in enumerate(r["ketens"], start=1):
                for s in pad:
                    regel = {**leeg, **basis, "pad": n, "schakel": s["soort"], "element_id": s["id"],
                             "label": s.get("label", ""), "jci": s.get("jci", ""), "artikel": s.get("artikel", ""),
                             "lid": s.get("lid", ""), "rol_bronselectie": s.get("rol_bronselectie", "")}
                    w.writerow([cel(regel[k]) for k in KOLOMMEN])
    return tekst.getvalue().encode("utf-8-sig")


@router.get("/herleiding")
async def get_herleiding(werkgebied_id: str, ingang: Ingang = "soort", formaat: Literal["json", "csv"] = "json",
                         download: bool = False, actor: str = Depends(actieve_userid)):
    """Elk resultaat van het werkgebied tot zijn bron herleid. Met `formaat=csv` (of `download=true`) als bestand."""
    data = await herleiding(werkgebied_id, ingang)
    if formaat == "json" and not download:
        return data
    naam = bestandsnaam.met_tijd(f"herleiding-{ingang}-{werkgebied_id}", formaat, data["op"])
    if formaat == "csv":
        return bestandsnaam.download(csv_export(data), "text/csv; charset=utf-8", naam)
    return bestandsnaam.download(json.dumps(data, ensure_ascii=False, indent=2).encode(), "application/json", naam)
