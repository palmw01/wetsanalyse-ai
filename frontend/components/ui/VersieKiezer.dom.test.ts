// @vitest-environment happy-dom
//
// De versiekiezer van een artefact: ‹ *Versie n van m* › en *Nu*. Een chip opent zijn eigen versie (de nieuwste als
// *Nu*), een oudere is alleen te lezen, en een versie die niet te lezen is valt terug op *Nu*.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ArtefactVersie } from "@/lib/types";

const api = vi.hoisted(() => ({ haalArtefactVersie: vi.fn(), haalArtefactVersies: vi.fn() }));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), ...api }));

import { VersieKiezer } from "./VersieKiezer";

const versie = (id: string, nr: number): ArtefactVersie => ({
  id, soort: "werkgebied", sleutel: "wg:1", inhoud: { nr }, gemaakt: `2026-11-0${nr}T09:00:00Z`, nr, totaal: 3,
  vorige: null, volgende: null,
});
const V = { v1: versie("v1", 1), v2: versie("v2", 2), v3: versie("v3", 3) };

beforeEach(() => {
  api.haalArtefactVersie.mockReset().mockImplementation(async (id: keyof typeof V) => {
    if (!V[id]) throw { status: 404, detail: "Deze versie bestaat niet meer." };
    return V[id];
  });
  api.haalArtefactVersies.mockReset().mockResolvedValue([V.v1, V.v2, V.v3]);
});
afterEach(() => cleanup());

const plek = () => document.querySelector("[data-versiekiezer]")?.getAttribute("data-versie-plek");

describe("beginnen", () => {
  it("een oudere versie opent op die versie, alleen te lezen", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "v2", onKies }));
    expect(await screen.findByText("Versie 2 van 3")).toBeTruthy();
    expect(onKies).toHaveBeenCalledWith(V.v2);
    expect(screen.getByText(/Je bekijkt de versie van .*; alleen lezen\./)).toBeTruthy();
  });

  it("de nieuwste opent als *Nu*, met wanneer Lex hem maakte", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "v3", onKies }));
    expect(await screen.findByText("Nu")).toBeTruthy();
    expect(onKies).toHaveBeenCalledWith(null);
    expect(document.querySelector("[data-laatste-versie]")!.textContent).toMatch(/laatste versie van Lex: 3 nov/);
    expect((screen.getByLabelText("Volgende versie") as HTMLButtonElement).disabled).toBe(true);
  });

  it("een onleesbare versie zegt het en kiest *Nu*", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "weg", onKies }));
    expect(await screen.findByText("Deze versie bestaat niet meer. Je ziet de huidige stand.")).toBeTruthy();
    expect(onKies).toHaveBeenCalledWith(null);
  });

  it("al gekozen (een tweede kop in hetzelfde paneel): terug op die plek, zonder te melden", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "v3", gekozen: "v1", onKies }));
    expect(await screen.findByText("Versie 1 van 3")).toBeTruthy();
    expect(onKies).not.toHaveBeenCalled();
    cleanup();
    render(h(VersieKiezer, { versie: "v1", gekozen: null, onKies }));
    expect(await screen.findByText("Nu")).toBeTruthy();
    expect(onKies).not.toHaveBeenCalled();
  });

  it("een versie die niet in de lijst staat, komt er achteraan bij", async () => {
    api.haalArtefactVersies.mockResolvedValue([V.v1]);
    render(h(VersieKiezer, { versie: "v2", onKies: vi.fn() }));
    expect(await screen.findByText("Nu")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Vorige versie"));
    expect(await screen.findByText("Versie 2 van 2")).toBeTruthy();
  });
});

describe("bladeren", () => {
  it("‹ en › lopen door de versies, de laatste › gaat naar *Nu*; elke versie wordt één keer gelezen", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "v2", onKies }));
    await screen.findByText("Versie 2 van 3");
    fireEvent.click(screen.getByLabelText("Vorige versie"));
    expect(await screen.findByText("Versie 1 van 3")).toBeTruthy();
    expect((screen.getByLabelText("Vorige versie") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByLabelText("Volgende versie"));
    await waitFor(() => expect(plek()).toBe("2"));
    fireEvent.click(screen.getByLabelText("Volgende versie"));
    await waitFor(() => expect(plek()).toBe("3"));
    fireEvent.click(screen.getByLabelText("Naar de huidige versie"));
    await waitFor(() => expect(plek()).toBe("nu"));
    expect(onKies).toHaveBeenLastCalledWith(null);
    // v2 is bij het openen gelezen en bij het terugkomen uit de cache gehaald.
    expect(api.haalArtefactVersie.mock.calls.filter(([id]) => id === "v2")).toHaveLength(1);
  });

  it("*Ga naar de huidige versie* springt naar *Nu*", async () => {
    const onKies = vi.fn();
    render(h(VersieKiezer, { versie: "v1", onKies }));
    fireEvent.click(await screen.findByText("Ga naar de huidige versie"));
    expect(await screen.findByText("Nu")).toBeTruthy();
    expect(onKies).toHaveBeenLastCalledWith(null);
  });

  it("een versie die onderweg wegvalt, meldt het en blijft staan", async () => {
    render(h(VersieKiezer, { versie: "v3", gekozen: "v3", onKies: vi.fn() }));
    await screen.findByText("Versie 3 van 3");
    api.haalArtefactVersie.mockRejectedValue({ status: 500, detail: "storing" });
    fireEvent.click(screen.getByLabelText("Vorige versie"));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toBe("storing");
    expect(plek()).toBe("3");
  });
});
