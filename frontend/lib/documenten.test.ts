import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { uploadType } from "./documenten";

import {
  BEELD_UITLEG, beeldMelding, parseBeelden, paginasTekst, splitsAfgelezen, AFGELEZEN_VOORVOEGSEL,
  BELEID_SLEUTELS, DOCUMENTEN_UIT, beleidWijziging, docVindplaats, docVindplaatsenIn, documentTitel, markeerDocumentVindplaatsen, plekInTekst, documentBestandUrl, documentPlek, faseToon, grootteTekst,
  isDocumentBron, isGedeeld, isPdf, leesbaar, loopt, markeerDelen, parseDocVindplaats, parseDocument, parseDocumentAudit, parseDocumentBeheer,
  parseDocumentInstellingen, parseDocumentStand, parseDocumenten, passageInStukken, plekLabel, toetsBestand, uploadFoutTekst,
  type DocumentBeleid,
} from "./documenten";
import type { HastKnoop } from "./markering";
import { contextSleutelVan, tabLabel } from "./paneelTabs";
import { normaliseerBronnen, zonderKaarten, EIGEN_DOCUMENTEN } from "./bronnen";

const ID = "0b9e2c1a-3f4d-4e5f-8a9b-0c1d2e3f4a5b";
const BELEID: DocumentBeleid = { max_mb: 20, max_paginas: 300, max_per_gesprek: 10, max_per_gebruiker: 50, max_mb_per_gebruiker: 500, bewaardagen: 90, max_kennisbank: 200, max_mb_kennisbank: 2000 };

const doc = (over: Record<string, unknown> = {}) => ({
  id: ID, scope: "gebruiker", eigenaar: "wpalm", titel: "Beleidsnotitie", bestandsnaam: "notitie.pdf", mimetype: "application/pdf",
  grootte: 2_400_000, sha256: "x", paginas: 12, tokens_geschat: 18000, status: "klaar", weigerreden: null, extractor_versie: "1",
  virusscan: "overgeslagen", geupload_op: "2026-12-01T10:00:00Z", bijgewerkt_op: "2026-12-01T10:00:00Z",
  laatst_gebruikt_op: "2026-12-01T11:00:00Z", verloopt_op: "2027-03-01T11:00:00Z", verwijderd_op: null, verwijderd_door: null,
  gesprekken: ["g1"], in_gebruik: 1, ...over,
});

describe("de stand en de documenten uit de api", () => {
  it("een stand die niet aan staat of niet te lezen is, is uit", () => {
    expect(parseDocumentStand({ aan: false })).toBe(DOCUMENTEN_UIT);
    expect(parseDocumentStand(null)).toBe(DOCUMENTEN_UIT);
    expect(parseDocumentStand("aan")).toBe(DOCUMENTEN_UIT);
  });

  it("leest de limieten mee, en een onvolledig beleid als geen beleid", () => {
    expect(parseDocumentStand({ aan: true, formaten: ["application/pdf"], beleid: BELEID })).toEqual(
      { aan: true, formaten: ["application/pdf"], beleid: BELEID });
    expect(parseDocumentStand({ aan: true, beleid: { max_mb: 20 } })).toEqual({ aan: true, formaten: ["application/pdf"], beleid: null });
    expect(parseDocumentStand({ aan: true, formaten: [] }).formaten).toEqual(["application/pdf"]);
  });

  it("leest een document streng: zonder id of met een onbekende status geen document", () => {
    const d = parseDocument(doc());
    expect(d).toMatchObject({ id: ID, titel: "Beleidsnotitie", status: "klaar", paginas: 12, gesprekken: ["g1"] });
    expect(d && "bestond" in d).toBe(false);
    expect(parseDocument(doc({ bestond: true }))?.bestond).toBe(true);
    expect(parseDocument(doc({ status: "zoek" }))).toBeNull();
    expect(parseDocument(doc({ id: "" }))).toBeNull();
    expect(parseDocument([])).toBeNull();
    expect(parseDocument(doc({ titel: "" }))?.titel).toBe("notitie.pdf");
    expect(parseDocument(doc({ gesprekken: "g1", paginas: "12" }))).toMatchObject({ gesprekken: [], paginas: null });
    expect(parseDocumenten([doc(), { id: 1 }, doc({ id: "b" })]).map((x) => x.id)).toEqual([ID, "b"]);
    expect(parseDocumenten({})).toEqual([]);
  });

  it("het beheer: documenten, de som per eigenaar, de audit en de instellingen", () => {
    expect(parseDocumentBeheer({ documenten: [doc()], per_eigenaar: [{ eigenaar: "wpalm", aantal: 2, grootte: 10 }, { aantal: 1 }] }))
      .toEqual({ documenten: [expect.objectContaining({ id: ID })], per_eigenaar: [{ eigenaar: "wpalm", aantal: 2, grootte: 10 }] });
    expect(parseDocumentBeheer(null)).toEqual({ documenten: [], per_eigenaar: [] });
    expect(parseDocumentAudit([{ id: 3, actie: "verwijderd", actor: "beheer", rol: "beheerder", reden: "vertrek", tijdstip: "t",
      document_id: ID, eigenaar: "wpalm" }, { actie: 4 }])).toEqual([{ id: 3, actie: "verwijderd", actor: "beheer", rol: "beheerder",
      reden: "vertrek", tijdstip: "t", document_id: ID, eigenaar: "wpalm" }]);
    expect(parseDocumentAudit("x")).toEqual([]);
    expect(parseDocumentInstellingen({ beleid: BELEID, standaard: BELEID, maximum: { ...BELEID, max_mb: 50 } })?.maximum?.max_mb).toBe(50);
    expect(parseDocumentInstellingen({ beleid: {} })).toBeNull();
    expect(parseDocumentInstellingen(7)).toBeNull();
  });
});

describe("afbeeldingen in een document", () => {
  it("leest de beeldstand en zegt wat Lex niet ziet", () => {
    expect(parseDocument({ id: "d", status: "klaar", beelden: { met_beeld: [1, 2, "x"], alleen_beeld: [2] } })?.beelden)
      .toEqual({ met_beeld: [1, 2], alleen_beeld: [2] });
    expect(parseDocument({ id: "d", status: "klaar" })?.beelden).toBeNull();
    expect(parseBeelden("nee")).toBeNull();
    expect(paginasTekst([2])).toBe("p. 2");
    expect(paginasTekst([1, 2, 5])).toBe("p. 1, 2 en 5");
    expect(beeldMelding({ met_beeld: [1, 2], alleen_beeld: [2] }))
      .toBe(`P. 2 is alleen beeld; op p. 1 staat een afbeelding. ${BEELD_UITLEG}`);
    expect(beeldMelding({ met_beeld: [3, 4], alleen_beeld: [] })).toMatch(/^Op p. 3 en 4 staan afbeeldingen\./);
    expect(beeldMelding({ met_beeld: [], alleen_beeld: [] })).toBeNull();
    expect(beeldMelding(null)).toBeNull();
  });

  it("het voorvoegsel is dat van graph-qa", async () => {
    const { readFileSync } = await import("node:fs");
    const bron = readFileSync(new URL("../../tools/graph-qa/agent/grounding.py", import.meta.url), "utf8");
    expect(bron).toContain(`AFGELEZEN = "${AFGELEZEN_VOORVOEGSEL}p. {pagina}: {feit}"`);
  });

  it("houdt een waarde die van een paginabeeld is afgelezen apart", () => {
    expect(splitsAfgelezen([`${AFGELEZEN_VOORVOEGSEL}p. 2: 250000 euro`, "artikel 9"]))
      .toEqual({ afgelezen: ["p. 2: 250000 euro"], onbevestigd: ["artikel 9"] });
  });
});

describe("de toets vooraf en de chips", () => {
  it("alleen een PDF tot de grens; de api beslist, dit spaart een vergeefse upload", () => {
    expect(toetsBestand({ name: "a.pdf", type: "application/pdf", size: 1000 }, BELEID)).toBeNull();
    expect(toetsBestand({ name: "a.PDF", type: "", size: 1000 }, BELEID)).toBeNull();
    expect(toetsBestand({ name: "a.docx", type: "application/vnd.openxmlformats", size: 10 }, BELEID)).toBe("Alleen PDF-, Word-, tekst- en Markdown-bestanden kunnen erbij.");
    expect(toetsBestand({ name: "a.pdf", type: "application/pdf", size: 0 }, BELEID)).toBe("Het bestand is leeg.");
    expect(toetsBestand({ name: "a.pdf", type: "application/pdf", size: 21 * 1024 * 1024 }, BELEID)).toBe("Het bestand is groter dan 20 MB.");
    expect(toetsBestand({ name: "a.pdf", type: "application/pdf", size: 21 * 1024 * 1024 }, null)).toBeNull();
    expect(isPdf({ name: "x.txt", type: "" })).toBe(false);
  });

  it("de reden van een weigering: de melding van de api gaat voor, anders een zin per status", () => {
    expect(uploadFoutTekst({ status: 415, detail: "Dit is geen PDF (het bestand begint niet met %PDF)." })).toBe(
      "Dit is geen PDF (het bestand begint niet met %PDF).");
    expect(uploadFoutTekst({ status: 413, detail: "HTTP 413" })).toBe("Het bestand is te groot.");
    expect(uploadFoutTekst({ status: 415 })).toBe("Alleen PDF-, Word-, tekst- en Markdown-bestanden kunnen erbij.");
    expect(uploadFoutTekst({ status: 409, detail: "{\"code\":1}" })).toBe("Je zit aan de grens van het aantal documenten.");
    expect(uploadFoutTekst({ status: 404 })).toBe("Eigen documenten staan hier niet aan.");
    expect(uploadFoutTekst(null)).toBe("Het document kon niet worden toegevoegd.");
  });

  it("de toon draagt het oordeel, en een lopende verwerking wordt gepeild", () => {
    expect(faseToon("klaar")).toBe("groen");
    expect(faseToon("geweigerd")).toBe("rood");
    expect(faseToon("fout")).toBe("rood");
    expect(faseToon("verwijderd")).toBe("neutraal");
    expect(faseToon("controle")).toBe("geel");
    expect(["uploaden", "ontvangen", "controle", "verwerken"].every((f) => loopt(f as never))).toBe(true);
    expect(loopt("klaar")).toBe(false);
  });

  it("de grootte in gewone woorden", () => {
    expect(grootteTekst(312)).toBe("312 bytes");
    expect(grootteTekst(820 * 1024)).toBe("820 kB");
    expect(grootteTekst(2.4 * 1024 * 1024)).toBe("2,4 MB");
  });

  it("de limieten: alleen gehele getallen binnen het maximum, en alleen wat veranderde", () => {
    const invoer = Object.fromEntries(BELEID_SLEUTELS.map((k) => [k, String(BELEID[k])])) as Record<keyof DocumentBeleid, string>;
    expect(beleidWijziging(BELEID, invoer, null)).toEqual({ wijziging: {} });
    expect(beleidWijziging(BELEID, { ...invoer, bewaardagen: " 30 " }, null)).toEqual({ wijziging: { bewaardagen: 30 } });
    expect(beleidWijziging(BELEID, { ...invoer, max_mb: "2,5" }, null).fout).toMatch(/heel getal/);
    expect(beleidWijziging(BELEID, { ...invoer, max_mb: "60" }, { ...BELEID, max_mb: 50 }).fout).toMatch(/tussen 1 en 50/);
    expect(beleidWijziging(BELEID, { ...invoer, max_mb: "0" }, null).fout).toMatch(/het maximum/);
  });
});

describe("de vindplaats doc:<id>:p<n> (D4)", () => {
  it("alleen de vaste vorm met een uuid", () => {
    expect(parseDocVindplaats(`doc:${ID}:p3`)).toEqual({ id: ID, pagina: 3, eenheid: "pagina" });
    expect(parseDocVindplaats(`doc:${ID.toUpperCase()}:p3`)?.id).toBe(ID);
    expect(parseDocVindplaats(`doc:${ID}:p0`)).toBeNull();
    expect(parseDocVindplaats("doc:notitie:p3")).toBeNull();
    expect(parseDocVindplaats(`doc:${ID}:b3`)).toEqual({ id: ID, pagina: 3, eenheid: "blok" });
    expect(parseDocVindplaats(`doc:${ID}:x3`)).toBeNull();
    expect(parseDocVindplaats(undefined)).toBeNull();
    expect(docVindplaats({ id: ID, pagina: 7, eenheid: "pagina" })).toBe(`doc:${ID}:p7`);
    expect(docVindplaats({ id: ID, pagina: 7, eenheid: "blok" })).toBe(`doc:${ID}:b7`);
    expect(documentBestandUrl(ID)).toBe(`/api/documenten/${ID}/bestand`);
  });

  it("een documentbron herken je aan het brontype of de vindplaats; de offsets alleen als geldig bereik", () => {
    expect(isDocumentBron({ uri: `doc:${ID}:p2`, brontype: undefined })).toBe(true);
    expect(isDocumentBron({ uri: "x", brontype: "document" })).toBe(true);
    expect(isDocumentBron({ uri: "urn:bwb:BWBR0004770:artikel:9", brontype: "wettekst" })).toBe(false);
    expect(documentPlek({ uri: `doc:${ID}:p2`, label: "notitie.pdf", start: 4, eind: 9 })).toEqual(
      { id: ID, pagina: 2, eenheid: "pagina", titel: "notitie.pdf", start: 4, eind: 9 });
    expect(documentPlek({ uri: `doc:${ID}:p2`, label: "", start: 9, eind: 4 })).toEqual({ id: ID, pagina: 2, eenheid: "pagina", titel: "Eigen document" });
    expect(documentPlek({ uri: `doc:${ID}:p2`, label: "a", start: 1.5, eind: 4 })).not.toHaveProperty("start");
    expect(documentPlek({ uri: "doc:x:p2", label: "a" })).toBeNull();
    expect(plekLabel({ titel: "notitie.pdf", pagina: 3 })).toBe("notitie.pdf, p. 3");
  });
});

describe("de markering op de offsets", () => {
  it("telt in codepoints, zoals de tekstankers van bronmodel", () => {
    expect(markeerDelen("De termijn is zes weken.", 3, 10)).toEqual({ voor: "De ", passage: "termijn", na: " is zes weken." });
    // Een teken buiten het BMP telt als één.
    expect(markeerDelen("😀 termijn", 2, 9)).toEqual({ voor: "😀 ", passage: "termijn", na: "" });
    expect(markeerDelen("kort", 2, 10)).toBeNull();
    expect(markeerDelen("kort", 3, 3)).toBeNull();
    expect(markeerDelen("kort")).toBeNull();
  });

  it("vindt de passage in de stukken van pdf.js, los van witruimte en regelafbreking", () => {
    const stukken = ["De invorderings", "termijn is ", "zes weken", " na dagtekening.", "Artikel 2"];
    expect(passageInStukken(stukken, "termijn is zes weken")).toEqual([1, 2]);
    expect(passageInStukken(stukken, "invorderingstermijn")).toEqual([0, 1]);
    expect(passageInStukken(stukken, "niet aanwezig")).toEqual([]);
    expect(passageInStukken(stukken, "   ")).toEqual([]);
    expect(passageInStukken(["😀 ab", "cd"], "abcd")).toEqual([0, 1]);
  });

  it("toont een afbreekteken uit een PDF als streepje, met dezelfde offsets (meting 4d)", () => {
    const tekst = leesbaar("een pachtover￾eenkomst hebt");
    expect(tekst).toBe("een pachtover-eenkomst hebt");
    expect(markeerDelen(tekst, 4, 22)?.passage).toBe("pachtover-eenkomst");
    // pdf.js zet het streepje aan het regeleinde in het origineel.
    expect(passageInStukken(["een pachtover-", "eenkomst hebt"], "pachtover-eenkomst")).toEqual([0, 1]);
    expect(leesbaar("geen afbreekteken")).toBe("geen afbreekteken");
  });
});

describe("in de werkplek: tab en bronnenlijst", () => {
  it("één tab per document, met de titel", () => {
    const d = { soort: "document" as const, id: ID, titel: "notitie.pdf", pagina: 3, start: 1, eind: 4 };
    expect(contextSleutelVan(d)).toBe(`document:${ID}`);
    expect(contextSleutelVan({ ...d, pagina: 5 })).toBe(`document:${ID}`);
    expect(tabLabel({ sleutel: "x", inhoud: { soort: "context", ctx: d } })).toMatchObject({ kort: "notitie.pdf" });
  });

  it("eigen documenten staan in een eigen groep onder de wettekst, met hun plek", () => {
    const bronnen = [
      { label: "Artikel 9", uri: "urn:bwb:BWBR0004770:artikel:9", bron_iri: "urn:bwb:BWBR0004770:artikel:9", regeling: "Invorderingswet 1990" },
      { label: "notitie.pdf", uri: `doc:${ID}:p3`, brontype: "document", start: 4, eind: 12 },
      { label: "notitie.pdf", uri: `doc:${ID}:p3`, brontype: "document", start: 4, eind: 12 },
      { label: "notitie.pdf", uri: `doc:${ID}:p5`, brontype: "document" },
      { label: "verzonnen", uri: "doc:verzonnen:p1", brontype: "document" },
    ];
    const lijst = normaliseerBronnen(bronnen);
    const laatste = lijst.groepen.at(-1)!;
    expect(laatste.bwb_id).toBe(EIGEN_DOCUMENTEN);
    expect(laatste.naam).toBe("Eigen documenten");
    expect(laatste.items.map((i) => i.label)).toEqual(["notitie.pdf, p. 3", "notitie.pdf, p. 5", "verzonnen"]);
    expect(laatste.items[0].document).toEqual({ id: ID, pagina: 3, eenheid: "pagina", titel: "notitie.pdf", start: 4, eind: 12 });
    expect(laatste.items[2].document).toBeUndefined();
    expect(lijst.groepen[0].naam).toBe("Invorderingswet 1990");
    // Een kaart onder het antwoord haalt een document nooit uit de lijst.
    expect(zonderKaarten(bronnen, [{ iri: "urn:bwb:BWBR0004770:artikel:9", label: "", jci: "", regeling: "" }])).toHaveLength(4);
  });
});

describe("de vindplaats in de lopende tekst (bevindingen B3 en B7, proef op acceptatie 1 dec 2026)", () => {
  const ID = "23ef75c6-a497-45e4-b464-7e776e3b1f9c";

  it("vindt de vindplaats met haar haakjes, en laat een los haakje bij de zin", () => {
    const tekst = `"Uitstel" (doc:${ID}:p3) en verder doc:${ID}:p4. Zie (ook doc:${ID}:p1`;
    const v = docVindplaatsenIn(tekst);
    expect(v.map((x) => [x.pagina, tekst.slice(x.start, x.eind)])).toEqual([
      [3, `(doc:${ID}:p3)`], [4, `doc:${ID}:p4`], [1, `doc:${ID}:p1`]]);
    expect(docVindplaatsenIn("doc:geen-uuid:p3 en doc:" + ID + ":p0")).toEqual([]);
    // Dezelfde grenzen als graph-qa: geen hoofdletters, niet midden in een woord, geen staart erachter.
    expect(docVindplaatsenIn(`doc:${ID.toUpperCase()}:p3 xdoc:${ID}:p3 doc:${ID}:p3a doc:${ID}:p3:x`)).toEqual([]);
  });

  it("neemt de titel uit de bron zonder de pagina dubbel te noemen", () => {
    expect(documentTitel("werkinstructie-uitstel, p. 3", 3)).toBe("werkinstructie-uitstel");
    expect(documentTitel("Notitie over p. 3", 3)).toBe("Notitie over p. 3");
    expect(documentTitel("notitie, p. 2", 3)).toBe("notitie, p. 2");
    expect(documentTitel("", 1)).toBe("Eigen document");
    const plek = documentPlek({ uri: `doc:${ID}:p3`, label: "werkinstructie-uitstel, p. 3" });
    expect(plek && plekLabel(plek)).toBe("werkinstructie-uitstel, p. 3");
    const blok = documentPlek({ uri: `doc:${ID}:b4`, label: "memo, blok 4" });
    expect(blok && plekLabel(blok)).toBe("memo, blok 4");
  });

  it("de plek in de tekst komt alleen uit een bron van de beurt, met de passage", () => {
    const bronnen = [{ uri: `doc:${ID}:p3`, label: "werkinstructie, p. 3", start: 10, eind: 40 }];
    const p3 = { id: ID, pagina: 3, eenheid: "pagina" as const };
    expect(plekInTekst(p3, bronnen)).toEqual({ ...p3, titel: "werkinstructie", start: 10, eind: 40 });
    // Een pagina die geen bron is (verzonnen of afgekeurd), blijft platte tekst; een blok met hetzelfde nummer ook.
    expect(plekInTekst({ ...p3, pagina: 4 }, bronnen)).toBeNull();
    expect(plekInTekst({ ...p3, eenheid: "blok" }, bronnen)).toBeNull();
    expect(plekInTekst(p3, [])).toBeNull();
  });

  it("de rehype-plugin wikkelt de vindplaats in een cite, niet in code of een link", () => {
    const boom: HastKnoop = { type: "root", children: [
      { type: "element", tagName: "p", children: [{ type: "text", value: `Zie "x" (doc:${ID}:p3).` }] },
      { type: "element", tagName: "code", children: [{ type: "text", value: `doc:${ID}:p3` }] }] };
    markeerDocumentVindplaatsen()()(boom);
    const p = boom.children![0].children!;
    expect(p.map((k) => k.type === "text" ? k.value : `<${k.tagName} ${String(k.properties?.dataDocument)}>`))
      .toEqual(['Zie "x" ', `<cite doc:${ID}:p3>`, "."]);
    expect(boom.children![1].children![0]).toEqual({ type: "text", value: `doc:${ID}:p3` });
  });
});

describe("de bronnen uit de stroom (nameting acceptatie 2 dec 2026)", () => {
  it("parseBronnen houdt de plek van het citaat, zodat het venster ook live markeert", async () => {
    const { parseBronnen } = await import("./agentEvents");
    const uri = "doc:23ef75c6-a497-45e4-b464-7e776e3b1f9c:p3";
    const [bron] = parseBronnen([{ label: "werkinstructie, p. 3", uri, brontype: "document", start: 2507, eind: 2766 }]) ?? [];
    expect(bron).toMatchObject({ uri, start: 2507, eind: 2766 });
    expect(documentPlek(bron)).toMatchObject({ start: 2507, eind: 2766, titel: "werkinstructie" });
    const [zonder] = parseBronnen([{ label: "x", uri, start: "2507", eind: null }]) ?? [];
    expect(zonder).not.toHaveProperty("start");
  });
});

describe("de vectoren van bronmodel (packages/bronmodel/vectoren/document-vectoren.json)", () => {
  // Dezelfde vectoren toetsen `bronmodel.extern` in graph-qa; de werkplek leest de vindplaats net zo streng.
  const vectoren = (JSON.parse(readFileSync(resolve(__dirname, "../../packages/bronmodel/vectoren/document-vectoren.json"), "utf-8")) as
    { vectoren: { ref: string; id: string | null; pagina?: number | null; eenheid?: string | null }[] }).vectoren;
  it.each(vectoren.filter((v) => v.id && v.pagina && !v.ref.endsWith(".")))("$ref", (v) => {
    expect(parseDocVindplaats(v.ref)).toEqual({ id: v.id!.split(":")[1], pagina: v.pagina, eenheid: v.eenheid });
  });
  it.each(vectoren.filter((v) => v.id === null && !/[A-F]/.test(v.ref)))("geen vindplaats: $ref", (v) => {
    expect(parseDocVindplaats(v.ref)).toBeNull();
  });
});

describe("tekst en Markdown (4c)", () => {
  it("de toets vooraf laat .txt en .md door, ook zonder type, en de upload stuurt een type dat de api leest", () => {
    expect(toetsBestand({ name: "memo.md", type: "", size: 10 }, null)).toBeNull();
    expect(toetsBestand({ name: "memo.md", type: "application/octet-stream", size: 10 }, null)).toBeNull();
    expect(toetsBestand({ name: "notitie.txt", type: "text/plain", size: 10 }, null)).toBeNull();
    expect(toetsBestand({ name: "memo.docx", type: "", size: 10 }, null)).toBeNull();
    expect(toetsBestand({ name: "memo.docx", type: "application/msword", size: 10 }, null)).toMatch(/Alleen PDF-, Word-, tekst- en Markdown/);
    expect(toetsBestand({ name: "memo.odt", type: "", size: 10 }, null)).toMatch(/Alleen PDF-, Word-, tekst- en Markdown/);
    expect(uploadType({ name: "memo.md", type: "" })).toBe("application/octet-stream");
    expect(uploadType({ name: "memo.pdf", type: "" })).toBe("application/pdf");
    expect(uploadType({ name: "memo.md", type: "text/markdown" })).toBe("text/markdown");
  });
});

describe("delen in een werkgebied (ADR-019, plan fase 5, 5e)", () => {
  it("leest de scope en het werkgebied; een onbekende scope is privé", () => {
    const basis = { id: "d1", status: "klaar", titel: "memo", bestandsnaam: "memo.pdf" };
    const gedeeld = parseDocument({ ...basis, scope: "werkgebied", werkgebied_id: "wg1" })!;
    expect([gedeeld.scope, gedeeld.werkgebied_id, isGedeeld(gedeeld)]).toEqual(["werkgebied", "wg1", true]);
    const prive = parseDocument({ ...basis, scope: "openbaar", werkgebied_id: null })!;
    expect([prive.scope, prive.werkgebied_id, isGedeeld(prive)]).toEqual(["gebruiker", null, false]);
    expect(isGedeeld(undefined)).toBe(false);
  });
});
