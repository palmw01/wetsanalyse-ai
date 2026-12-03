// @vitest-environment happy-dom
//
// De hook van `useBeeld`: de wijzers van een tekening die je verschuift en zoomt. De rekenkern (`zoomRond`, `knijp`) heeft
// zijn eigen test; hier gaat het om de lijm: slepen verschuift, een klik zonder slepen blijft een klik, na slepen niet,
// het wiel zoomt rond de cursor, twee vingers knijpen, en een nieuwe tekening staat weer helemaal in beeld.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement as h, useEffect, useRef } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useBeeld, type Beeld } from "./useBeeld";

const ALLES: Beeld = { x: 0, y: 0, b: 400, h: 200 };

/** De hook van de laatste render, voor de knoppen (`zoom`, `pasIn`); na elke render bijgewerkt. */
const greep: { hook?: ReturnType<typeof useBeeld> } = {};
function Tekening({ tekening = ALLES, start, onKlik }: { tekening?: Beeld; start?: Beeld; onKlik: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const hook = useBeeld(tekening, ref, start);
  useEffect(() => { greep.hook = hook; });
  const { x, y, b, h: hg } = hook.beeld;
  // createElement met `ref` in de props is wat JSX ook doet; de regel ziet hier een functieaanroep met een ref.
  // eslint-disable-next-line react-hooks/refs
  return h("div", { ref, "data-testid": "vlak", "data-viewbox": `${x} ${y} ${b} ${hg}`, "data-sleept": String(hook.sleept), ...hook.handlers },
    h("button", { type: "button", onClick: onKlik }, "knoop"));
}

/** Een vak van 400 × 200 pixels: één pixel is één eenheid van de tekening. */
function teken(props: Partial<Parameters<typeof Tekening>[0]> = {}) {
  const onKlik = vi.fn();
  const r = render(h(Tekening, { onKlik, ...props }));
  const vlak = screen.getByTestId("vlak");
  vlak.getBoundingClientRect = () => ({ left: 0, top: 0, width: 400, height: 200, right: 400, bottom: 200, x: 0, y: 0, toJSON: () => ({}) });
  return { ...r, vlak, onKlik };
}
const viewbox = () => screen.getByTestId("vlak").getAttribute("data-viewbox")!.split(" ").map(Number);
const wijzer = (pointerId: number, clientX: number, clientY: number, pointerType = "touch") =>
  ({ pointerId, clientX, clientY, pointerType, button: 0 });

afterEach(() => cleanup());

describe("slepen en klikken", () => {
  it("slepen verschuift het beeld en de klik daarna kiest niets", () => {
    const { vlak, onKlik } = teken();
    fireEvent.pointerDown(vlak, wijzer(1, 100, 100, "mouse"));
    fireEvent.pointerMove(vlak, wijzer(1, 101, 101, "mouse"));
    expect(viewbox()).toEqual([0, 0, 400, 200]);
    fireEvent.pointerMove(vlak, wijzer(1, 130, 110, "mouse"));
    expect(viewbox()).toEqual([-30, -10, 400, 200]);
    expect(vlak.getAttribute("data-sleept")).toBe("true");
    fireEvent.pointerUp(vlak, wijzer(1, 130, 110, "mouse"));
    expect(vlak.getAttribute("data-sleept")).toBe("false");
    fireEvent.click(screen.getByText("knoop"));
    expect(onKlik).not.toHaveBeenCalled();
    // De volgende klik is weer een klik.
    fireEvent.click(screen.getByText("knoop"));
    expect(onKlik).toHaveBeenCalledTimes(1);
  });

  it("een klik zonder slepen blijft een klik; een rechtermuisknop doet niets", () => {
    const { vlak, onKlik } = teken();
    fireEvent.pointerDown(vlak, { ...wijzer(1, 50, 50, "mouse"), button: 2 });
    fireEvent.pointerMove(vlak, wijzer(1, 90, 90, "mouse"));
    expect(viewbox()).toEqual([0, 0, 400, 200]);
    fireEvent.pointerDown(vlak, wijzer(1, 50, 50, "mouse"));
    fireEvent.pointerUp(vlak, wijzer(1, 50, 50, "mouse"));
    fireEvent.click(screen.getByText("knoop"));
    expect(onKlik).toHaveBeenCalledTimes(1);
    // Een losse pointerUp van een onbekende wijzer verandert niets.
    fireEvent.pointerUp(vlak, wijzer(9, 0, 0));
    fireEvent.pointerMove(vlak, wijzer(9, 10, 10));
    expect(viewbox()).toEqual([0, 0, 400, 200]);
  });
});

describe("zoomen", () => {
  it("het wiel zoomt rond de cursor; *Alles in beeld* gaat terug", () => {
    const { vlak } = teken();
    const wiel = new WheelEvent("wheel", { deltaY: -500, bubbles: true, cancelable: true });
    Object.defineProperties(wiel, { clientX: { value: 100 }, clientY: { value: 50 } });
    act(() => { vlak.dispatchEvent(wiel); });
    // Het wiel scrolt de pagina niet mee.
    expect(wiel.defaultPrevented).toBe(true);
    const [x, y, b, hg] = viewbox();
    expect(b).toBeLessThan(400);
    // Het punt onder de cursor (100, 50) blijft op zijn plek.
    expect(x + (100 / 400) * b).toBeCloseTo(100);
    expect(y + (50 / 200) * hg).toBeCloseTo(50);
    act(() => greep.hook!.pasIn());
    expect(viewbox()).toEqual([0, 0, 400, 200]);
  });

  it("de knoppen zoomen rond het midden, begrensd", () => {
    teken();
    act(() => greep.hook!.zoom(0.5));
    expect(viewbox()).toEqual([100, 50, 200, 100]);
    act(() => { for (let i = 0; i < 10; i++) greep.hook!.zoom(0.5); });
    expect(viewbox()[2]).toBeCloseTo(400 / 6);
    act(() => { for (let i = 0; i < 10; i++) greep.hook!.zoom(2); });
    expect(viewbox()[2]).toBeCloseTo(480);
  });

  it("twee vingers knijpen en verschuiven tegelijk, daarna sleept de vinger die blijft", () => {
    const { vlak, onKlik } = teken();
    fireEvent.pointerDown(vlak, wijzer(1, 100, 100));
    fireEvent.pointerDown(vlak, wijzer(2, 200, 100));
    expect(vlak.getAttribute("data-sleept")).toBe("true");
    // Vingers twee keer zo ver uit elkaar: inzoomen met factor 2.
    fireEvent.pointerMove(vlak, wijzer(2, 300, 100));
    expect(viewbox()[2]).toBeCloseTo(200);
    fireEvent.pointerUp(vlak, wijzer(2, 300, 100));
    const voor = viewbox();
    fireEvent.pointerMove(vlak, wijzer(1, 120, 100));
    expect(viewbox()[0]).toBeCloseTo(voor[0] - 20 / 2);
    fireEvent.pointerCancel(vlak, wijzer(1, 120, 100));
    fireEvent.click(screen.getByText("knoop"));
    expect(onKlik).not.toHaveBeenCalled();
  });
});

describe("de tekening", () => {
  it("een nieuwe tekening staat weer helemaal in beeld; een begin geldt ook voor *terug*", () => {
    const start: Beeld = { x: 0, y: 0, b: 100, h: 50 };
    const { rerender, onKlik } = teken({ start });
    expect(viewbox()).toEqual([0, 0, 100, 50]);
    act(() => greep.hook!.zoom(2));
    act(() => greep.hook!.pasIn());
    expect(viewbox()).toEqual([0, 0, 100, 50]);
    rerender(h(Tekening, { onKlik, tekening: { x: 0, y: 0, b: 800, h: 400 } }));
    expect(viewbox()).toEqual([0, 0, 800, 400]);
  });
});
