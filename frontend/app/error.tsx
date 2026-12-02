"use client";

// Route-niveau error boundary: vangt runtime-fouten in Client Components zodat de gebruiker
// een nette pagina ziet (met opnieuw-proberen) i.p.v. een lege crash. Zelfde kader als de
// inlog-/disclaimerschermen – een foutpagina is geen reden om in een derde opmaak te belanden.

import { useEffect, useState } from "react";
import { AuthFrame } from "@/components/auth/AuthFrame";
import { Button } from "@/components/ui/Button";
import { herkenNieuweBuild, isNieuweBuild, NIEUWE_BUILD_KOP, NIEUWE_BUILD_ZIN, NieuweBuildFout } from "@/lib/nieuweBuild";
import { meldBrowserfout } from "@/lib/uiSpoor";

export default function FoutPagina({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  // Lex is bijgewerkt terwijl dit tabblad openstond (`lib/nieuweBuild.ts`): een chunk die in een render niet laadt, zegt
  // dat in zijn tekst, en de build van de server bevestigt het. Een gewone fout gaat niet langs de server. Opnieuw proberen
  // laadt dan dezelfde verdwenen chunk; herladen helpt.
  const [nieuweBuild, setNieuweBuild] = useState(() => isNieuweBuild(error));
  useEffect(() => {
    console.error(error);
    meldBrowserfout("route", error);
    if (!isNieuweBuild(error)) return;
    let weg = false;
    void herkenNieuweBuild(error).then((f) => { if (!weg) setNieuweBuild(f instanceof NieuweBuildFout); });
    return () => { weg = true; };
  }, [error]);

  if (nieuweBuild) {
    return (
      <AuthFrame titel={NIEUWE_BUILD_KOP} onderschrift={NIEUWE_BUILD_ZIN}>
        <Button onClick={() => window.location.reload()} className="w-full sm:w-auto" data-herladen>Herladen</Button>
      </AuthFrame>
    );
  }

  return (
    <AuthFrame
      titel="Er ging iets mis"
      onderschrift="De pagina kon niet correct worden geladen. Probeer het opnieuw; blijft het misgaan, ververs dan de pagina of ga terug naar de werkplek."
    >
      {error.digest && (
        <p className="mb-4 font-mono text-xs text-faint">Referentie: {error.digest}</p>
      )}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button onClick={() => reset()} className="w-full sm:w-auto">
          Opnieuw proberen
        </Button>
        {/* Bewust een HARDE navigatie, geen router.push: we staan in een error boundary, dus de
            client-state is juist wat kapot is. Een soft navigatie houdt die state vast en kan
            meteen weer omvallen. */}
        {/* eslint-disable-next-line @next/next/no-location-assign-relative-destination */}
        <Button variant="secondary" className="w-full sm:w-auto" onClick={() => (window.location.href = "/workbench")}>
          Naar de werkplek
        </Button>
      </div>
    </AuthFrame>
  );
}
