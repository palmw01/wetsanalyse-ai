import { StatusLabel } from "@/components/ui/Lijst";
import { sluitendTekst, sluitendUitleg, type Sluitendheid } from "@/lib/diagram2c";

/** De maat per bepaling als label naast de status (skill relaties.md §De maat per bepaling): groen *Sluitend*, of geel
 *  met wat er open is. Een label, geen knop: de gaten staan in de tab Diagram. */
export function SluitendLabel({ s, klein = false }: { s: Sluitendheid; klein?: boolean }) {
  const tekst = sluitendTekst(s);
  if (!tekst) return null;
  return <StatusLabel toon={s.sluitend ? "groen" : "geel"} uitleg={sluitendUitleg(s)} klein={klein} data-sluitend={s.sluitend ? "ja" : "nee"}>
    {tekst}</StatusLabel>;
}
