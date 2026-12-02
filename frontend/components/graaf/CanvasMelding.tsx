"use client";

// De meldingen midden op het graafcanvas, en de grens om de tekenaar (sigma/WebGL). Apart van `Graaf.tsx`, zodat ze
// zonder de hele graaf te testen zijn (`CanvasMelding.dom.test.ts`).

import { Component, type ReactNode } from "react";

import { NieuweBuildMelding } from "@/components/ui/NieuweBuildMelding";
import { isNieuweBuild } from "@/lib/nieuweBuild";

export const GEEN_WEBGL = "Deze browser kan de graaf niet tekenen. Zoeken, lagen en de details blijven beschikbaar.";
/** Midden in het canvas, in dezelfde kaartvorm als de laadbalk: de bediening erboven blijft vrij. */
export function CanvasMelding({ children, rol = "status" }: { children: ReactNode; rol?: "status" | "alert" }) {
  return <div className="absolute inset-0 flex items-center justify-center p-6">
    <p role={rol} className="max-w-xs rounded-kaart border border-line bg-paper/95 p-4 text-sm text-muted shadow-kaart">{children}</p>
  </div>;
}
/** Lex is bijgewerkt terwijl de graaf openstond: dezelfde plek, de generieke melding. */
export function CanvasNieuweBuild() {
  return <div className="absolute inset-0 flex items-center justify-center p-6">
    <div className="max-w-xs rounded-kaart bg-paper shadow-kaart"><NieuweBuildMelding /></div>
  </div>;
}
/** Kan de tekenaar niet tekenen: meestal geen WebGL, maar na een uitrol kan ook zijn chunk weg zijn (`next/dynamic`). */
export class TekenGrens extends Component<{ children: ReactNode }, { fout: false | "webgl" | "nieuwe-build" }> {
  state: { fout: false | "webgl" | "nieuwe-build" } = { fout: false };
  static getDerivedStateFromError(e: unknown) { return { fout: isNieuweBuild(e) ? "nieuwe-build" as const : "webgl" as const }; }
  render() {
    if (this.state.fout === "nieuwe-build") return <CanvasNieuweBuild />;
    return this.state.fout ? <CanvasMelding>{GEEN_WEBGL}</CanvasMelding> : this.props.children;
  }
}
