import { describe, expect, it } from "vitest";

import { leesBewaard, tabLabel, type PaneelTab } from "./paneelTabs";

// Karakterisering van het tablabel en de strenge lezing van een bewaarde stand, per soort inhoud.

const ART = "urn:bwb:BWBR0004770:artikel:9";
const LIJST = { soort: "regelingen", titel: "Regelingen", kenmerken: [], rijen: [] };
const TOETS = { soort: "contenttoets", content: "x", bevindingen: [], ontbreekt: [{ tekst: "y" }] };
const contexten: Record<string, unknown>[] = [
  { soort: "bron", bron_iri: ART, titel: "" }, { soort: "bron", bron_iri: ART, titel: "Artikel 9 eigen" },
  { soort: "element", element_id: "e", titel: "" }, { soort: "element", element_id: "e", titel: "E" },
  { soort: "bibliotheek", werkgebied_id: "w", titel: "" },
  { soort: "stuk", brontype: "kamerstuk", id: "kst-1", titel: "" }, { soort: "stuk", brontype: "kamerstuk", id: "kst-1", titel: "Stuk" },
  { soort: "contextopbouw", titel: "" },
  { soort: "contenttoets", toets: TOETS, titel: "" },
  { soort: "bepalingen", bepalingen: [{ iri: ART, label: "Art. 9" }], titel: "" },
  { soort: "bepalingen", bepalingen: [{ iri: ART, label: "Art. 9" }], titel: "Zes" },
  { soort: "bepalingen", bepalingen: [], titel: "" },
  { soort: "bepalingen", bepalingen: [{ iri: 1 }], titel: "" },
  { soort: "lijst", lijst: LIJST, titel: "" }, { soort: "lijst", lijst: LIJST, titel: "Regelingen" },
  { soort: "lijst", lijst: { kapot: 1 }, titel: "" },
  { soort: "overzicht", overzicht: { gevraagd: "invordering" }, titel: "" },
  { soort: "overzicht", overzicht: { gevraagd: 1 }, titel: "x" },
  { soort: "bron" }, { soort: "element" }, { soort: "bibliotheek" }, { soort: "stuk", brontype: "x" }, { soort: "onbekend" }, { titel: "geen soort" },
];
const inhouden: unknown[] = [
  ...contexten.map((ctx) => ({ soort: "context", ctx })),
  { soort: "context", ctx: "geen object" },
  { soort: "annotatie", doel: { bron_iri: ART, label: "Lid 1", citeertitel: "Iw 1990" }, tab: "tekst", extra: [], graaf: {} },
  { soort: "annotatie", doel: { bron_iri: ART, label: "" }, tab: "graaf", extra: [], graaf: {} },
  { soort: "annotatie", doel: { bron_iri: ART }, tab: "anders", extra: [], graaf: {} },
  { soort: "annotatie", doel: { bron_iri: ART }, tab: "tekst", extra: "x", graaf: {} },
  { soort: "artefact", artefact: { soort: "werkgebied", werkgebied_id: "w", ref: { werkgebied_id: "w" }, titel: "W" } },
  { soort: "artefact", artefact: { soort: "begrippen", werkgebied_id: "w", ref: { werkgebied_id: "w" }, titel: "" } },
  { soort: "artefact", artefact: { soort: "werkgebied" } },
  { soort: "raar" }, null, "tekst",
];

describe("paneeltabs – karakterisering", () => {
  it("welke bewaarde inhoud geldig is", () => {
    expect(inhouden.map((inhoud) => !!leesBewaard({ tabs: [{ inhoud }] }))).toMatchSnapshot();
  });
  it("het label van elke geldige tab, met en zonder vanuit", () => {
    const labels = inhouden.flatMap((inhoud) => {
      const stand = leesBewaard({ tabs: [{ inhoud }] });
      const label = (t: PaneelTab) => { try { return tabLabel(t); } catch (e) { return `gooit: ${(e as Error).message}`; } };
      return stand ? [label(stand.tabs[0]), label({ ...stand.tabs[0], vanuit: "het gesprek" } as PaneelTab)] : [];
    });
    expect(labels).toMatchSnapshot();
  });
});
