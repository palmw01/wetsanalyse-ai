"use client";

import { memo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { DocumentVindplaats } from "@/components/antwoord/DocumentVindplaats";
import { CitatieChip } from "@/components/werkplek/CitatieChip";
import { markeerCitaties } from "@/lib/citaties";
import { markeerDocumentVindplaatsen, parseDocVindplaats, plekInTekst } from "@/lib/documenten";
import { MARKEER_UITLEG, markeerPassages, type MarkeerSoort } from "@/lib/markering";
import type { Bron } from "@/lib/types";
import { bronHref } from "@/lib/url";
import { zonderEmoji } from "@/lib/zonderEmoji";

/** Rendert een agent-antwoord als (GitHub-flavored) Markdown. Geen rauwe HTML (geen rehype-raw), dus
 *  veilig. Een link in modeltekst opent alleen naar de bron (`bronHref`, host-pinning); wat een mens
 *  zelf schreef (`links="vrij"`, de beheerberichten) mag elke http(s)-link zijn.
 *
 *  **Gememoïseerd op de tekst.** Tijdens het streamen wordt de hele thread bij elke token opnieuw
 *  gerenderd; zonder dit parseerde react-markdown élk afgerond antwoord in het gesprek dan opnieuw,
 *  en groeiden de kosten mee met de lengte van het gesprek. Het lópende antwoord verandert wél per
 *  token en wordt dus nog steeds opnieuw geparseerd – dat schaalt met de lengte van dat ene antwoord
 *  en is de prijs voor opmaak die meteen goed staat. */
const TEKST_CLASS =
  "break-words text-lees leading-relaxed text-ink [overflow-wrap:anywhere]";

/** Het antwoord zoals het binnenkomt: platte tekst, dezelfde typografie als de opgemaakte versie.
 *
 *  Tijdens het streamen zou markdown bij élke token de hele tot dan toe ontvangen tekst opnieuw
 *  parseren – kosten die kwadratisch groeien met de lengte van het antwoord. De prijs is dat de
 *  opmaak (lijstjes, vet) pas verschijnt als de beurt klaar is; door dezelfde klassen te gebruiken
 *  blijft dat bij lopende tekst onzichtbaar en verspringt alleen wat écht opmaak heeft. */
export function StreamendeTekst({ tekst }: { tekst: string }) {
  return <div className={`whitespace-pre-wrap ${TEKST_CLASS}`}>{zonderEmoji(tekst)}</div>;
}

/** Waar een link heen mag. Bron is de standaard: wie Markdown toevoegt voor modeltekst, hoeft er niet aan te denken. */
function linkDoel(href: unknown, links: "bron" | "vrij"): string | undefined {
  if (typeof href !== "string") return undefined;
  if (links === "bron") return bronHref(href);
  return /^https?:\/\//i.test(href) ? href : undefined;
}

/** Het getal waarmee een lijstitem in de bron begint, of niets (een opsomming). */
function lijstnummer(tekst: string, begin: number | undefined): number | undefined {
  const getal = begin === undefined ? null : /^\d+(?=[.)])/.exec(tekst.slice(begin, begin + 10));
  return getal ? Number(getal[0]) : undefined;
}

export const Markdown = memo(function Markdown({
  tekst,
  nietLetterlijk,
  interpretatie,
  bronnen,
  links = "bron",
}: {
  /** Modeltekst (`links="bron"`) gaat zonder emoji in beeld (`zonderEmoji`); wat een mens schreef blijft zoals het is. */
  tekst: string;
  /** Passages die de brongetrouwheidscontrole afkeurde (`grounding.niet_letterlijk`). */
  nietLetterlijk?: readonly string[];
  /** Zinnen die op niets rusten dat het antwoord toont (`grounding.interpretatie`): gemarkeerd als interpretatie van Lex. */
  interpretatie?: readonly string[];
  /** De bronnen van de beurt: een vindplaats die er éénduidig bij hoort wordt een citatie-chip. */
  bronnen?: readonly Bron[];
  links?: "bron" | "vrij";
}) {
  const weergave = links === "bron" ? zonderEmoji(tekst) : tekst;
  const teMarkeren = nietLetterlijk?.length ? nietLetterlijk : null;
  const plugins = [...(teMarkeren ? [markeerPassages(teMarkeren)] : []),
    ...(interpretatie?.length ? [markeerPassages(interpretatie, "interpretatie")] : []),
    // Vóór de citatie-chips: een `doc:`-vindplaats is geen wettekst en wordt "titel, p. 3" (ADR-019, bevinding B3).
    ...(links === "bron" && weergave.includes("doc:") ? [markeerDocumentVindplaatsen()] : []),
    ...(bronnen?.length ? [markeerCitaties(bronnen)] : [])];
  return (
    <div className={`space-y-3 ${TEKST_CLASS}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={plugins}
        components={{
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          a: ({ href, children }) => {
            const doel = linkDoel(href, links);
            return doel ? (
              <a href={doel} target="_blank" rel="noopener noreferrer" className="text-lint underline underline-offset-2">
                {children}
              </a>
            ) : (
              <span>{children}</span>
            );
          },
          ul: ({ children }) => <ul className="ml-4 list-disc space-y-0.5">{children}</ul>,
          ol: ({ children }) => <ol className="ml-4 list-decimal space-y-0.5">{children}</ol>,
          // Een lijstnummer is inhoud: "3." kan onderdeel 3 van een bepaling zijn. Daarom het getal uit de
          // tekst zelf, per item. `start` op de `ol` dekt een lijst met een gat niet ("1.", "3.").
          li: ({ node, children, ...props }) => (
            <li {...props} value={lijstnummer(weergave, node?.position?.start.offset)}>{children}</li>
          ),
          h1: ({ children }) => <p className="text-sm font-semibold text-lint">{children}</p>,
          h2: ({ children }) => <p className="text-sm font-semibold text-lint">{children}</p>,
          h3: ({ children }) => <p className="font-semibold">{children}</p>,
          strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
          // Alleen gezet door `markeerPassages`: een citaat dat de controle afkeurde. Geel is hier
          // de aandacht-tint uit de huisstijl – dezelfde betekenis als op een reviewkaart: kijk hier
          // even naar. De stippellijn draagt het signaal óók zonder kleur, en de sr-only tekst zegt
          // het voor wie het niet ziet; kleur alleen zou het voor een deel van de lezers wegvallen.
          // Ook gezet voor een zin van de toelichting zonder steun in wat het antwoord toont: een interpretatie van Lex.
          mark: ({ children, title, ...props }) => {
            const soort: MarkeerSoort = (props as Record<string, unknown>)["data-soort"] === "interpretatie" ? "interpretatie" : "citaat";
            return (
              <mark
                title={typeof title === "string" ? title : MARKEER_UITLEG[soort].titel}
                data-soort={soort}
                className="rounded-sm bg-aandacht-geel-bg px-0.5 text-aandacht-geel-tekst underline decoration-aandacht-geel-rand decoration-dotted underline-offset-2"
              >
                {children}
                <span className="sr-only"> ({MARKEER_UITLEG[soort].voorlezen})</span>
              </mark>
            );
          },
          // Alleen gezet door `markeerCitaties`: een vindplaats die bij een bron van de beurt hoort.
          cite: ({ children, ...props }) => {
            const data = props as Record<string, unknown>;
            const doc = typeof data["data-document"] === "string" ? parseDocVindplaats(data["data-document"]) : null;
            const plek = doc && plekInTekst(doc, bronnen ?? []);
            if (plek) return <DocumentVindplaats plek={plek} />;
            if (doc) return <>{children}</>;
            const bron = bronnen?.[Number(data["data-bron"])];
            const doelIri = typeof data["data-doel"] === "string" ? data["data-doel"] : undefined;
            return bron ? <CitatieChip bron={bron} doelIri={doelIri}>{children}</CitatieChip> : <>{children}</>;
          },
          code: ({ children }) => <code className="rounded bg-surface px-1 py-0.5 font-mono text-xs">{children}</code>,
          pre: ({ children }) => (
            <pre className="overflow-x-auto rounded border border-line bg-surface p-2 font-mono text-xs">{children}</pre>
          ),
          table: ({ children }) => (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-xs">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="border border-line px-2 py-1 text-left font-semibold">{children}</th>,
          td: ({ children }) => <td className="border border-line px-2 py-1 align-top">{children}</td>,
        }}
      >
        {weergave}
      </ReactMarkdown>
    </div>
  );
});
