// @vitest-environment happy-dom
//
// `/documenten` (ADR-019): een rij van de documentenlijst opent het document als tab naast het gesprek; een rij van een
// andere lijst niet.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LijstPaneel } from "./LijstPaneel";
import { parseLijst } from "@/lib/lijst";

afterEach(() => cleanup());

const documenten = parseLijst({
  soort: "documenten", titel: "Documenten bij dit gesprek", eenheid: ["document", "documenten"],
  bron: "je eigen documenten bij dit gesprek (geen wettekst)", peildatum: "2026-12-03",
  kenmerken: [{ sleutel: "soort", label: "Soort" }, { sleutel: "omvang", label: "Omvang" }],
  rijen: [{ id: "d1", titel: "Werkinstructie", sub: "werkinstructie.pdf", waarden: { soort: "PDF", omvang: "3 pagina's" },
    label: { toon: "groen", tekst: "klaar" }, doel: { soort: "document", id: "d1" } }],
  toelichting: "Een eigen document is geen wettekst.",
})!;

describe("de documentenlijst", () => {
  it("een rij opent het document naast het gesprek", () => {
    const onOpenDocument = vi.fn();
    render(h(LijstPaneel, { lijst: documenten, onOpenDocument }));
    expect(screen.getByText("klaar")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Open Werkinstructie"));
    expect(onOpenDocument).toHaveBeenCalledWith("d1", "Werkinstructie");
  });

  it("zonder opener (buiten de werkplek) is de rij alleen om te lezen", () => {
    render(h(LijstPaneel, { lijst: documenten }));
    expect(screen.queryByLabelText("Open Werkinstructie")).toBeNull();
    expect(screen.getByText("Werkinstructie")).toBeTruthy();
  });
});
