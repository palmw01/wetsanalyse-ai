/** Kleine inline-iconen die tekstkleur en -grootte volgen.
 *
 *  Waarom dit bestaat: de UI gebruikte losse tekens – `▾` voor een uitklapper, `⚠` bij een
 *  waarschuwing, `✓` bij een afgevinkt item, `◇` bij twijfel, `←` voor terug. Die staan geen van
 *  alle in de latin-subset van Fira Sans (`app/fonts.ts`), dus de browser viel terug op het
 *  systeemfont: San Francisco op iOS, Roboto op Android, Segoe op Windows. Andere breedte, ander
 *  gewicht, andere optische grootte – vandaar dat dezelfde kaart op een telefoon net iets anders
 *  oogde dan op een desktop.
 *
 *  Een SVG kent dat probleem niet. Deze zijn `1em` bij `1em` en tekenen met `currentColor`, dus ze
 *  schalen mee met de tekst eromheen en nemen zijn kleur over – precies wat een tekstteken deed,
 *  maar dan overal hetzelfde.
 *
 *  Ze zijn `aria-hidden`: het zijn versieringen bij tekst die de betekenis al draagt. Staat een
 *  icoon alleen (zonder woord ernaast), geef de knop of het element dan zelf een `aria-label`.
 */

interface IcoonProps {
  className?: string;
}

/** Gedeelde vorm: 1em-vierkant, lijntekening in de tekstkleur. */
function svg(pad: React.ReactNode, className = "", extra?: { fill?: boolean }) {
  return (
    <svg
      viewBox="0 0 16 16"
      className={`inline-block h-[1em] w-[1em] shrink-0 ${className}`}
      fill={extra?.fill ? "currentColor" : "none"}
      stroke={extra?.fill ? "none" : "currentColor"}
      strokeWidth={extra?.fill ? undefined : 1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {pad}
    </svg>
  );
}

/** Uitklapper of dropdown. Draai hem met een `rotate-*`-klasse: `-rotate-90` wijst naar rechts
 *  (ingeklapt, verder), `rotate-90` naar links (terug), `-rotate-180` naar boven. */
export function ChevronOmlaag({ className = "" }: IcoonProps) {
  return svg(<path d="M4 6l4 4 4-4" />, className);
}

/** Let op – bij een zwevende markering of een teller die aandacht vraagt. */
export function Waarschuwing({ className = "" }: IcoonProps) {
  return svg(
    <>
      <path d="M8 2.5 14.5 13.5h-13L8 2.5Z" />
      <path d="M8 6.5v3.2" />
      <path d="M8 11.8v.01" />
    </>,
    className,
  );
}

/** Afgehandeld, aanwezig, gelukt. */
export function Vinkje({ className = "" }: IcoonProps) {
  return svg(<path d="M3 8.5 6.5 12 13 4.5" />, className);
}

/** Verwijderen: een prullenbak. */
export function Prullenbak({ className = "" }: IcoonProps) {
  return svg(
    <>
      <path d="M2.5 4.5h11M6.5 4.5V3a.5.5 0 0 1 .5-.5h2a.5.5 0 0 1 .5.5v1.5" />
      <path d="M4 4.5l.7 8.6a1 1 0 0 0 1 .9h4.6a1 1 0 0 0 1-.9l.7-8.6M6.8 7v4.5M9.2 7v4.5" />
    </>,
    className,
  );
}

/** Neutraal, onbepaald – er valt niets te melden of niets te controleren. */
export function Cirkel({ className = "" }: IcoonProps) {
  return svg(<circle cx="8" cy="8" r="5.2" />, className);
}

/** Hoe ver iets reikt, als cirkel: vol, half of leeg (de steun van Lex per stap van de methode, `/wetsanalyse`). */
export function MateCirkel({ mate, className = "" }: IcoonProps & { mate: "ja" | "deels" | "nee" }) {
  return svg(
    <>
      <circle cx="8" cy="8" r="5.2" />
      {mate === "ja" && <circle cx="8" cy="8" r="5.2" fill="currentColor" />}
      {mate === "deels" && <path d="M8 2.8a5.2 5.2 0 0 0 0 10.4Z" fill="currentColor" />}
    </>,
    className,
  );
}

/** Twijfel tussen klassen: de annoteerder zag twee plausibele opties. Bewust een open ruit en geen
 *  uitroepteken – twijfel is geen bezwaar. */
export function Ruit({ className = "" }: IcoonProps) {
  return svg(<path d="M8 2.5 13.5 8 8 13.5 2.5 8Z" />, className);
}

/** Zoeken (vergrootglas). */
export function Zoek({ className = "" }: IcoonProps) {
  return svg(<><circle cx="7" cy="7" r="4.2" /><path d="m10.2 10.2 3.3 3.3" /></>, className);
}

/** Lagen: gestapelde vlakken, voor wat er in beeld staat. */
export function Lagen({ className = "" }: IcoonProps) {
  return svg(<><path d="M8 2.5 14 5.5 8 8.5 2 5.5Z" /><path d="m2 8.5 6 3 6-3" /><path d="m2 11 6 3 6-3" /></>, className);
}

/** Vergroten: vier hoeken naar buiten (de tekening groot in het venster). */
export function Passend({ className = "" }: IcoonProps) {
  return svg(<path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10" />, className);
}

/** Inzoomen. */
export function Plus({ className = "" }: IcoonProps) {
  return svg(<path d="M8 3v10M3 8h10" />, className);
}

/** Nieuw gesprek: een vel met een pen erop – je begint iets te schrijven. Het vel staat open waar
 *  de pen het raakt, zodat beide vormen leesbaar blijven op 16px. */
export function Opstellen({ className = "" }: IcoonProps) {
  return svg(
    <>
      <path d="M7.5 2.5H4A1.5 1.5 0 0 0 2.5 4v8A1.5 1.5 0 0 0 4 13.5h8a1.5 1.5 0 0 0 1.5-1.5V8.5" />
      <path d="M12.1 1.9a1.3 1.3 0 0 1 1.9 1.9L8.6 9.2 6.2 9.8l.6-2.4z" />
    </>,
    className,
  );
}

/** Bewerken (4 nov 2026): alleen de pen, zonder vel – iets wat er al staat ter plekke aanpassen. */
export function Potlood({ className = "" }: IcoonProps) {
  return svg(<path d="M11.1 2.4a1.4 1.4 0 0 1 2 2L5.6 11.9l-2.8.8.8-2.8z" />, className);
}

/** Centreren en alles in beeld: vizier. */
export function Richten({ className = "" }: IcoonProps) {
  return svg(<><circle cx="8" cy="8" r="4.5" /><circle cx="8" cy="8" r="1" /><path d="M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2" /></>, className);
}

/** Sluiten of wissen (klein kruis, voor in een regel). */
/** Verder: een pijl naar rechts (*Volgende →*). */
export function PijlRechts({ className = "" }: IcoonProps) {
  return svg(<path d="M3 8h10M9 4l4 4-4 4" />, className);
}

export function Kruis({ className = "" }: IcoonProps) {
  return svg(<path d="m4 4 8 8M12 4l-8 8" />, className);
}

/** Terug naar het begin: een pijl die omkeert. */
export function Terug({ className = "" }: IcoonProps) {
  return svg(<path d="M5.5 3.5 2.5 6.5l3 3M2.5 6.5H10a3.5 3.5 0 0 1 0 7H7" />, className);
}

/** Drie puntjes: meer handelingen. */
export function Meer({ className = "" }: IcoonProps) {
  return svg(
    <>
      <circle cx="3.5" cy="8" r="1.1" fill="currentColor" stroke="none" />
      <circle cx="8" cy="8" r="1.1" fill="currentColor" stroke="none" />
      <circle cx="12.5" cy="8" r="1.1" fill="currentColor" stroke="none" />
    </>,
    className,
  );
}

/** Een map: een werkgebied in de navigatie. */
export function Mapje({ className = "" }: IcoonProps) {
  return svg(<path d="M2 4.5a1 1 0 0 1 1-1h3.2l1.4 1.5H13a1 1 0 0 1 1 1V12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1z" />, className);
}

/** Een archiefdoos: archiveren en het archief. */
export function Archief({ className = "" }: IcoonProps) {
  return svg(
    <>
      <rect x="2" y="3" width="12" height="3" rx="0.6" />
      <path d="M3.2 6v6.5a.5.5 0 0 0 .5.5h8.6a.5.5 0 0 0 .5-.5V6M6.5 9h3" />
    </>,
    className,
  );
}

/** Naar de volledige pagina: een vak met een pijl naar buiten, bij *Openen als pagina* in het menu ⋯ van een paneel. */
export function NaarPagina({ className = "" }: IcoonProps) {
  return svg(<path d="M9.5 2.5h4v4M13.5 2.5 7.5 8.5M12 9.5v3a1 1 0 0 1-1 1H3.5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h3" />, className);
}

/** Exporteren: een pijl omlaag naar een streep. */
export function Downloaden({ className = "" }: IcoonProps) {
  return svg(<path d="M8 2.5v8M4.5 7 8 10.5 11.5 7M3 13.5h10" />, className);
}

/** Een bijlage toevoegen: een paperclip (ADR-019). */
export function Paperclip({ className = "" }: IcoonProps) {
  return svg(<path d="M13 7.5 8 12.5a3 3 0 0 1-4.24-4.24l5.3-5.3a2 2 0 0 1 2.83 2.83L6.6 11.08a1 1 0 0 1-1.41-1.41L10 4.86" />, className);
}

/** Een eigen document (ADR-019): een blad met een omgevouwen hoek – nooit het icoon van wettekst. */
export function Document({ className = "" }: IcoonProps) {
  return svg(<path d="M9.5 1.5H4.5a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1v-8l-3-4ZM9.5 1.5v4h3M5.5 9h5M5.5 11.5h3.5" />, className);
}

// --- De methode Wetsanalyse (`/wetsanalyse`, de overzichtsplaat) -----------------------------------------------------
// Lijniconen in dezelfde vorm als de rest: 16-raster, lijn 1.6, `currentColor`. Eigen tekeningen, geen tekens of emoji.

/** Startactiviteit a: de aanleiding en het doel (een vlag). */
export function Vlag({ className = "" }: IcoonProps) {
  return svg(<><path d="M3.5 14.5V2" /><path d="M3.5 2.8h8.2l-1.8 2.7 1.8 2.7H3.5" /></>, className);
}

/** Startactiviteit c: activiteiten kiezen (een lijst met vinkjes). */
export function Takenlijst({ className = "" }: IcoonProps) {
  return svg(
    <><path d="m2 4 1 1 1.8-2M2 8.5l1 1 1.8-2M2 13l1 1 1.8-2" /><path d="M7.5 4h6.5M7.5 8.5h6.5M7.5 13h6.5" /></>,
    className,
  );
}

/** Startactiviteit d: het team (twee personen). */
export function Team({ className = "" }: IcoonProps) {
  return svg(
    <>
      <circle cx="6" cy="5.2" r="2.3" />
      <path d="M1.8 13.8c0-2.4 1.9-4.3 4.2-4.3s4.2 1.9 4.2 4.3" />
      <circle cx="11.4" cy="5.8" r="1.8" />
      <path d="M11.2 9.5c1.8.1 3.1 1.8 3.1 3.6" />
    </>,
    className,
  );
}

/** Hoofdactiviteit 2: markeren (een markeerstift met een streep eronder). */
export function Markeerstift({ className = "" }: IcoonProps) {
  return svg(<><path d="m10.2 2.2 3.4 3.4-6.2 6.2H4v-3.4z" /><path d="m8.6 3.8 3.4 3.4" /><path d="M2.5 14.3h11" /></>, className);
}

/** Hoofdactiviteit 3: de betekenis (een open boek). */
export function Boek({ className = "" }: IcoonProps) {
  return svg(
    <><path d="M8 4.3C6.8 3.4 5 3 2.2 3v9.6c2.8 0 4.6.4 5.8 1.3 1.2-.9 3-1.3 5.8-1.3V3C11 3 9.2 3.4 8 4.3z" /><path d="M8 4.3v9.6" /></>,
    className,
  );
}

/** Hoofdactiviteit 4: valideren (een schild met een vinkje). */
export function SchildVink({ className = "" }: IcoonProps) {
  return svg(
    <><path d="M8 1.7 13.2 3.6v4.1c0 3.1-2.2 5.7-5.2 6.6-3-.9-5.2-3.5-5.2-6.6V3.6z" /><path d="m5.6 8 1.7 1.7 3.1-3.3" /></>,
    className,
  );
}

/** Hoofdactiviteit 5: ontbrekend beleid (een document met een signaal). */
export function DocumentSignaal({ className = "" }: IcoonProps) {
  return svg(
    <>
      <path d="M9.6 1.8H4.1a1 1 0 0 0-1 1v10.4a1 1 0 0 0 1 1h7.8a1 1 0 0 0 1-1V5.1z" />
      <path d="M9.6 1.8v3.3h3.3" /><path d="M8 7v2.7" /><path d="M8 11.9v.1" />
    </>,
    className,
  );
}

/** Hoofdactiviteit 6: het kennismodel (verbonden knopen). */
export function Netwerk({ className = "" }: IcoonProps) {
  return svg(
    <>
      <circle cx="8" cy="3.4" r="1.7" /><circle cx="3.3" cy="12.3" r="1.7" /><circle cx="12.7" cy="12.3" r="1.7" />
      <path d="M7.2 4.9 4.1 10.8M8.8 4.9l3.1 5.9M5 12.3h6" />
    </>,
    className,
  );
}

/** In iteraties: een pijl in de rondte. */
export function Herhalen({ className = "" }: IcoonProps) {
  return svg(<><path d="M13.3 8A5.3 5.3 0 1 1 11.7 4.2" /><path d="M13.2 1.9v3.2H10" /></>, className);
}

/** Brongetrouw: een aanhalingsteken (letterlijk citeren). */
export function Aanhaling({ className = "" }: IcoonProps) {
  return svg(
    <>
      <path d="M2.5 12.5V9.3c0-2.6 1.1-4.4 3.4-5.3" /><path d="M2.5 9h3v3.5h-3z" />
      <path d="M9 12.5V9.3c0-2.6 1.1-4.4 3.4-5.3" /><path d="M9 9h3v3.5H9z" />
    </>,
    className,
  );
}

/** Twijfel is zichtbaar: een oog. */
export function Oog({ className = "" }: IcoonProps) {
  return svg(<><path d="M1.3 8S3.8 3.4 8 3.4 14.7 8 14.7 8 12.2 12.6 8 12.6 1.3 8 1.3 8z" /><circle cx="8" cy="8" r="2" /></>, className);
}

/** De mens stelt vast: een persoon met een vinkje. */
export function PersoonVink({ className = "" }: IcoonProps) {
  return svg(
    <><circle cx="6" cy="5" r="2.4" /><path d="M1.8 14c0-2.4 1.9-4.4 4.2-4.4 1 0 2 .4 2.7.9" /><path d="m9.6 11.9 1.6 1.6 3-3.3" /></>,
    className,
  );
}
