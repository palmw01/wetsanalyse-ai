import { AnnotatiesClient } from "@/components/annotaties/AnnotatiesClient";
import { weergaveUitParam } from "@/lib/annotatieOverzicht";

export const metadata = { title: "Annotaties · Wetsanalyse" };

const WERKGEBIED_ID = /^[A-Za-z0-9-]{1,64}$/;

/** Het annotatie-overzicht. De pagina draagt zelf haar volle hoogte (er is geen globale chrome) en
 *  leest alleen de beginweergave en het werkgebied uit de URL; de rest doet de client. */
export default async function AnnotatiesPagina({
  searchParams,
}: {
  searchParams: Promise<{ weergave?: string; werkgebied?: string }>;
}) {
  const { weergave, werkgebied } = await searchParams;
  const wg = werkgebied && WERKGEBIED_ID.test(werkgebied) ? werkgebied : "";
  return <AnnotatiesClient beginWeergave={weergaveUitParam(weergave, !!wg)} beginWerkgebied={wg} />;
}
