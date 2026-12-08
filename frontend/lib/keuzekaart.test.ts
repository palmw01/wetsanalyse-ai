// De keuzekaart voor open punten (fase 4a): de vorm van het event en het bericht, en de punten in de volgorde van de kaart.
import { describe, expect, it } from "vitest";

import { parseKeuzekaart, puntenVanKaart } from "./keuzekaart";

const kaart = {
  werkgebied_id: "wg1", werkgebied_naam: "Termijnen", regel: { id: "r1", naam: "R4 Vervaldag" },
  punten: [{ id: "op2", soort: "onderzoekspunt", soort_naam: "onderzoekspunt", vraag: "Wat zegt de Leidraad?" },
           { id: "op1", soort: "interpretatiekeuze", soort_naam: "interpretatiekeuze", vraag: "Telt de dag mee?" }],
  open: 14, melding: "",
};

describe("parseKeuzekaart", () => {
  it("neemt de kaart over zoals graph-qa haar stuurt", () => {
    expect(parseKeuzekaart(kaart)).toEqual({ werkgebied_id: "wg1", werkgebied_naam: "Termijnen", regel: { id: "r1", naam: "R4 Vervaldag" },
      punten: kaart.punten, open: 14 });
  });

  it("zonder regel alle punten van het werkgebied; een open telling onder het aantal punten telt de punten", () => {
    expect(parseKeuzekaart({ ...kaart, regel: null, open: 1 })).toMatchObject({ regel: null, open: 2 });
  });

  it("zonder werkgebied of zonder punten is er geen kaart; een punt zonder id valt weg", () => {
    expect(parseKeuzekaart({ ...kaart, werkgebied_id: "" })).toBeUndefined();
    expect(parseKeuzekaart({ ...kaart, punten: [] })).toBeUndefined();
    expect(parseKeuzekaart({ ...kaart, punten: [{ vraag: "x" }] })).toBeUndefined();
    expect(parseKeuzekaart("kaart")).toBeUndefined();
    expect(parseKeuzekaart({ ...kaart, punten: [{ id: "a" }, { vraag: "x" }] })?.punten).toEqual([{ id: "a", soort: "", soort_naam: "", vraag: "" }]);
  });
});

describe("puntenVanKaart", () => {
  it("de volgorde van de kaart, met de stand van nu; een punt dat er niet meer is valt weg", () => {
    const k = parseKeuzekaart(kaart)!;
    expect(puntenVanKaart(k, [{ id: "op1", status: "gekozen" }, { id: "op9" }])).toEqual([{ id: "op1", status: "gekozen" }]);
    expect(puntenVanKaart(k, [{ id: "op1" }, { id: "op2" }]).map((p) => p.id)).toEqual(["op2", "op1"]);
  });
});
