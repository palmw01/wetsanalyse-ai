// @vitest-environment happy-dom
//
// Het zijpaneel naast het gesprek: één stand (normaal, vergroot, ingeklapt) die de inhoud via `PaneelContext` bedient,
// per browser bewaard; Escape verkleint eerst; iets nieuws openen klapt uit; de scheiding zet de breedte.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement as h, useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PaneelKnop, actieVan, usePaneel } from "./Paneel";
import { Zijpaneel } from "./Zijpaneel";
import { OPSLAG_WEERGAVE, knoppenVoor } from "@/lib/paneelBediening";
import { OPSLAG_BREEDTE } from "@/lib/zijpaneel";

/** Een kop zoals `PaneelKop`: de knoppen van de plek, uit de context. */
function Kop() {
  const p = usePaneel();
  return h("div", { "data-plek": p.plek }, knoppenVoor(p.plek, { kanSluiten: !!p.sluiten })
    .map((k) => h(PaneelKnop, { key: k, handeling: k, onClick: actieVan(k, p) })));
}

const stand = () => document.querySelector("[data-zijpaneel]")!.getAttribute("data-zijpaneel");
const paneel = (props: Partial<Parameters<typeof Zijpaneel>[0]> = {}) =>
  h(Zijpaneel, { sleutel: "a", omgeving: { sluiten: props.omgeving?.sluiten, gesprekId: "g1" }, ...props, children: h(Kop) });

beforeEach(() => localStorage.clear());
afterEach(() => cleanup());

describe("de stand", () => {
  it("vergroten, verkleinen, inklappen en uitklappen, en bewaard per browser", () => {
    render(paneel());
    expect(stand()).toBe("open");
    fireEvent.click(screen.getByLabelText("Vergroten"));
    expect(stand()).toBe("vergroot");
    expect(JSON.parse(localStorage.getItem(OPSLAG_WEERGAVE)!)).toBe("vergroot");
    fireEvent.click(screen.getByLabelText("Verkleinen"));
    expect(stand()).toBe("open");
    // Normaal bewaart niets.
    expect(localStorage.getItem(OPSLAG_WEERGAVE)).toBeNull();
    fireEvent.click(screen.getByLabelText("Paneel inklappen"));
    expect(stand()).toBe("ingeklapt");
    // Ingeklapt draagt de strook de knoppen; de inhoud blijft gemount (verborgen).
    expect(document.querySelector("[data-plek]")).toBeTruthy();
    fireEvent.click(screen.getAllByLabelText("Paneel uitklappen")[0]);
    expect(stand()).toBe("open");
  });

  it("sluiten zit in de omgeving van de werkplek", () => {
    const sluiten = vi.fn();
    render(paneel({ omgeving: { sluiten, gesprekId: "g1" } }));
    fireEvent.click(screen.getByLabelText("Sluiten"));
    expect(sluiten).toHaveBeenCalled();
  });

  it("Escape verkleint een vergroot paneel eerst, behalve als de inhoud hem claimt", () => {
    const greep: { claim?: (ja: boolean) => void } = {};
    function Claimer() {
      const { claimEscape } = usePaneel();
      useEffect(() => { greep.claim = claimEscape; });
      return null;
    }
    render(h(Zijpaneel, { sleutel: "a", omgeving: { gesprekId: "g1" }, children: [h(Kop, { key: "kop" }), h(Claimer, { key: "claimer" })] }));
    fireEvent.click(screen.getByLabelText("Vergroten"));
    act(() => greep.claim!(true));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(stand()).toBe("vergroot");
    act(() => greep.claim!(false));
    fireEvent.keyDown(document, { key: "Enter" });
    expect(stand()).toBe("vergroot");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(stand()).toBe("open");
  });

  it("iets anders openen klapt uit; het inklapsignaal klapt in", () => {
    const { rerender } = render(paneel({ inklapSignaal: 0 }));
    rerender(paneel({ inklapSignaal: 1 }));
    expect(stand()).toBe("ingeklapt");
    rerender(paneel({ inklapSignaal: 1, sleutel: "b" }));
    expect(stand()).toBe("open");
  });

  it("een herstelde inhoud neemt de bewaarde stand over; een klik niet", () => {
    localStorage.setItem(OPSLAG_WEERGAVE, JSON.stringify("ingeklapt"));
    render(paneel({ hersteld: true }));
    expect(stand()).toBe("ingeklapt");
    cleanup();
    render(paneel());
    expect(stand()).toBe("open");
  });

  it("vast (de rondleiding): geen bediening en niets bewaard", () => {
    render(paneel({ vast: true }));
    expect(document.querySelector("[data-plek]")!.getAttribute("data-plek")).toBe("rondleiding");
    expect(screen.queryByLabelText("Vergroten")).toBeNull();
    fireEvent.keyDown(screen.getByRole("separator"), { key: "ArrowLeft" });
    expect(localStorage.getItem(OPSLAG_BREEDTE)).toBeNull();
  });
});

describe("de breedte", () => {
  it("de pijltjes op de scheiding zetten en bewaren hem, dubbelklik zet de standaard terug", () => {
    render(paneel());
    const scheiding = screen.getByRole("separator", { name: "Breedte van het paneel" });
    fireEvent.keyDown(scheiding, { key: "ArrowLeft" });
    const breedte = JSON.parse(localStorage.getItem(OPSLAG_BREEDTE)!);
    expect(breedte).toBeGreaterThanOrEqual(320);
    expect((document.querySelector("[data-zijpaneel]") as HTMLElement).style.width).toBe(`${breedte}px`);
    fireEvent.keyDown(scheiding, { key: "a" });
    fireEvent.doubleClick(scheiding);
    expect(localStorage.getItem(OPSLAG_BREEDTE)).toBeNull();
    expect((document.querySelector("[data-zijpaneel]") as HTMLElement).style.width).toBe("");
  });

  it("de bewaarde breedte geldt na het mounten", () => {
    localStorage.setItem(OPSLAG_BREEDTE, "400");
    render(paneel());
    expect((document.querySelector("[data-zijpaneel]") as HTMLElement).style.width).toBe("400px");
  });

  it("de tabrij staat er alleen als hij meekomt", () => {
    render(paneel({ tabs: h("span", null, "tabje") }));
    expect(document.querySelector("[data-paneel-tabs]")!.textContent).toBe("tabje");
  });
});
