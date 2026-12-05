/** De uitleg van de methode Wetsanalyse die `/wetsanalyse` opent (`components/werkplek/WetsanalyseUitleg.tsx`).
 *
 *  De inhoud volgt de methode-skill `.claude/skills/wetsanalyse/` (`SKILL.md`, `references/werkgebied.md`,
 *  `markeringslijst.md`, `relaties.md`, `begrippen.md`, `afleidingsregels.md`, `bronnen.md`), in eigen woorden. De
 *  indeling is die van de Leidraad en de Handleiding: startactiviteit a, dan activiteit 1 tot en met 4 (het boek noemt ze
 *  stappen; `bronnen.md` §*De zes stappen van het boek* legt de twee naast elkaar). Het boek en de BRM-readers zijn van
 *  derden en staan hier niet letterlijk in.
 *
 *  Bewust een module **zonder** `"use client"` en zonder React: de rekenkern is zo te testen
 *  (`lib/wetsanalyseUitleg.test.ts`). */

import { JAS_KLASSEN } from "./jas";

/** De parameter waarmee het venster openstaat: `?wetsanalyse=<stap>`, ook na herladen of via een link. */
export const WETSANALYSE_PARAM = "wetsanalyse";

export interface Deelactiviteit {
  /** Korte code zoals de methode hem gebruikt ("2a"), of leeg. */
  code: string;
  titel: string;
  /** Eén of twee zinnen: wat je doet. */
  kort: string;
  /** Wat erbij hoort, als lijst; uitklapbaar. */
  detail?: readonly string[];
  /** Een klein voorbeeld (eigen woorden of een zelfgekozen geval), uitklapbaar bij `detail`. */
  voorbeeld?: string;
  /** Toon de dertien JAS-klassen met hun kleur en omschrijving. */
  klassen?: boolean;
}

export interface Stap {
  /** De waarde van `?wetsanalyse=`. */
  key: string;
  /** Het label in de processtroom ("Start", "1"). */
  nummer: string;
  /** Wat erboven staat in de uitleg ("Startactiviteit a", "Activiteit 2"). */
  soort: string;
  titel: string;
  /** Twee woorden voor de stroom op een smal scherm of onder het bolletje. */
  kortTitel: string;
  /** De alinea bovenaan de uitleg. */
  inleiding: string;
  /** Wat de stap oplevert. */
  oplevert: string;
  /** Hoe Lex hierbij helpt, of dat Lex het niet doet. */
  inLex: string;
  delen: readonly Deelactiviteit[];
}

export const STAPPEN = [
  {
    key: "start",
    nummer: "a",
    soort: "Startactiviteit a",
    titel: "Aanleiding, context en doel",
    kortTitel: "Start",
    inleiding:
      "Voordat je iets afbakent, leg je vast waarom de analyse er komt, waar ze landt en wat het resultaat mogelijk moet " +
      "maken. Dat bepaalt hoe breed en hoe diep je later gaat.",
    oplevert: "Een naam, de aanleiding, de context en het doel van de analyse.",
    inLex: "Lex vraagt dit met vraagkaarten zodra je zegt dat je een wetsanalyse wilt uitvoeren.",
    delen: [
      {
        code: "", titel: "Aanleiding", kort: "Waarom deze analyse er nu komt: een reden, geen doel.",
        detail: [
          "Nieuwe wetgeving vraagt om een uitvoeringsproces dat er nog niet is, of raakt een bestaand proces.",
          "Een wetswijziging raakt een bestaand proces.",
          "Bestaande IT wordt vernieuwd, met dezelfde uitkomsten of rechtstreeks op de wet gebaseerd.",
          "Een handmatig proces wordt gedigitaliseerd, of gegevens worden met anderen uitgewisseld.",
          "Je helpt wetgeving opstellen.",
        ],
      },
      {
        code: "", titel: "Context", kort: "Wie erom vraagt, welk proces of systeem het raakt en wat al bekend is: feiten, geen wensen.",
      },
      {
        code: "", titel: "Doel van de analyse",
        kort: "Wat het resultaat mogelijk moet maken. Niet te verwarren met het doel van de wet.",
        detail: [
          "IT-specificaties, zoals de bouw van webservices.",
          "Een nieuw uitvoeringsproces specificeren, of een bestaand proces aanpassen of digitaliseren.",
          "Wetgeving opstellen of aanpassen.",
          "Traceerbaar koppelen aan de bestaande uitvoering.",
        ],
      },
    ],
  },
  {
    key: "werkgebied",
    nummer: "1",
    soort: "Activiteit 1",
    titel: "Werkgebied afbakenen",
    kortTitel: "Werkgebied",
    inleiding:
      "Het werkgebied legt vast wát je onderzoekt, voordat je beslist welke bronnen daarbij horen. Wie bronnen kiest voordat " +
      "de vraag scherp is, analyseert wat toevallig gevonden werd in plaats van wat nodig is.",
    oplevert: "Een analysevraag met deelvragen, wat erbuiten valt, het zoekbereik, en per deelvraag de geselecteerde bronnen.",
    inLex:
      "Lex stelt het werkgebied met je samen in het gesprek en werkt daarna de bronselectie per deelvraag af. Je vindt het " +
      "terug bij Werkgebieden.",
    delen: [
      {
        code: "", titel: "Analysevraag",
        kort: "Eén vraag die de analyse beantwoordt: concreet genoeg om te weten wanneer hij beantwoord is.",
        voorbeeld: "Wanneer is een belastingaanslag invorderbaar, en wat verandert er als de belastingschuldige bezwaar maakt?",
      },
      {
        code: "", titel: "Praktijkvoorbeeld",
        kort: "Een echt of realistisch geval dat de vraag concreet maakt. Verzin geen details die de opdrachtgever niet gaf.",
      },
      {
        code: "", titel: "Deelvragen",
        kort: "Samen dekken ze de analysevraag, en elke deelvraag gaat over één onderwerp.",
        detail: [
          "Leg ook vast wat er bewust buiten valt, zodat niemand het later mist.",
          "Het zoekbereik noemt de regeling(en) waarin je zoekt: het hoogste niveau eerst, lagere regelgeving waar de grondslag naar verwijst.",
          "De gebeurtenis waar het werkgebied om draait, in de term van de wet.",
        ],
      },
      {
        code: "", titel: "Bronselectie",
        kort: "Per deelvraag de bepalingen die je analyseert, en die je alleen als context leest. Pas na de vraag en de deelvragen.",
        detail: [
          "Begin bij de grondslag van de gebeurtenis en volg van daaruit wat erbij hoort: voorwaarden, uitzonderingen, termijnen, definities.",
          "Volg alleen de verwijzingen die je nodig hebt; een bron die je niet kon lezen is een open punt, geen bewijs dat er niets staat.",
          "Een bron kiest de analist, met een rol per deelvraag: analyseren of context.",
        ],
      },
    ],
  },
  {
    key: "structuur",
    nummer: "2",
    soort: "Activiteit 2",
    titel: "Structuur zichtbaar maken",
    kortTitel: "Markeren",
    inleiding:
      "Je ontleedt elke bepaling in het werkgebied, markeert de formuleringen die een juridische functie dragen en geeft " +
      "ze een klasse uit het Juridisch Analyseschema (JAS). Daarna leg je vast hoe ze samenhangen.",
    oplevert: "Een annotatie per bepaling: markeringen met hun klasse en de relaties ertussen, beoordeeld door een jurist.",
    inLex:
      "Lex stelt de markeringen en klassen voor; jij accordeert, past aan of wijst af. Twijfel staat geel, met de reden.",
    delen: [
      {
        code: "2a", titel: "Markeren",
        kort: "Leg de tekst en vindplaats vast, bepaal de normeenheden en markeer de fragmenten die een functie dragen.",
        detail: [
          "Ontleed eerst de grammatica: onderwerp, gezegde, actor, modaliteit, ontkenning en het bereik van bijzinnen.",
          "Het grammaticale onderwerp is niet vanzelf de juridische actor, en “kan” is niet vanzelf een bevoegdheid.",
          "Markeer de hele normformulering met partij of object, niet een los gezegde als “is verplicht”.",
          "Overlap mag, als de markeringen een andere functie dragen.",
        ],
      },
      {
        code: "2b", titel: "Classificeren",
        kort: "Geef elke markering één van de dertien JAS-klassen. Bij twijfel noteer je een alternatief met de reden.",
        klassen: true,
      },
      {
        code: "2c", titel: "Samenhang",
        kort:
          "Begin bij een centrale klasse (rechtsbetrekking, rechtsfeit, afleidingsregel of voorwaarde) en verbind de andere " +
          "markeringen eraan met een relatie.",
        detail: [
          "Een rol, zoals rechthebbende of plichthebbende, hoort bij de relatie, niet bij de markering.",
          "Dat een rechtsfeit een rechtsbetrekking creëert, wijzigt of beëindigt, leg je vast als relatie.",
          "Noemt de tekst maar één partij, maak de andere dan expliciet met de bepaling waaruit ze volgt, of schrijf “onbekend”.",
        ],
      },
    ],
  },
  {
    key: "betekenis",
    nummer: "3",
    soort: "Activiteit 3",
    titel: "Betekenis vastleggen",
    kortTitel: "Betekenis",
    inleiding:
      "Op de markeringen bouw je de betekenis: de begrippen waar de wet over spreekt, en de regels die uit invoer een " +
      "uitkomst afleiden. Interpretatiekeuzes maak je daarbij expliciet.",
    oplevert: "Een begrippenkader (NL-SBB) en afleidingsregels in natuurlijke taal, met de passages waarop ze rusten.",
    inLex:
      "Lex stelt begrippen en regels voor op de beoordeelde markeringen; jij neemt ze over, past ze aan of wijst ze af.",
    delen: [
      {
        code: "3a", titel: "Begrippen",
        kort:
          "Een begrip brengt de formuleringen samen die in het werkgebied hetzelfde aanduiden, met een definitie en de passages " +
          "waarop het rust.",
        detail: [
          "Een begrip is een uitkomst van de analyse, geen wettelijke definitie, en bestaat niet zonder grondslag in een markering.",
          "De herkomst van een definitie telt: letterlijk uit de bron gaat voor samengesteld uit fragmenten, en dat voor zelf geformuleerd.",
          "Een uitleg schrijf je op taalniveau B1; een kenmerk dat alleen waar of onwaar kan zijn, krijgt een eigen begrip.",
        ],
      },
      {
        code: "3b", titel: "Afleidingsregels",
        kort:
          "Een afleidingsregel leidt één begrip af uit andere: een rekenregel, een beslisregel of een specialisatie.",
        detail: [
          "Per uitvoer één regel; verschilt het per geval, dan een beslistabel met rijen die elkaar uitsluiten.",
          "Houd regels klein: een voorwaarde die zelf iets afleidt, wordt een eigen regel met een eigen begrip.",
          "Een vaste waarde is een parameter in de regel; de waarde zelf staat in een eigen begrip.",
        ],
        voorbeeld: "Bepalen of een aanslag invorderbaar is: ja, als de betalingstermijn is verstreken en er geen uitstel loopt.",
      },
    ],
  },
  {
    key: "valideren",
    nummer: "4",
    soort: "Activiteit 4",
    titel: "Valideren",
    kortTitel: "Valideren",
    inleiding:
      "Je toetst de analyse aan concrete gevallen en laat haar beoordelen. Een analyse blijft concept tot een jurist haar " +
      "heeft beoordeeld; niets is “vastgesteld” zonder die beoordeling.",
    oplevert: "Een beoordeelde analyse, voorbeelden die haar onderbouwen, en de open punten die nog een besluit vragen.",
    inLex:
      "De beoordeling doe je in Lex zelf: elke markering, elk begrip en elke regel draagt zijn stand. Juridische scenario's " +
      "werk je uit met de methode wetsuitvoering.",
    delen: [
      {
        code: "", titel: "Review en voorbeelden",
        kort: "Loop de analyse na met voorbeelden: minstens een normaal geval en een grensgeval, herleid tot de bepalingen.",
        detail: [
          "Bij een afleidingsregel een voorbeeldtabel: invoer, uitkomst, en of beide kloppen.",
          "Legt een voorbeeld een tegenspraak bloot, werk dan terug naar de ontleding.",
        ],
      },
      {
        code: "", titel: "Ontbrekend uitvoeringsbeleid",
        kort:
          "Stuit je op een interpretatie die nog niet in beleid staat, dan signaleer je dat als open punt, met de vorm die het " +
          "nodig heeft.",
      },
    ],
  },
] as const satisfies readonly Stap[];

export type StapKey = (typeof STAPPEN)[number]["key"];

/** De waarde van `?wetsanalyse=` → stap; zonder parameter `null` (het venster is dicht). Een onbekende waarde opent op de
 *  start, zodat een verouderde link het venster niet stil dicht laat. */
export function stapUitParam(waarde: string | null | undefined): StapKey | null {
  if (waarde == null) return null;
  return STAPPEN.find((s) => s.key === waarde)?.key ?? "start";
}

/** De vorige en volgende stap, voor ‹ › onder de uitleg. */
export function buren(key: StapKey): { vorige?: Stap; volgende?: Stap } {
  const i = STAPPEN.findIndex((s) => s.key === key);
  return { vorige: STAPPEN[i - 1], volgende: STAPPEN[i + 1] };
}

/** Per JAS-klasse wat het is, in één regel (eigen woorden naar de skill, §*De dertien JAS-klassen*). Elke klasse uit
 *  `JAS_KLASSEN` heeft er één (`lib/wetsanalyseUitleg.test.ts`). */
export const KLASSE_UITLEG: Record<(typeof JAS_KLASSEN)[number], string> = {
  Rechtssubject: "Drager van rechten en plichten: een persoon of organisatie.",
  Rechtsobject: "Waar een recht, plicht of rechtsfeit over gaat, fysiek of niet.",
  Rechtsbetrekking: "Een juridische relatie tussen twee partijen: een recht tegenover een plicht.",
  Rechtsfeit: "Een handeling, gebeurtenis of tijdsverloop dat de juridische toestand verandert.",
  Voorwaarde: "Een conditie waaronder iets geldt: “indien”, “mits”, “tenzij”.",
  Afleidingsregel: "Een regel die uit bestaande feiten of waarden een nieuwe afleidt.",
  "Variabele en variabelewaarde": "Een waarde die per geval verschilt, zoals een datum of bedrag.",
  "Parameter en parameterwaarde": "Een waarde die voor iedereen gelijk is, zoals een tarief of drempel.",
  Operator: "Een bewerking, vergelijking of logische verbinding: “vermeerderd met”, “ten minste”.",
  Tijdsaanduiding: "Een tijdstip of tijdvak.",
  Plaatsaanduiding: "Een plaats of gebied.",
  "Delegatiebevoegdheid en delegatie-invulling": "De bevoegdheid om lagere regels te stellen, en de regeling die dat doet.",
  Brondefinitie: "Een definitie die in de wetgeving zelf staat.",
};

/** Waar de uitleg op rust, onderaan het venster. */
export const BRON = {
  tekst:
    "In eigen woorden naar de methode Wetsanalyse (Ausems, Bulles & Lokin) en het Juridisch Analyseschema van het ministerie " +
    "van BZK; de indeling volgt de Leidraad en de Handleiding.",
  link: { label: "Wetsanalyse en het JAS bij BZK", href: "https://minbzk.github.io/wetsanalyse/" },
} as const;
