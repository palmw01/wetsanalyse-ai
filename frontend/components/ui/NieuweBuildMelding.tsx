"use client";

import { NIEUWE_BUILD_TEKST } from "@/lib/nieuweBuild";

import { Melding, MeldingActie } from "./Melding";

/** Lex is bijgewerkt terwijl dit tabblad openstond, en de code van de vorige build is weg (`lib/nieuweBuild.ts`). Eén
 *  melding voor elke plek waar dat opvalt – de graaf, het documentvenster, een laadstand, de hele pagina – met
 *  *Herladen* als enige weg verder. */
export function NieuweBuildMelding({ compact = false, strook = false, className = "" }: {
  compact?: boolean;
  strook?: boolean;
  className?: string;
}) {
  return (
    <Melding type="uitleg" compact={compact} strook={strook} className={className} data-nieuwe-build>
      {NIEUWE_BUILD_TEKST}{" "}
      <MeldingActie onClick={() => window.location.reload()} data-herladen>Herladen</MeldingActie>
    </Melding>
  );
}
