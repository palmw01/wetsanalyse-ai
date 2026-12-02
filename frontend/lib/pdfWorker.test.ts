import { describe, expect, it, vi } from "vitest";

import { bewaakWorker } from "./pdfWorker";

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
