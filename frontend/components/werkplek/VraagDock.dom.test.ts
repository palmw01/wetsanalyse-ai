// @vitest-environment happy-dom
//
// De open vraag van Lex onderaan de werkplek (activiteit 1): opties selecteren zonder in te sturen, "Weet ik (nog) niet"
// sluit de rest uit, het eigen antwoord, bladeren met ‹ ›, wegklikken, en de samenvatting met *Werkgebied aanmaken* of,
// bij het aanvullen, toen → nu met *Opslaan*.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ONBEKEND, parseVraagkaart, type Vraagkaart } from "@/lib/vraagkaart";
import { VraagDock } from "./VraagDock";

const RUW = {
  intake_id: "ik1", soort: "vraag", stap: "regelingen", nr: 3, totaal: 9, terug: true,
  vraag: "Welke regeling(en) horen erbij?", toelichting: "Kies er een of meer.",
  opties: [
    { label: "Wet inkomstenbelasting 2001", waarde: "BWBR0011353", bron: { bwb_id: "BWBR0011353" }, omschrijving: "wet · 2 delen" },
    { label: "Invorderingswet 1990", waarde: "BWBR0004770", bron: { bwb_id: "BWBR0004770" } },
    { label: "Weet ik (nog) niet", waarde: ONBEKEND, bron: {} },
  ],
  meerkeuze: true, vrije_tekst: true, overslaanbaar: true, vooringevuld: [],
};
const kaart = (over: Record<string, unknown> = {}) => parseVraagkaart({ ...RUW, ...over }) as Vraagkaart;
const dock = (k: Vraagkaart, extra: { uitgeschakeld?: boolean } = {}) => {
  const onActie = vi.fn(), onSluit = vi.fn();
  render(h(VraagDock, { kaart: k, uitgeschakeld: false, onActie, onSluit, ...extra }));
  return { onActie, onSluit };
};

afterEach(() => cleanup());

const opties = () => within(screen.getByRole("listbox")).getAllByRole("option");

describe("een meerkeuzevraag", () => {
  it("een klik selecteert alleen; *Volgende* stuurt de keuzes in", () => {
    const { onActie } = dock(kaart());
    expect(screen.getByText("3 van 9")).toBeTruthy();
    expect(screen.getByText("Kies er een of meer.")).toBeTruthy();
    expect(screen.getByText("wet · 2 delen")).toBeTruthy();
    expect((screen.getByText("Volgende").closest("button") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(opties()[0]);
    fireEvent.click(opties()[1]);
    expect(onActie).not.toHaveBeenCalled();
    fireEvent.click(opties()[1]);
    fireEvent.click(screen.getByText("Volgende"));
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ actie: "antwoord", stap: "regelingen", keuzes: ["BWBR0011353"] }));
  });

  it("*Weet ik (nog) niet* sluit de andere keuzes uit, en andersom", () => {
    dock(kaart({ vooringevuld: ["BWBR0011353"] }));
    expect(opties()[0].getAttribute("aria-selected")).toBe("true");
    fireEvent.click(opties()[2]);
    expect(opties().map((o) => o.getAttribute("aria-selected"))).toEqual(["false", "false", "true"]);
    fireEvent.click(opties()[1]);
    expect(opties().map((o) => o.getAttribute("aria-selected"))).toEqual(["false", "true", "false"]);
  });

  it("een zoekterm zonder keuze maakt van de hoofdknop *Zoek*; Enter in het veld stuurt in", () => {
    const { onActie } = dock(kaart());
    const veld = screen.getByPlaceholderText("Zoek een regeling op naam of onderwerp…");
    fireEvent.change(veld, { target: { value: "toeslagen" } });
    expect(screen.getByText("Zoek")).toBeTruthy();
    fireEvent.keyDown(veld, { key: "Enter", shiftKey: true });
    expect(onActie).not.toHaveBeenCalled();
    fireEvent.keyDown(veld, { key: "Enter" });
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ tekst: "toeslagen", keuzes: [] }));
  });

  it("met het toetsenbord: pijlen verplaatsen, spatie selecteert, Enter stuurt in", () => {
    const { onActie } = dock(kaart());
    const lijst = screen.getByRole("listbox");
    expect(document.activeElement).toBe(lijst);
    fireEvent.keyDown(lijst, { key: "ArrowDown" });
    fireEvent.keyDown(lijst, { key: "ArrowDown" });
    fireEvent.keyDown(lijst, { key: "ArrowDown" });
    fireEvent.keyDown(lijst, { key: "ArrowUp" });
    expect(lijst.getAttribute("aria-activedescendant")).toBe(opties()[1].id);
    // Zonder keuze stuurt Enter de optie onder de cursor in.
    fireEvent.keyDown(lijst, { key: "Enter" });
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ keuzes: ["BWBR0004770"] }));
    fireEvent.keyDown(lijst, { key: " " });
    fireEvent.keyDown(lijst, { key: "ArrowUp" });
    fireEvent.keyDown(lijst, { key: " " });
    fireEvent.keyDown(lijst, { key: "Enter" });
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ keuzes: ["BWBR0004770", "BWBR0011353"] }));
  });
});

describe("één keuze", () => {
  it("een tweede optie vervangt de eerste; een eigen antwoord vervangt een gekozen optie", () => {
    const { onActie } = dock(kaart({ stap: "gebeurtenis", meerkeuze: false, opties: RUW.opties.slice(0, 2), vooringevuld: [] }));
    fireEvent.click(opties()[0]);
    fireEvent.click(opties()[1]);
    expect(opties().map((o) => o.getAttribute("aria-selected"))).toEqual(["false", "true"]);
    fireEvent.click(opties()[1]);
    expect(opties()[1].getAttribute("aria-selected")).toBe("false");
    fireEvent.click(opties()[0]);
    fireEvent.change(screen.getByPlaceholderText("Typ je antwoord…"), { target: { value: "Een eigen gebeurtenis" } });
    expect(opties()[0].getAttribute("aria-selected")).toBe("false");
    // De gebeurtenis is de laatste vraag: *Verzend*.
    fireEvent.click(screen.getByText("Verzend"));
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ keuzes: [], tekst: "Een eigen gebeurtenis" }));
  });
});

describe("de kop en de knoppen", () => {
  it("‹ gaat naar de vorige stap, › alleen na beantwoorden, ✕ klapt weg, en stoppen en overslaan", () => {
    const { onActie, onSluit } = dock(kaart({ beantwoord: true, vooringevuld: ["BWBR0004770"] }));
    fireEvent.click(screen.getByLabelText("Vorige vraag"));
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ actie: "wijzig", naar: "buiten" }));
    fireEvent.click(screen.getByLabelText("Volgende vraag"));
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ actie: "antwoord", keuzes: ["BWBR0004770"] }));
    fireEvent.click(screen.getByText("Sla over"));
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ actie: "overslaan" }));
    fireEvent.click(screen.getByText("Stop met samenstellen"));
    expect(onActie).toHaveBeenLastCalledWith(expect.objectContaining({ actie: "afbreken" }));
    fireEvent.click(screen.getByLabelText("Vraag sluiten"));
    expect(onSluit).toHaveBeenCalled();
  });

  it("zonder budget is alles leesbaar en niets te bedienen", () => {
    const { onActie } = dock(kaart({ beantwoord: true, vooringevuld: ["BWBR0004770"] }), { uitgeschakeld: true });
    fireEvent.click(opties()[0]);
    fireEvent.keyDown(screen.getByRole("listbox"), { key: "Enter" });
    expect(opties()[0].getAttribute("aria-selected")).toBe("false");
    expect((screen.getByLabelText("Vorige vraag") as HTMLButtonElement).disabled).toBe(true);
    expect(onActie).not.toHaveBeenCalled();
  });
});

describe("meer eigen antwoorden", () => {
  it("elke regel is één deelvraag; *Volgende* stuurt ze allemaal", () => {
    const { onActie } = dock(kaart({ stap: "deelvragen", opties: [], meerkeuze: false, meer_tekst: true, vooringevuld: ["Wie betaalt?"] }));
    expect(screen.getByDisplayValue("Wie betaalt?")).toBeTruthy();
    fireEvent.click(screen.getByText("Volgende"));
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ teksten: ["Wie betaalt?"] }));
  });
});

describe("de samenvatting", () => {
  const samenvatting = {
    naam: "Box 3", aanleiding: "Wetswijziging.", context: "", doel: "Webservices.", analysevraag: "Wie betaalt?",
    praktijkvoorbeeld: "", deelvragen: ["Wat telt mee?"], afbakening: "Alleen box 3.", regelingen: ["Wet IB 2001"],
    gebeurtenis: "", bronnen: ["Afd. 5.1"],
  };

  it("toont het hele dossier en maakt het werkgebied aan", () => {
    const { onActie } = dock(kaart({ soort: "samenvatting", stap: "samenvatting", samenvatting }));
    expect(screen.getByText("Samenvatting")).toBeTruthy();
    expect(screen.getByText("Box 3")).toBeTruthy();
    expect(screen.getByText("Wat telt mee?")).toBeTruthy();
    expect(screen.getByText("Wet IB 2001")).toBeTruthy();
    expect(screen.getByText("nog te bepalen")).toBeTruthy();
    expect(screen.getByText("Afd. 5.1")).toBeTruthy();
    expect(screen.getAllByText("geen")).toHaveLength(2);
    fireEvent.click(screen.getByText("Werkgebied aanmaken"));
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ actie: "aanmaken" }));
  });

  it("een lege samenvatting zegt per veld *geen* of *nog te bepalen*", () => {
    dock(kaart({ soort: "samenvatting", stap: "samenvatting", samenvatting: { naam: "Leeg" } }));
    expect(screen.getAllByText("geen").length).toBeGreaterThanOrEqual(6);
    expect(screen.getAllByText("nog te bepalen")).toHaveLength(2);
  });

  it("bij het aanvullen toen → nu en *Opslaan*; zonder wijziging geen knop", () => {
    const wijziging = { veld: "praktijkvoorbeeld", label: "Praktijkvoorbeeld", toen: "", nu: "Een spaarder." };
    const { onActie } = dock(kaart({ modus: "aanvullen", soort: "samenvatting", stap: "samenvatting",
      samenvatting: { wijzigingen: [wijziging, { veld: "doel", label: "Doel", toen: "Oud doel", nu: "Nieuw doel" }] } }));
    expect(screen.getByText("(leeg)")).toBeTruthy();
    expect(screen.getByText("Oud doel").tagName).toBe("DEL");
    fireEvent.click(screen.getByText("Opslaan"));
    expect(onActie).toHaveBeenCalledWith(expect.objectContaining({ actie: "opslaan" }));
    expect(screen.getByText("Stop met aanvullen")).toBeTruthy();
    cleanup();
    dock(kaart({ modus: "aanvullen", soort: "samenvatting", stap: "samenvatting", samenvatting: { wijzigingen: [] } }));
    expect(screen.queryByText("Opslaan")).toBeNull();
  });
});
