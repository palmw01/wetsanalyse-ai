// @vitest-environment happy-dom
//
// Het invoerveld met eigen documenten (ADR-019, fase 3): de chips met hun status en reden, de paperclip, slepen met een
// dropzone, en het akkoord bij het eerste gebruik.
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { createElement as h } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { BijlageChips, Dropzone, PaperclipKnop, UploadAkkoord, useMetAkkoord, useSleepBestanden } from "./DocumentBijlagen";
import type { Bijlage } from "@/lib/useBijlagen";

const pdf = (naam = "notitie.pdf") => new File(["%PDF"], naam, { type: "application/pdf" });

beforeEach(() => localStorage.clear());
afterEach(() => cleanup());

const bijlage = (over: Partial<Bijlage>): Bijlage => ({ sleutel: "s1", naam: "notitie.pdf", grootte: 2048, fase: "uploaden", gekoppeld: false, ...over });

describe("de chips boven het invoerveld", () => {
  it("toont per bestand de status, de reden van een weigering en de melding", () => {
    render(h(BijlageChips, { bijlagen: [
      bijlage({ fase: "controle" }),
      bijlage({ sleutel: "s2", naam: "scan.pdf", fase: "geweigerd", reden: "Dit document heeft geen tekstlaag." }),
    ], onVerwijder: () => {} }));
    expect(screen.getByText("Controleren")).toBeTruthy();
    expect(screen.getByText("Geweigerd")).toBeTruthy();
    expect(screen.getByText("Dit document heeft geen tekstlaag.")).toBeTruthy();
    expect(screen.getByText(/Upload geen documenten met persoonsgegevens/)).toBeTruthy();
  });

  it("een klare opent het document; ✕ haalt hem uit het gesprek", () => {
    const onOpen = vi.fn(), onVerwijder = vi.fn();
    const klaar = bijlage({ fase: "klaar", document: { id: "d1", paginas: 3 } as Bijlage["document"] });
    render(h(BijlageChips, { bijlagen: [klaar], onVerwijder, onOpen }));
    expect(screen.getByText(/3 p\./)).toBeTruthy();
    fireEvent.click(screen.getByTitle("Open het document naast het gesprek"));
    expect(onOpen).toHaveBeenCalledWith(klaar);
    fireEvent.click(screen.getByLabelText("notitie.pdf uit het gesprek verwijderen"));
    expect(onVerwijder).toHaveBeenCalledWith("s1");
  });

  it("zonder bijlagen niets", () => {
    const { container } = render(h(BijlageChips, { bijlagen: [], onVerwijder: () => {} }));
    expect(container.innerHTML).toBe("");
  });
});

describe("de paperclip en slepen", () => {
  it("de paperclip geeft de gekozen bestanden door, meer tegelijk", () => {
    const onBestanden = vi.fn();
    const { container } = render(h(PaperclipKnop, { onBestanden }));
    const veld = container.querySelector<HTMLInputElement>("[data-bestandsveld]")!;
    expect(veld.multiple).toBe(true);
    expect(veld.accept).toContain("application/pdf");
    expect(veld.accept).toContain(".docx");
    expect(veld.accept).toContain(".md");
    // Niet meer alleen PDF (review 3 dec 2026): de paperclip noemt elke soort die Lex leest.
    expect(container.querySelector("[data-paperclip]")!.getAttribute("title")).toBe(
      "Document toevoegen (PDF, Word, tekst of Markdown)");
    Object.defineProperty(veld, "files", { value: [pdf("a.pdf"), pdf("b.pdf")], configurable: true });
    fireEvent.change(veld);
    expect(onBestanden).toHaveBeenCalledWith([expect.objectContaining({ name: "a.pdf" }), expect.objectContaining({ name: "b.pdf" })]);
  });

  it("slepen met bestanden zet de dropzone aan; loslaten geeft ze door", () => {
    const onBestanden = vi.fn();
    const { result } = renderHook(() => useSleepBestanden(onBestanden, true));
    const met = { dataTransfer: { types: ["Files"], files: [pdf()], dropEffect: "" }, preventDefault: vi.fn() } as unknown as React.DragEvent;
    act(() => result.current.handlers.onDragEnter(met));
    act(() => result.current.handlers.onDragEnter(met));
    act(() => result.current.handlers.onDragOver(met));
    expect(result.current.slepen).toBe(true);
    act(() => result.current.handlers.onDragLeave(met));
    expect(result.current.slepen).toBe(true);
    act(() => result.current.handlers.onDragLeave(met));
    expect(result.current.slepen).toBe(false);
    act(() => result.current.handlers.onDragEnter(met));
    act(() => result.current.handlers.onDrop(met));
    expect(result.current.slepen).toBe(false);
    expect(onBestanden).toHaveBeenCalledWith([expect.objectContaining({ name: "notitie.pdf" })]);
  });

  it("tekst slepen of zonder de proefvlag doet niets", () => {
    const onBestanden = vi.fn();
    const tekst = { dataTransfer: { types: ["text/plain"], files: [] }, preventDefault: vi.fn() } as unknown as React.DragEvent;
    const uit = renderHook(() => useSleepBestanden(onBestanden, false));
    const met = { dataTransfer: { types: ["Files"], files: [pdf()] }, preventDefault: vi.fn() } as unknown as React.DragEvent;
    act(() => uit.result.current.handlers.onDragEnter(met));
    act(() => uit.result.current.handlers.onDrop(met));
    const aan = renderHook(() => useSleepBestanden(onBestanden, true));
    act(() => aan.result.current.handlers.onDragEnter(tekst));
    act(() => aan.result.current.handlers.onDrop(tekst));
    expect(uit.result.current.slepen || aan.result.current.slepen).toBe(false);
    expect(onBestanden).not.toHaveBeenCalled();
  });

  it("de dropzone zegt wat er kan", () => {
    render(h(Dropzone, { maxMb: 20 }));
    expect(screen.getByText("Laat los om aan het gesprek toe te voegen")).toBeTruthy();
    expect(screen.getByText(/tot 20 MB/)).toBeTruthy();
    expect(screen.getByText(/PDF, Word, tekst of Markdown/)).toBeTruthy();
  });
});

describe("het akkoord bij het eerste gebruik (D8)", () => {
  it("de bestanden wachten tot het vinkje; daarna niet meer", () => {
    const voegToe = vi.fn();
    const { result } = renderHook(() => useMetAkkoord(voegToe));
    act(() => result.current.kies([pdf()]));
    expect(voegToe).not.toHaveBeenCalled();
    expect(result.current.wacht).toHaveLength(1);
    act(() => result.current.akkoord());
    expect(voegToe).toHaveBeenCalledTimes(1);
    expect(result.current.wacht).toBeNull();
    act(() => result.current.kies([pdf()]));
    expect(voegToe).toHaveBeenCalledTimes(2);
  });

  it("annuleren laat de bestanden vallen", () => {
    const voegToe = vi.fn();
    const { result } = renderHook(() => useMetAkkoord(voegToe));
    act(() => result.current.kies([pdf()]));
    act(() => result.current.annuleer());
    expect(result.current.wacht).toBeNull();
    expect(voegToe).not.toHaveBeenCalled();
  });

  it("de knop gaat pas aan met het vinkje", () => {
    const onAkkoord = vi.fn();
    render(h(UploadAkkoord, { aantal: 2, onAkkoord, onAnnuleer: () => {} }));
    const knop = screen.getByText("2 documenten toevoegen") as HTMLButtonElement;
    expect(knop.disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(knop);
    expect(onAkkoord).toHaveBeenCalled();
  });
});

describe("delen in een werkgebied (ADR-019, plan fase 5, 5e)", () => {
  it("in een gesprek in een werkgebied wacht elke upload op de keuze privé of het werkgebied", () => {
    localStorage.setItem("wa_documenten_akkoord", "1");
    const voegToe = vi.fn();
    const { result } = renderHook(() => useMetAkkoord(voegToe, "wg1"));
    expect(result.current.vraagAkkoord).toBe(false);
    act(() => result.current.kies([pdf()]));
    expect(voegToe).not.toHaveBeenCalled();
    act(() => result.current.akkoord(true));
    expect(voegToe).toHaveBeenCalledWith([expect.any(File)], "wg1");
    act(() => result.current.kies([pdf()]));
    act(() => result.current.akkoord(false));
    expect(voegToe).toHaveBeenLastCalledWith([expect.any(File)], undefined);
  });

  it("de keuze zegt bij delen dat iedere gebruiker het leest, en geeft de keuze door", () => {
    const onAkkoord = vi.fn();
    const { container } = render(h(UploadAkkoord, { aantal: 1, onAkkoord, onAnnuleer: () => {}, vraagAkkoord: false, werkgebied: true }));
    expect(container.querySelector("[data-delen-melding]")).toBeNull();
    fireEvent.click(container.querySelector("[data-keuze-werkgebied]")!);
    expect(container.querySelector("[data-delen-melding]")!.textContent).toBe("Iedere gebruiker van Lex kan dit document lezen.");
    fireEvent.click(screen.getByText("1 document delen"));
    expect(onAkkoord).toHaveBeenCalledWith(true);
    fireEvent.click(container.querySelector("[data-keuze-prive]")!);
    fireEvent.click(screen.getByText("1 document toevoegen"));
    expect(onAkkoord).toHaveBeenLastCalledWith(false);
  });

  it("op de tab van het werkgebied valt er niets te kiezen: het wordt gedeeld, met de melding", () => {
    const onAkkoord = vi.fn();
    const { container } = render(h(UploadAkkoord, { aantal: 1, onAkkoord, onAnnuleer: () => {}, werkgebied: "altijd" }));
    expect(container.querySelector("[data-upload-keuze]")).toBeNull();
    expect(container.querySelector("[data-delen-melding]")).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByText("1 document delen"));
    expect(onAkkoord).toHaveBeenCalledWith(true);
  });

  it("een gedeelde bijlage draagt het label gedeeld", () => {
    const gedeeld = bijlage({ fase: "klaar", document: { id: "d1", scope: "werkgebied" } as Bijlage["document"] });
    const { container } = render(h(BijlageChips, { bijlagen: [gedeeld], onVerwijder: () => {} }));
    expect(container.querySelector("[data-bijlage-gedeeld]")!.textContent).toBe("gedeeld");
  });
});
