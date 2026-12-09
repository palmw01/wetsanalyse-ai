// Gegenereerd uit .claude/skills/wetsanalyse/references/startactiviteiten.json; niet handmatig bewerken.
// Draai tools/graph-qa/scripts/genereer_startactiviteiten.py.

export type Keuze = { code: string; label: string; omschrijving: string };
export type Activiteit = { code: string; hoofd: string; label: string };
export type Advies = { activiteiten: string[]; notities: Record<string, string>; open_punt?: string };

export const STARTACTIVITEITEN_VERSIE = "3e58ebdce44a";

export const AANLEIDINGEN: Keuze[] = [
  {
    "code": "nieuwe_wet_nieuw_proces",
    "label": "Nieuwe wetgeving, nieuw uitvoeringsproces",
    "omschrijving": "De wet vraagt om een handmatig of geautomatiseerd proces dat er nog niet is"
  },
  {
    "code": "nieuwe_wet_bestaand_proces",
    "label": "Nieuwe wetgeving raakt een bestaand proces",
    "omschrijving": "Een bestaand uitvoeringsproces moet worden aangepast aan een nieuwe wet"
  },
  {
    "code": "wetswijziging",
    "label": "Een wetswijziging raakt een bestaand proces",
    "omschrijving": "Gewijzigde wetgeving vraagt om aanpassing van de uitvoering"
  },
  {
    "code": "it_zelfde_uitkomst",
    "label": "Bestaande IT vernieuwen, met dezelfde uitkomsten",
    "omschrijving": "Rekenen of beslissen via nieuwe services, zonder dat in- en uitvoer veranderen"
  },
  {
    "code": "it_volgens_wet",
    "label": "Bestaande IT vernieuwen, rechtstreeks op de wet",
    "omschrijving": "Nieuwe services waarbij in- en uitvoer volledig op de wet mogen worden gebaseerd"
  },
  {
    "code": "digitaliseren",
    "label": "Een handmatig proces digitaliseren",
    "omschrijving": "Een bestaand handmatig uitvoeringsproces wordt geautomatiseerd"
  },
  {
    "code": "wetgeving_opstellen",
    "label": "Wetgeving helpen opstellen",
    "omschrijving": "De analyse ondersteunt de wetgever"
  },
  {
    "code": "gegevensuitwisseling",
    "label": "Gegevensuitwisseling met anderen",
    "omschrijving": "Gegevensmodellen en IT voor uitwisseling met derden, nieuw of ter vervanging"
  },
  {
    "code": "herleiden",
    "label": "Bestaande uitvoering herleiden naar de wet",
    "omschrijving": "Processen, beslis- en rekenregels en gegevens verbinden met de wetgeving"
  }
];

export const DOELEN: Keuze[] = [
  {
    "code": "webservices",
    "label": "Bruikbaar voor de bouw van webservices",
    "omschrijving": "De resultaten voeden de ontwikkeling van services"
  },
  {
    "code": "it_specificaties",
    "label": "Bruikbaar voor andere IT-specificaties",
    "omschrijving": "Specificaties voor IT die geen webservice is"
  },
  {
    "code": "nieuw_proces",
    "label": "Een nieuw uitvoeringsproces specificeren",
    "omschrijving": "Werkinstructies, procesmodellen en software voor een geheel nieuw proces"
  },
  {
    "code": "aanpassen_geautomatiseerd",
    "label": "Een geautomatiseerd proces aanpassen",
    "omschrijving": "Werkinstructies, procesmodellen en software van een bestaand geautomatiseerd proces"
  },
  {
    "code": "aanpassen_handmatig",
    "label": "Een handmatig proces aanpassen",
    "omschrijving": "Werkinstructies, procesmodellen en software van een bestaand handmatig proces"
  },
  {
    "code": "wetgeving",
    "label": "Wetgeving opstellen of aanpassen",
    "omschrijving": "De resultaten leiden tot (gewijzigde) wetgeving"
  },
  {
    "code": "digitaliseren",
    "label": "Een bestaand proces digitaliseren",
    "omschrijving": "Specificaties voor het digitaliseren van een bestaand uitvoeringsproces"
  },
  {
    "code": "traceerbaar",
    "label": "Traceerbaar koppelen aan de bestaande uitvoering",
    "omschrijving": "De resultaten verbinden met specificaties, procesmodellen en software die er al zijn"
  }
];

export const TYPOLOGIEEN: Keuze[] = [
  {
    "code": "it_rechtmatig_borgen",
    "label": "Bestaande IT rechtmatig houden",
    "omschrijving": "Aantonen dat systemen die er al zijn de wet juist uitvoeren"
  },
  {
    "code": "it_herbouw",
    "label": "IT vernieuwen of herbouwen",
    "omschrijving": "Systemen worden vervangen of opnieuw opgezet, en moeten de wet even goed of beter uitvoeren"
  },
  {
    "code": "volledige_vernieuwing",
    "label": "Proces en IT helemaal vernieuwen",
    "omschrijving": "Uitvoeringsproces en systemen worden van de grond af opnieuw ingericht"
  },
  {
    "code": "kwaliteit",
    "label": "Kwaliteit van wet en uitvoering verbeteren",
    "omschrijving": "Onduidelijkheden in de regelgeving of in de uitvoeringspraktijk opsporen en oplossen"
  },
  {
    "code": "wetswijziging_impact",
    "label": "Een wijziging van regelgeving en haar gevolgen",
    "omschrijving": "Nagaan wat een voorgenomen of aangenomen wijziging betekent voor de uitvoering"
  },
  {
    "code": "nieuwe_specificaties",
    "label": "Specificaties voor nieuwe IT of een nieuw proces",
    "omschrijving": "De analyse levert de basis voor iets wat er nog niet is"
  },
  {
    "code": "interdepartementaal",
    "label": "Over de grenzen van een wetsdomein",
    "omschrijving": "Meer organisaties of wetsdomeinen werken samen aan één analyse"
  }
];

export const ACTIVITEITEN: Activiteit[] = [
  {
    "code": "1a",
    "hoofd": "1",
    "label": "Hoofdvraag formuleren"
  },
  {
    "code": "1b",
    "hoofd": "1",
    "label": "Praktijkvoorbeeld beschrijven"
  },
  {
    "code": "1c",
    "hoofd": "1",
    "label": "Juridische scenario's opstellen"
  },
  {
    "code": "1d",
    "hoofd": "1",
    "label": "Deelvragen formuleren"
  },
  {
    "code": "1e",
    "hoofd": "1",
    "label": "Deelvragen aan gebeurtenissen koppelen"
  },
  {
    "code": "1f",
    "hoofd": "1",
    "label": "Primaire juridische bronnen verzamelen"
  },
  {
    "code": "1g",
    "hoofd": "1",
    "label": "Deelvragen en gebeurtenissen aan bronnen koppelen"
  },
  {
    "code": "2a",
    "hoofd": "2",
    "label": "Markeren"
  },
  {
    "code": "2b",
    "hoofd": "2",
    "label": "Classificeren"
  },
  {
    "code": "2c",
    "hoofd": "2",
    "label": "Samenhang in een diagram"
  },
  {
    "code": "3a",
    "hoofd": "3",
    "label": "Begrippen"
  },
  {
    "code": "3b",
    "hoofd": "3",
    "label": "Afleidingsregels"
  },
  {
    "code": "3c",
    "hoofd": "3",
    "label": "Scenario's bijwerken"
  },
  {
    "code": "3d",
    "hoofd": "3",
    "label": "Relateren aan de bronnen"
  },
  {
    "code": "4a",
    "hoofd": "4",
    "label": "Toetsen met scenario's"
  },
  {
    "code": "4b",
    "hoofd": "4",
    "label": "Toetsen met voorbeeldreeksen"
  },
  {
    "code": "5",
    "hoofd": "5",
    "label": "Ontbrekende beleidsregels signaleren"
  },
  {
    "code": "6",
    "hoofd": "6",
    "label": "Kennismodel opstellen"
  }
];

export const ACTIVITEIT_CODES: string[] = ACTIVITEITEN.map((a) => a.code);

export const HOOFDACTIVITEITEN: Record<string, string> = {
  "1": "Werkgebied bepalen",
  "2": "Juridische structuur zichtbaar maken",
  "3": "Betekenis vaststellen",
  "4": "Analyseresultaten valideren",
  "5": "Ontbrekende beleidsregels signaleren",
  "6": "Kennismodel opstellen"
};

export const ADVIES: Record<string, Advies> = {
  "nieuwe_wet_nieuw_proces": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {}
  },
  "nieuwe_wet_bestaand_proces": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {}
  },
  "wetswijziging": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {}
  },
  "it_zelfde_uitkomst": {
    "activiteiten": [
      "3a",
      "3b",
      "3d",
      "5"
    ],
    "notities": {},
    "open_punt": "De bron is hier niet eenduidig: op de ene plek noemt ze voor deze aanleiding activiteit 5 met 2, en 3a als mogelijkheid; in het overzicht van de minimale activiteiten 3a, 3b, 3d en 5. Het advies volgt dat overzicht."
  },
  "it_volgens_wet": {
    "activiteiten": [
      "1a",
      "1c",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "4a",
      "5",
      "6"
    ],
    "notities": {
      "1g": "alleen de gebeurtenissen uit het scenario, zonder deelvragen",
      "5": "beperkt",
      "6": "alleen gegevensmodel en regelmodel"
    },
    "open_punt": "De bron laat open of bij deze aanleiding heel activiteit 2 bedoeld is of alleen 2c. Het advies neemt 2a, 2b en 2c mee; laat je 2a of 2b weg, geef dan een reden."
  },
  "digitaliseren": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {}
  },
  "wetgeving_opstellen": {
    "activiteiten": [
      "1b",
      "1c",
      "1d",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {
      "5": "beperkt: de ruimte voor beleid aanwijzen",
      "6": "alleen gegevensmodel en regelmodel"
    }
  },
  "gegevensuitwisseling": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "4a",
      "4b",
      "5",
      "6"
    ],
    "notities": {
      "6": "alleen gegevensmodel en regelmodel"
    }
  },
  "herleiden": {
    "activiteiten": [
      "1a",
      "1b",
      "1c",
      "1d",
      "1e",
      "1f",
      "1g",
      "2a",
      "2b",
      "2c",
      "3a",
      "3b",
      "3c",
      "3d",
      "5"
    ],
    "notities": {}
  }
};

export const OPEN_PUNTEN: string[] = [
  "De tabel met minimale activiteiten heeft geen kolom per typologie. Het advies volgt alleen uit de aanleiding; de typologie wordt vastgelegd maar verandert het advies niet.",
  "Wat 'beperkt' bij activiteit 5 precies inhoudt, zegt de bron niet verder dan bij het opstellen van wetgeving. De notitie neemt het over zonder het uit te werken."
];

/** De minimale set bij deze aanleiding, of null zonder advies. */
export function advies(aanleidingCode: string | null | undefined): Advies | null {
  return (aanleidingCode && ADVIES[aanleidingCode]) || null;
}

/** De activiteiten waarin de gekozen set afwijkt van het advies (erbij of eraf), in de volgorde van de methode. */
export function afwijkingen(gekozen: readonly string[], aanleidingCode: string | null | undefined): string[] {
  const a = advies(aanleidingCode);
  if (!a) return [];
  const g = new Set(gekozen);
  const v = new Set(a.activiteiten);
  return ACTIVITEIT_CODES.filter((c) => g.has(c) !== v.has(c));
}
