"use client";

// Fouten die geen error boundary bereiken: uit een event-handler, een timer of een belofte zonder
// `catch`. Zonder deze luisteraars staan ze alleen in de console van de gebruiker.
//
// Is zo'n fout een stuk code dat niet meer te laden is omdat Lex intussen is bijgewerkt (een `import()` of chunk van
// de vorige build, `lib/nieuweBuild.ts`), dan staat er bovenaan de pagina "Lex is bijgewerkt" met *Herladen*.

import { useEffect, useState } from "react";

import { NieuweBuildMelding } from "@/components/ui/NieuweBuildMelding";
import { herkenNieuweBuild, isNieuweBuild, NieuweBuildFout } from "@/lib/nieuweBuild";
import { meldBrowserfout } from "@/lib/uiSpoor";

export function BrowserFouten() {
  const [nieuweBuild, setNieuweBuild] = useState(false);
  useEffect(() => {
    const misschienNieuw = (fout: unknown) => {
      if (!isNieuweBuild(fout)) return;
      void herkenNieuweBuild(fout).then((f) => { if (f instanceof NieuweBuildFout) setNieuweBuild(true); });
    };
    const opFout = (e: ErrorEvent) => { meldBrowserfout("script", e.error); misschienNieuw(e.error ?? e.message); };
    const opBelofte = (e: PromiseRejectionEvent) => { meldBrowserfout("belofte", e.reason); misschienNieuw(e.reason); };
    window.addEventListener("error", opFout);
    window.addEventListener("unhandledrejection", opBelofte);
    return () => {
      window.removeEventListener("error", opFout);
      window.removeEventListener("unhandledrejection", opBelofte);
    };
  }, []);
  if (!nieuweBuild) return null;
  return (
    <div className="fixed inset-x-0 top-0 z-50 bg-paper shadow-kaart" data-nieuwe-build-strook>
      <NieuweBuildMelding strook />
    </div>
  );
}
