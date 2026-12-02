import { describe, expect, it, vi } from "vitest";

import { bewaakWorker, koppelPdfWorker, standNaFout } from "./pdfWorker";

describe("bewaakWorker", () => {
  it("faalt met de fout van de worker en ruimt hem één keer op", async () => {
    const w = new EventTarget();
    const opKapot = vi.fn();
    const kapot = bewaakWorker(w, opKapot);
    const fout = new Event("error");
    w.dispatchEvent(fout);
    w.dispatchEvent(new Event("error"));
    await expect(kapot).rejects.toBe(fout);
    expect(opKapot).toHaveBeenCalledTimes(1);
  });

  it("zolang de worker leeft, blijft hij open", async () => {
    const opKapot = vi.fn();
    const uitkomst = await Promise.race([bewaakWorker(new EventTarget(), opKapot), Promise.resolve("open")]);
    expect(uitkomst).toBe("open");
    expect(opKapot).not.toHaveBeenCalled();
  });
});

describe("koppelPdfWorker", () => {
  const nepWorker = () => new EventTarget() as unknown as Worker;

  it("zet de worker in de opties en haalt hem eruit als hij faalt", async () => {
    const opties: { workerPort: Worker | null } = { workerPort: null };
    const w = nepWorker();
    const opWeg = vi.fn();
    const kapot = koppelPdfWorker(opties, () => w, opWeg);
    expect(opties.workerPort).toBe(w);
    (w as unknown as EventTarget).dispatchEvent(new Event("error"));
    await expect(kapot).rejects.toBeInstanceOf(Event);
    expect(opties.workerPort).toBeNull();
    expect(opWeg).toHaveBeenCalledTimes(1);
  });

  it("een nieuwere worker in de opties blijft staan", async () => {
    const opties: { workerPort: Worker | null } = { workerPort: null };
    const oud = nepWorker();
    const kapot = koppelPdfWorker(opties, () => oud, () => {});
    const nieuw = nepWorker();
    opties.workerPort = nieuw;
    (oud as unknown as EventTarget).dispatchEvent(new Event("error"));
    await expect(kapot).rejects.toBeInstanceOf(Event);
    expect(opties.workerPort).toBe(nieuw);
  });
});

describe("standNaFout", () => {
  const antwoord = (build: string) => vi.fn(async () => Response.json({ build }));

  it("na een uitrol: nieuwe-build, anders de gewone fout", async () => {
    expect(await standNaFout(new Event("error"), { eigen: "oud", haal: antwoord("nieuw") })).toBe("nieuwe-build");
    expect(await standNaFout(new Error("kapotte pdf"), { eigen: "oud", haal: antwoord("oud") })).toBe("fout");
  });
});
