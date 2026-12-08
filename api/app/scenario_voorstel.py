"""Het stapvoorstel uit de relaties (G10e, plan methode-gaten fase 5 §4, deel 5b): zonder model, puur.

Voor elke stap met een rechtsfeit dat een markering is, geven de relaties *creëert*, *wijzigt* en *beëindigt* vanaf die
markering (ADR-011) de rechtsgevolgen: het effect, de rechtsbetrekking als verwijzing naar haar markering, en de relatie
`R…` als grondslag. De toestand ná de stap is de toestand ervoor, plus wat ontstaat, min wat eindigt, met wat wijzigt
vervangen. Vóór de eerste stap is de toestand leeg; vóór een volgende stap is ze de toestand ná het voorstel van de
vorige. Het voorstel zegt dus wat de analyse zegt, los van wat de jurist schreef.

- **Een relatie die nog een voorstel van de keten is** (`lifecycle: voorgesteld`), gaat mee met die stand
  (`relatie.stand: "voorstel"`); een afgewezen of vervangen relatie niet.
- **Waar het niet lukt, komt een gat met een reden** (`GATEN`): geen rechtsfeit, een rechtsfeit dat alleen een begrip
  is, een markering die er niet meer is, een rechtsfeit zonder zulke relatie, een relatie naar een rechtsbetrekking die
  er niet meer is, iets dat wijzigt of eindigt maar ervoor niet gold, of een toestand die langer wordt dan een stap
  draagt. Een stap buiten het werkgebied krijgt geen gevolgen: de toestand gaat ongewijzigd door.
- **Wat de jurist invulde, wordt nooit overschreven** (`samenvoegen`): per veld (toestand vóór, toestand na,
  rechtsgevolgen) neemt `overnemen` het voorstel alleen over als het veld leeg is. Staat er al iets, dan blijft het, en
  komt elke afwijking als `verschillen` in beeld (`alleen_voorstel`, `alleen_scenario`). Gelijk is gelijk op de
  verwijzing (soort en id), en zonder verwijzing op de tekst.

De vorm van de respons (`GET …/scenarios/{id}/voorstel`) is stabiel: deel 5c (Lex vult het scenario aan) leest haar.
Per stap `toen`, `voorstel` en `overnemen` (elk `{toestand_voor, toestand_na, rechtsgevolgen}` in de vorm van een
stap), `verschillen`, `gaten` en `over_te_nemen`. Een rechtsgevolg van het voorstel draagt daarnaast `relatie`
(`{type, leesvorm, stand, herkomst}`) en een rechtsbetrekking in een toestand van het voorstel `relatie_stand`; de
contractvorm van een stap kent die sleutels niet, dus wie overneemt, laat ze weg (de werkplek doet dat met
`teBewaren`).
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from . import jas_relaties
from .annotatie_v2_contracts import NIET_ACTUEEL, Lifecycle, is_vervangen
from .scenario_contracts import MAX_LIJST, RELATIETYPE, Effect

#: Het effect bij elk relatietype (de omkering van `scenario_contracts.RELATIETYPE`).
EFFECT_VAN: dict[str, Effect] = {t: e for e, t in RELATIETYPE.items()}

#: De velden van een stap waarover het voorstel gaat, in deze volgorde.
VELDEN = ("toestand_voor", "toestand_na", "rechtsgevolgen")

#: De gaten met hun reden; `{…}` vult `gat` in.
GATEN = {
    "geen_rechtsfeit": "De stap heeft nog geen rechtsfeit, dus de relaties zeggen er niets over.",
    "rechtsfeit_zonder_markering": "Het rechtsfeit is alleen een begrip; de relaties hangen aan een markering.",
    "markering_weg": "De markering van het rechtsfeit is er niet meer, of is niet actueel.",
    "geen_relatie": "Het rechtsfeit draagt geen relatie creëert, wijzigt of beëindigt.",
    "eindpunt_weg": "De relatie {relatie} wijst naar een rechtsbetrekking die er niet (meer) is.",
    "wijzigt_niet_in_toestand": "De relatie {relatie} wijzigt een rechtsbetrekking die vóór deze stap niet gold.",
    "eindigt_niet_in_toestand": "De relatie {relatie} beëindigt een rechtsbetrekking die vóór deze stap niet gold.",
    "toestand_te_lang": f"De toestand na deze stap telt meer dan {MAX_LIJST} rechtsbetrekkingen.",
    "buiten_werkgebied": "De stap valt buiten het werkgebied: geen rechtsgevolgen uit de analyse.",
}

_TEKST_MAX = 300


def gat(code: str, **vul: str) -> dict[str, str]:
    return {"code": code, "reden": GATEN[code].format(**vul)}


def _kort(tekst: str) -> str:
    tekst = " ".join((tekst or "").split())
    return tekst if len(tekst) <= _TEKST_MAX else tekst[: _TEKST_MAX - 1].rstrip() + "…"


def actueel(element: dict | None) -> bool:
    """Een markering waarop een voorstel kan rusten: ze bestaat, is niet verouderd, vervangen of verworpen."""
    return bool(element) and not element.get("verouderd") and not is_vervangen(element) \
        and element.get("lifecycle") != Lifecycle.rejected.value


def geldt(relatie: dict) -> bool:
    """Een relatie die meetelt: niet afgewezen en niet vervangen. Een voorstel van de keten telt mee, met die stand."""
    return relatie.get("lifecycle") not in (*NIET_ACTUEEL, Lifecycle.rejected.value)


def stand(relatie: dict) -> str:
    return "voorstel" if relatie.get("lifecycle") == Lifecycle.voorgesteld.value else "vastgesteld"


def sleutel(rb: dict) -> tuple[str, ...]:
    """Wanneer twee rechtsbetrekkingen dezelfde zijn: op de verwijzing, en zonder verwijzing op de tekst."""
    v = rb.get("verwijzing") or {}
    if v.get("id"):
        return ("v", v.get("soort", ""), v["id"])
    return ("t", " ".join((rb.get("tekst") or "").lower().split()))


def gevolgsleutel(g: dict) -> tuple[str, ...]:
    return (g.get("effect", ""), *sleutel(g.get("rechtsbetrekking") or {}))


def _sleutel_van(veld: str):
    return gevolgsleutel if veld == "rechtsgevolgen" else sleutel


def relaties_per_rechtsfeit(relaties: Iterable[dict], markeringen: set[str]) -> dict[str, list[dict]]:
    """De geldende relaties creëert/wijzigt/beëindigt vanaf deze markeringen, per markering, in een vaste volgorde
    (ontstaat, wijzigt, eindigt; dan het id)."""
    volgorde = {Effect.ontstaat: 0, Effect.wijzigt: 1, Effect.eindigt: 2}
    uit: dict[str, list[dict]] = {}
    for r in relaties:
        van = r.get("van") or {}
        if r.get("type") in EFFECT_VAN and van.get("soort") == "element" and van.get("id") in markeringen and geldt(r):
            uit.setdefault(van["id"], []).append(r)
    for lijst in uit.values():
        lijst.sort(key=lambda r: (volgorde[EFFECT_VAN[r["type"]]], r.get("id", "")))
    return uit


def _gevolgen(stap: dict, per_feit: dict[str, list[dict]], elementen: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """De rechtsgevolgen van één stap uit de relaties, en de gaten."""
    if (stap.get("buiten_werkgebied") or {}).get("reden"):
        return [], [gat("buiten_werkgebied")]
    feit = stap.get("rechtsfeit") or {}
    m = feit.get("markering_id", "")
    if not m:
        return [], [gat("rechtsfeit_zonder_markering" if feit.get("begrip_id") else "geen_rechtsfeit")]
    if not actueel(elementen.get(m)):
        return [], [gat("markering_weg")]
    relaties = per_feit.get(m, [])
    if not relaties:
        return [], [gat("geen_relatie")]
    gevolgen, gaten = [], []
    for r in relaties:
        naar = r.get("naar") or {}
        doel = elementen.get(naar.get("id", "")) if naar.get("soort") == "element" else None
        if not actueel(doel):
            gaten.append(gat("eindpunt_weg", relatie=r["id"]))
            continue
        gevolgen.append({
            "effect": EFFECT_VAN[r["type"]].value,
            "rechtsbetrekking": {"tekst": _kort(doel.get("tekst", "")),
                                 "verwijzing": {"soort": "markering", "id": naar["id"]}, "bronnen": []},
            "grondslag": {"relatie_id": r["id"]},
            "relatie": {"type": r["type"], "leesvorm": (jas_relaties.RELATIETYPEN.get(r["type"]) or {}).get("leesvorm", ""),
                        "stand": stand(r), "herkomst": r.get("herkomst", "")}})
    return gevolgen, gaten


def _toestand_na(voor: list[dict], gevolgen: list[dict]) -> tuple[list[dict], list[dict]]:
    """Voor, plus wat ontstaat, min wat eindigt, met wat wijzigt vervangen. Wat wijzigt of eindigt maar ervoor niet gold,
    is een gat; wat wijzigt, komt er dan toch in (het geldt erna)."""
    na, gaten = [dict(x) for x in voor], []
    for g in gevolgen:
        rb = {**g["rechtsbetrekking"], "relatie_stand": g["relatie"]["stand"]}
        k = sleutel(rb)
        plek = next((i for i, x in enumerate(na) if sleutel(x) == k), None)
        effect = g["effect"]
        if effect == Effect.ontstaat.value:
            if plek is None:
                na.append(rb)
        elif effect == Effect.wijzigt.value:
            if plek is None:
                gaten.append(gat("wijzigt_niet_in_toestand", relatie=g["grondslag"]["relatie_id"]))
                na.append(rb)
            else:
                na[plek] = rb
        elif plek is None:
            gaten.append(gat("eindigt_niet_in_toestand", relatie=g["grondslag"]["relatie_id"]))
        else:
            del na[plek]
    if len(na) > MAX_LIJST:
        gaten.append(gat("toestand_te_lang"))
    return na, gaten


def afleiden(stappen: list[dict], relaties: Iterable[dict], elementen: dict[str, dict]) -> list[dict]:
    """Per stap het voorstel uit de analyse: `{toestand_voor, toestand_na, rechtsgevolgen}` en de gaten. Puur.

    `relaties` zijn de rijen van de annotatie (ADR-011: `id`, `type`, `van`, `naar`, `lifecycle`, `herkomst`);
    `elementen` de markeringen op id (minstens die van de rechtsfeiten en de rechtsbetrekkingen)."""
    feiten = {(st.get("rechtsfeit") or {}).get("markering_id", "") for st in stappen} - {""}
    per_feit = relaties_per_rechtsfeit(relaties, feiten)
    uit, voor = [], []
    for st in stappen:
        gevolgen, gaten = _gevolgen(st, per_feit, elementen)
        na, meer = _toestand_na(voor, gevolgen)
        uit.append({"voorstel": {"toestand_voor": voor, "toestand_na": na, "rechtsgevolgen": gevolgen},
                    "gaten": gaten + meer})
        voor = na
    return uit


def _kaal(x: dict, veld: str) -> dict:
    """De contractvorm van een rechtsbetrekking of rechtsgevolg, om te vergelijken (zonder wat de api afleidt)."""
    def rb(b: dict) -> dict:
        v = b.get("verwijzing")
        return {"tekst": b.get("tekst", ""), "verwijzing": {"soort": v["soort"], "id": v["id"]} if v else None,
                "bronnen": [{"soort": y["soort"], "id": y["id"]} for y in b.get("bronnen", [])]}
    if veld != "rechtsgevolgen":
        return rb(x)
    g = x.get("grondslag")
    return {"effect": x["effect"], "rechtsbetrekking": rb(x["rechtsbetrekking"]),
            "grondslag": {"relatie_id": g["relatie_id"]} if g else None}


def _label(x: dict, veld: str) -> str:
    rb = x.get("rechtsbetrekking") if veld == "rechtsgevolgen" else x
    rb = rb or {}
    tekst = rb.get("tekst") or (rb.get("verwijzing") or {}).get("label") or (rb.get("verwijzing") or {}).get("id", "")
    return f"{x['effect']}: {tekst}" if veld == "rechtsgevolgen" else tekst


def samenvoegen(toen: dict, voorstel: dict) -> dict:
    """Wat *Overnemen* bij één stap oplevert, en de verschillen. Een veld dat de jurist invulde, blijft zoals het is."""
    overnemen, verschillen = {}, []
    for veld in VELDEN:
        oud, nieuw = toen.get(veld) or [], voorstel.get(veld) or []
        overnemen[veld] = oud if oud else nieuw
        if not oud:
            continue
        k = _sleutel_van(veld)
        oud_k, nieuw_k = {k(x) for x in oud}, {k(x) for x in nieuw}
        verschillen += [{"veld": veld, "soort": "alleen_voorstel", "label": _label(x, veld)}
                        for x in nieuw if k(x) not in oud_k]
        verschillen += [{"veld": veld, "soort": "alleen_scenario", "label": _label(x, veld)}
                        for x in oud if k(x) not in nieuw_k]
    over = any([_kaal(x, v) for x in overnemen[v]] != [_kaal(x, v) for x in toen.get(v) or []] for v in VELDEN)
    return {"overnemen": overnemen, "verschillen": verschillen, "over_te_nemen": over}


def per_stap(stappen: list[dict], relaties: Iterable[dict], elementen: dict[str, dict], sid: str) -> list[dict]:
    """De stappen zoals de route ze geeft: `toen` (wat er staat), `voorstel`, `overnemen`, `verschillen`, `gaten`."""
    uit = []
    for n, (st, af) in enumerate(zip(stappen, afleiden(stappen, relaties, elementen), strict=True), start=1):
        toen = {v: st.get(v) or [] for v in VELDEN}
        uit.append({"stap_id": st.get("id", ""), "nr": f"{sid}.{n}", "gebeurtenis": st.get("gebeurtenis", ""),
                    "toen": toen, "voorstel": af["voorstel"], **samenvoegen(toen, af["voorstel"]), "gaten": af["gaten"]})
    return uit


def telling(stappen: list[dict]) -> dict[str, int]:
    return {"stappen": len(stappen),
            "met_voorstel": sum(bool(s["voorstel"]["rechtsgevolgen"]) for s in stappen),
            "met_gat": sum(bool(s["gaten"]) for s in stappen),
            "over_te_nemen": sum(s["over_te_nemen"] for s in stappen)}
