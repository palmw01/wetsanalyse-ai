// De terugkoppeling van de contenttoets naar de kennisbank (plan docs/architectuur/plan-contenttoets-bronnen.md).
//
// T0: de procesafspraken als uitleg in Lex. Dezelfde eisen staan in de skill contenttoets (`references/bronkeuze.md`,
// *Wat de redacteur kan doen bij niet in de bron*); `kennisvoorstel.test.ts` bewaakt dat ze daar ook staan.

/** De eisen aan een brondocument: een stuk komt alleen in de kennisbank als het aan alle eisen voldoet. */
export const KENNIS_EISEN: readonly { kop: string; tekst: string }[] = [
  { kop: "Vastgesteld", tekst: "Geldend beleid van een bevoegde vaststeller. Geen concept, discussiestuk, e-mail of persoonlijke notitie; een werkinstructie alleen als ze formeel is vastgesteld." },
  { kop: "Gepubliceerd of publiceerbaar", tekst: "Staat het in de Staatscourant of de BWB, dan hoort het in de kennisgraaf, niet in de kennisbank. Intern beleid alleen als iedere gebruiker van Lex het mag lezen." },
  { kop: "Geen persoonsgegevens", tekst: "Ook geen vertrouwelijke casusinformatie en geen namen van behandelaars in voorbeelden. De beoordelaar kijkt daar zelf naar." },
  { kop: "Versie en datum", tekst: "Een versie, de datum van vaststelling en, als die bekend is, een einddatum. Zonder datum geen opname." },
  { kop: "Leesbaar", tekst: "Tekst die Lex kan citeren: PDF met tekstlaag, Word, TXT of Markdown. Een scan zonder tekst niet." },
  { kop: "Het hele stuk", tekst: "Geen uitknipsel: de passage staat in het voorstel, het stuk in de kennisbank, zodat de context meegaat." },
  { kop: "De wet gaat voor", tekst: "Een beleidsstuk gaat nooit boven de wet. Spreekt het de wet tegen, dan wint de wet en noemt Lex het verschil. Een beleidsstuk maakt een bewering over wat de wet zegt nooit juist." },
];

/** De afspraken tussen mensen: wie wat mag, intrekken, actueel houden en privacy. De code bewaakt wat ze kan (de
 *  verplichte velden, de rechten, de audit); de rest staat hier. */
export const KENNIS_AFSPRAKEN: readonly string[] = [
  "Iedere gebruiker van de contenttoets mag een bron voorstellen. Een voorstel is geen opname.",
  "Een beheerder beslist, nooit de persoon die het voorstel indiende (vier ogen).",
  "Wie het beleid vaststelde, staat in het voorstel. Lex stelt geen beleid vast.",
  "Wie een voorstel indient, geeft het document vrij voor beoordeling. Pas dan ziet de beheerder de inhoud. Het voorstel bewaart van de toets alleen het citaat van de bewering.",
  "Bij opname komt er een kopie in de kennisbank. Het privédocument van de indiener blijft van hem.",
  "Een nieuwe versie van het beleid wordt opgenomen als nieuwe versie; de vorige wordt dan ingetrokken. Ingetrokken beleid trekt de beheerder in, met een reden.",
  "Elk stuk heeft een eigenaar in de organisatie, die het meldt als er iets verandert, en een datum waarop de beheerder het opnieuw bekijkt.",
];
