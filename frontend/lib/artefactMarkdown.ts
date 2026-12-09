// De naam van een bestand dat de werkplek bewaart (een download): de titel zonder leestekens, met datum en tijd, zodat
// elke download een eigen bestand is. Het kopiëren en exporteren van artefacten als Markdown is weg sinds 9 dec 2026
// (besluit gebruiker: de enige export is de PDF van het werkgebied).

import { zonderRand } from "./rand";

export function bestandsnaam(titel: string, extensie = "md", nu = new Date()): string {
  const stam = zonderRand(titel.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-"), "-").slice(0, 80) || "artefact";
  const twee = (n: number) => String(n).padStart(2, "0");
  const dag = `${nu.getFullYear()}${twee(nu.getMonth() + 1)}${twee(nu.getDate())}`;
  return `${stam}-${dag}-${twee(nu.getHours())}${twee(nu.getMinutes())}${twee(nu.getSeconds())}.${extensie}`;
}
