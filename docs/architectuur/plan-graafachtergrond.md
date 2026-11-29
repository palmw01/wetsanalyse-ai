# Plan: thema's in Lex, met de kennisgraaf als eerste

*Stand 29 nov 2026: **geparkeerd**. De keuzes zijn gemaakt (§1 en §10) en de bouw is uitgewerkt in vier PR's (§9),
maar er is nog niets van gebouwd. Pak het weer op bij PR 1. De proefpagina en de mock (losse HTML met WebGL2, buiten de
repo) zijn het startpunt voor `themas/kennisgraaf/`.*

De werkplek krijgt achter het gespreksvlak een rustige 3D-weergave van de kennisgraaf: één wolk per regeling en lijnen
waar regelingen naar elkaar verwijzen. In een leeg gesprek draait hij langzaam. In een gesprek staat hij gedimd stil.
Terwijl Lex een regeling leest, licht die regeling op.

Het is versiering met één functie: je ziet waar in de graaf Lex bezig is. Hij mag nooit de chat vertragen, de
leesbaarheid aantasten of een fout geven. Faalt er iets, dan is er geen achtergrond.

## 1. Besluiten (gebruiker, 29 nov 2026)

| vraag | besluit |
|---|---|
| vorm | een impressie op de echte aantallen: een wolk per regeling, met de grootte naar het aantal knopen, en lijnen naar de echte verwijzingen tussen regelingen. Niet de echte layout van `/graaf`. |
| wanneer zichtbaar | in een leeg gesprek volledig en draaiend; in een gesprek gedimd en stil |
| reageren op Lex | ja: de regeling die Lex leest licht op. Gebouwd ná de achtergrond zelf (PR 4). |
| mobiel | uit |
| uitzetten | per gebruiker, door het thema Rijkshuisstijl te kiezen (§5). Bij `prefers-reduced-motion` staat hij altijd stil. |

## 2. Wat de proef liet zien

Een losse proef (kale WebGL2, ~7.000 punten en ~7.900 lijnen) en een mock van de werkplek, gemeten op een Intel UHD 620
(Chromium, ANGLE/Vulkan), 1280×800:

| stand | hoofdthread | per beeld |
|---|---|---|
| leeg gesprek, 30 fps | 1,5% | 0,06 ms |
| leeg gesprek, 60 fps | 2,0% | 0,05 ms |
| gesprek (gedimd) | 0% | er wordt niet getekend |

De vorm opbouwen kost eenmalig ~130 ms (de krachtlayout over 63 regelingen). De data is 18 KB JSON (~5 KB gzip).
Niet gemeten: het stroomverbruik van de GPU, en machines zonder GPU-versnelling (zie §6).

**De app heeft nog geen donkere modus.** `[data-theme="dark"]` ligt alleen klaar in `globals.css`. De achtergrond leest
zijn kleuren uit de tokens (`--lint`, `--paper`, `--merk-markering`), dus hij werkt licht nu en donker zodra dat thema
komt. De donkere kleuren uit de proef gaan mee, maar zijn nu niet te zien.

## 3. De standen

De achtergrond kent vier standen. De werkplek kiest de stand; de achtergrond kent geen routes en geen gesprekken.

| stand | wanneer | beeld | lus |
|---|---|---|---|
| **rust** | leeg gesprek | volle sterkte, met een waas achter de begroeting | draait (~2°/s, 30 fps) |
| **gesprek** | er staan berichten, er loopt geen beurt | dekking ~30%, achter de berichtkolom nog zwakker | stil: één beeld, daarna niets |
| **beurt** | een beurt loopt | dekking ~60% | draait, en is begrensd (§3a) |
| **uit** | thema Rijkshuisstijl gekozen, mobiel, geen GPU, geen WebGL, geen data | geen canvas; de kopbalk van Rijkshuisstijl | geen |

`prefers-reduced-motion`: alle standen tekenen één beeld en staan stil. Oplichten gaat dan als een directe kleurwissel,
zonder animatie. Een verborgen tab tekent niets.

### 3a. Begrenzing in de stand beurt

Een beurt kan minuten duren (annoteren, regie). De lus draait tijdens een beurt hooguit 60 s. Daarna staat hij stil,
met de oplichting in beeld, tot er een nieuw signaal komt. Na `done` volgt een nagloei van 2 s, en dan de stand gesprek.

## 4. Gedrag per vraagtype

Het uitgangspunt is generiek (zie het principe *generieke componenten*): de achtergrond reageert op **graafsignalen**,
niet op routes. Eén functie, `signalenUit(event)`, vertaalt een SSE-event naar nul of meer signalen:

```
{ soort: "leest" | "gevonden" | "gebruikt", bwb: string[] }
```

- **leest**: Lex haalt nu iets uit deze regeling. De regeling licht volledig op.
- **gevonden**: een zoek- of overzichtsresultaat noemt deze regelingen. Ze lichten zacht op.
- **gebruikt**: het antwoord rust op deze regelingen. Ze gloeien kort na.

Een BWB-id dat niet bij een wolk hoort (een regeling buiten de graaf, een connectorbron) wordt genegeerd. Er lichten
hooguit **vier** regelingen tegelijk op (vier uniforms in de shader). Bij meer kiest de code de vier met de meeste
treffers.

### Welke events een regeling dragen

| event | waar | wat erin zit | signaal |
|---|---|---|---|
| `tool_execution` (phase `start`) | `agent/tool_execution.py:execute_tool` | `doel.bwb_id` of `doel.bron_iri` (`urn:bwb:BWBR…`) van een lees- of zoekaanroep | **leest** |
| `doel` | annotatieketen | het `bwbId` van de bepaling die geannoteerd wordt | **leest** (de hele keten lang) |
| `kandidaten` | onderwerp zonder bepaling, bronselectie | de gevonden bepalingen (met bron-iri) | **gevonden** |
| `overzicht` | overzichtsroute | de regelingen in het overzicht (`bwb_id`) | **gevonden** |
| `sources` | einde van de antwoordketen | de bronnen (`bwb_id`) | **gebruikt** |
| `done`, `error`, gestopt | elke beurt | – | alles uit; na 2 s de stand gesprek |

De frontend leest `tool_execution` nu alleen binnen een reeks (`lib/api.ts`, `isReeksEvent`). Daar komt een eigen
handler bij (`onToolUitvoering`), die alleen de start, de tool en het doel doorgeeft. De bestaande verwerking verandert
niet. Een zoekaanroep zonder regeling (zoeken in de hele graaf) geeft geen **leest**. Wel laat hij de hele graaf één
keer zacht pulseren, zodat je ziet dat Lex zoekt.

### Wat je dan ziet, per vraagtype

| vraagtype (route) | wat Lex doet | wat de achtergrond doet |
|---|---|---|
| **Gewone vraag** ("wanneer is een aanslag invorderbaar?") – centrale agent en antwoordketen | zoekt, leest bepalingen, schrijft het antwoord met een sjabloon | een zoekpuls bij zoeken in alles; de regeling licht op per leesaanroep (bij een vraag over twee wetten springt hij mee); na het antwoord gloeien de gebruikte regelingen na |
| **Annoteren** ("annoteer art. 9 lid 1 IW 1990") – annotatieketen | één bepaling door detectoren, classifier en reviewer | die ene regeling licht op voor de hele keten; de rest staat stil |
| **Overzicht** ("welke artikelen gaan over uitstel?") – overzichtsroute, zonder model | het overzicht deterministisch uit de graaf | de regelingen in het overzicht lichten zacht op, alle vier tegelijk; dit is de vraag waar het beeld het meest zegt |
| **Onderwerp zonder bepaling** – kandidaten | zoekt bepalingen om uit te kiezen | de regelingen van de kandidaten lichten zacht op; na jouw keuze gaat het verder als annoteren |
| **Werkgebied samenstellen** – vraagkaarten (activiteit 1) | een vaste stapmachine, het model stelt voor | geen oplichten (er wordt niet in wettekst gelezen); de stand beurt alleen tijdens een modelstap |
| **Bronselectie per deelvraag** – deelvragen-agent, regie | zoekt bronnen per deelvraag | de regelingen van de gevonden bronnen lichten op (**gevonden**); bij een regie-taak telt elke kindrun mee |
| **Begrippen** – begrippen-agent | leest passages, zoekt een brondefinitie | oplichten alleen als er in de wettekst gelezen wordt (de brondefinitie); voorstellen maken uit bestaande annotaties geeft niets |
| **Vragen óver annotaties of begrippen** – leesroutes | leest Postgres en de projectie, geen wettekst | geen oplichten; alleen de stand beurt |
| **Connectors** (Kamerstukken, rechtspraak, bekendmakingen) | leest een bron buiten de graaf | geen oplichten; zo'n bron heeft geen wolk, en we verzinnen er geen |
| **Lijstcommando's** (`/regelingen`, `/graaf`, …) en `/nieuw`, `/help` | geen beurt, geen model | niets |
| **Fout of gestopt** | – | alles uit, direct de stand gesprek |

## 5. Bouw

### Api: `GET /v1/annotatie/graaf/vorm`

Een nieuw endpoint naast `/graaf`, in `api/app/annotatie_v2.py` met de logica in `api/app/graaf.py`. De bestaande
BFF-route (`frontend/app/api/annotatie/v2/[...pad]`, die `graaf` al doorlaat) maakt het bereikbaar als
`/api/annotatie/v2/graaf/vorm`. Controleer of de proxy `If-None-Match` en `ETag` doorgeeft. Doet hij dat niet, dan
gaat dat mee in PR 1.

```json
{ "schema_versie": 1, "versie": "<hash van de regelingtoestanden>",
  "regelingen": [{ "bwb_id": "BWBR0004770", "citeertitel": "Invorderingswet 1990", "knopen": 784 }],
  "verwijzingen": [["BWBR0024096", "BWBR0004770", 319]] }
```

- Twee aggregaatqueries (knopen per regeling, en verwijzingsparen tussen geladen regelingen), niet de graaf van 35 MB.
- Bewaard per proces onder de `versie`, die al bestaat (`store.digest` over `_toestanden_query`). Gelijktijdige
  verzoeken worden samengevoegd zoals `graaf_json` dat doet. `ETag` is de versie, zodat de browser met `304` niets
  opnieuw ophaalt.
- Een lege graaf geeft `200` met lege lijsten. Is GraphDB onbereikbaar, dan volgt `503` zoals bij `/graaf`. De
  frontend toont dan geen achtergrond.

### Frontend

| bestand | wat |
|---|---|
| `themas/kennisgraaf/vorm.ts` | puur en deterministisch: de krachtlayout over de regelingen, de punten per regeling (budget ~7.000, verdeeld naar het aantal knopen), de lijnen. Getest. |
| `themas/kennisgraaf/vorm.worker.ts` | rekent `vorm.ts` buiten de hoofdthread uit; het resultaat zijn drie `Float32Array`/`Uint32Array` (overdraagbaar). |
| `themas/kennisgraaf/tekenaar.ts` | WebGL2: twee programma's, één VAO, één `draw` per laag. `failIfMajorPerformanceCaveat: true`; `webglcontextlost` en `webglcontextrestored`. Geen afhankelijkheid van React. |
| `lib/graafsignalen.ts` | `signalenUit(event)` (§4). Puur, getest per eventtype, en voor elk thema. |
| `components/werkplek/ThemaSlot.tsx` | de generieke plek achter het gespreksvlak: hij bepaalt de stand (leeg, berichten, loopt de beurt), kiest de kopbalk en laadt de achtergrond van het actieve thema ná de werkplek. |
| `themas/kennisgraaf/Achtergrond.tsx` | het canvas van het thema Kennisgraaf, met `vorm`, de worker en de `tekenaar` hierboven. |
| `lib/api.ts` | `onToolUitvoering` in `SSE_EVENTS` (PR 4) |

De vorm wordt bewaard in IndexedDB onder de `versie` van het endpoint, net als de layoutcache van `/graaf`
(`lib/graaf/cache.ts`). De tweede keer is hij er dus direct.

Kleuren: uit de CSS-tokens, gelezen met `getComputedStyle`, en opnieuw gelezen als `data-theme` verandert. Er staan
geen kleuren in de code.

De begroeting: `WerkplekHeader` krijgt een vorm zonder skyline voor een leeg gesprek met de achtergrond aan, en de
begroeting en de suggesties komen in het gespreksvlak (§10, punt 1).

### Thema's als plug-in

De graafachtergrond wordt geen losse functie maar een **thema**. Een thema bepaalt de sfeer van het gespreksvlak:
de kopbalk en de achtergrond. Licht of donker is een aparte keuze, zodat elk thema in beide werkt. De eerste twee:

| thema | kopbalk in een leeg gesprek | achtergrond | kan het hier? |
|---|---|---|---|
| **Rijkshuisstijl** | de begroeting met de skyline (zoals nu) | geen | altijd; dit is ook de terugval |
| **Kennisgraaf** | de begroeting op de graaf | de 3D-graaf (§3, §4) | alleen met WebGL2 en een echte GPU, niet op mobiel |

**Een thema is een plug-in in de code:** één map `frontend/themas/<id>/`, die zich aanmeldt in een register.

```ts
// frontend/themas/kennisgraaf/thema.ts
export const kennisgraaf: Thema = {
  id: "kennisgraaf",
  label: "Kennisgraaf",
  beschrijving: "De wetten in de kennisgraaf als rustige achtergrond; de regeling die Lex leest licht op.",
  kopbalk: "op-achtergrond",                     // of "skyline"
  achtergrond: () => import("./Achtergrond"),   // lazy: nooit in de hoofdbundel
  kan: () => heeftGpu() && !isSmal(),            // anders valt het thema terug op Rijkshuisstijl
};
```

- **`frontend/themas/register.ts`** somt de thema's op. Een nieuw thema is een nieuwe map plus één regel in het
  register, via een gewone PR. Er is geen api en geen beheer.
- **Eén plek in de werkplek, `ThemaSlot`.** Die rendert de achtergrond van het actieve thema en kiest de kopbalk. Hij
  kent geen graaf. Een thema krijgt een vast contract:

  ```ts
  interface ThemaAchtergrondProps {
    stand: "rust" | "gesprek" | "beurt";  // §3; de werkplek bepaalt de stand
    signalen: Graafsignaal[];             // §4; een thema mag ze negeren
  }
  ```

  Zo blijven de signalen van Lex (`lib/graafsignalen.ts`) generiek. De Kennisgraaf gebruikt ze, Rijkshuisstijl negeert
  ze, en een volgend thema kan er iets anders mee.
- **Terugval.** Geeft `kan()` *nee*, of faalt de achtergrond (geen WebGL, de grafische kaart valt weg), dan toont de
  slot Rijkshuisstijl. De tab Weergave zegt dan waarom: "Op dit apparaat niet beschikbaar: geen grafische versnelling".
- **Het register wordt getest:** de id's zijn uniek, Rijkshuisstijl bestaat altijd, een achtergrond wordt altijd lazy
  geïmporteerd, en elk thema heeft een label, een beschrijving en een voorbeeld.

### Instelling: Persoonlijk › Weergave

Een nieuwe tab *Weergave* in de groep Persoonlijk (`lib/instellingen.ts`) met de thema's als kaarten: een klein
voorbeeld, het label, de beschrijving, en wat het kost ("beweegt in een leeg gesprek"). De keuze licht/donker komt
hier ook, zodra het donkere thema af is.

De keuze wordt bewaard in `localStorage` (`lex.thema`, per browser, zoals de rondleiding), met een try/catch eromheen;
zonder opslag geldt de standaard. De standaard is **Kennisgraaf**, met Rijkshuisstijl als terugval. Bij
`prefers-reduced-motion` staat het beeld stil (§3). Moet de keuze later met de gebruiker mee naar een andere machine,
dan gaat hij naar het account bij de api; het register verandert daar niet door.

## 6. Robuustheid

- **Geen GPU** (VDI, Citrix, oude machines): `getContext("webgl2", { failIfMajorPerformanceCaveat: true })` geeft
  `null` → de stand uit. Dat is de belangrijkste vangrail: zonder GPU rekent de browser WebGL op de CPU.
- **Geen WebGL2, een fout in een shader, de grafische kaart valt weg** → de stand uit. De chat merkt er niets van:
  het canvas heeft `pointer-events: none` en `aria-hidden`, en zit buiten de foutgrenzen van de werkplek.
- **Laden**: de code (~6 KB) en de data laden pas na de werkplek; het rekenen gebeurt in een worker.
  Er is geen blokkade op de eerste weergave.
- **Een verborgen tab, een ingeklapt venster** → er wordt niet getekend (`visibilitychange`).
  Een beurt in een andere tab start de lus niet.
- **Herstellen**: na `webglcontextrestored` wordt de vorm opnieuw geüpload uit het geheugen, zonder opnieuw te
  rekenen.

## 7. Nieuwe import, nieuwe regelingen

- **De data is live.** Een regeling die de importer toevoegt, verschijnt na de herimport vanzelf. Een regeling die
  verdwijnt, verdwijnt ook uit het beeld. Er staat niets in de repo dat bijgehouden moet worden.
- **De versie stuurt de caches.** Pas bij een andere stand van de graaf rekent de browser opnieuw. Dezelfde graaf geeft
  hetzelfde beeld (de layout is deterministisch, met een zaad per BWB-id).
- **Een nieuwe regeling schuift het beeld een beetje.** De krachtlayout is globaal. Voor een achtergrond is dat
  aanvaardbaar; een vaste plek per regeling is niet nodig.
- **Groei.** Het puntenbudget blijft ~7.000, dus de GPU-last groeit niet. Het rekenen groeit kwadratisch met het aantal
  regelingen (200 regelingen ≈ 10× de huidige kosten, ~1 s in de worker), en gebeurt één keer per versie.
- **De graaf is leeg of weg** (een herstart van GraphDB voordat de graafwacht hem vult): het endpoint geeft lege lijsten
  of `503` → de stand uit. Zodra de graaf terug is, geeft de volgende werkplek hem weer.

## 8. Tests

- **vitest** `vorm.test.ts`: deterministisch (dezelfde invoer geeft dezelfde arrays); het budget wordt gerespecteerd;
  een regeling met 0 verwijzingen ligt binnen de rand; een extra regeling geeft een geldige vorm.
- **vitest** `signalen.test.ts`: per eventtype uit §4 het verwachte signaal. Gebruik de bestaande fixtures uit
  `api.dispatch.test.ts`, en vergeet de connectorbron niet (die geeft geen signaal).
- **vitest** de standenmachine (leeg → beurt → nagloei → gesprek; reduced-motion; de grens van 60 s).
- **Playwright**: de werkplek werkt met WebGL uitgeschakeld (terugval op Rijkshuisstijl, geen canvas) en met het thema Rijkshuisstijl gekozen; de tab Weergave wisselt het thema zonder herladen. Op
  mobiele breedte is er geen canvas. Het leeg gesprek met de achtergrond krijgt een screenshot als regressie.
- **pytest**: `/graaf/vorm` (de aggregatie, de cache per versie, de ETag en `304`, een lege graaf, `503`).

## 9. Volgorde

1. **PR 1 – api**: `/graaf/vorm` met tests.
2. **PR 2 – thema's**: het register, `ThemaSlot`, de tab *Weergave* en Rijkshuisstijl als eerste thema. Er
   verandert niets zichtbaars: het huidige uiterlijk wordt een thema.
3. **PR 3 – het thema Kennisgraaf**: `vorm`, de worker en de `tekenaar`, met de standen rust, gesprek en uit, en de
   begroeting op de graaf.
4. **PR 4 – oplichten**: `onToolUitvoering`, `graafsignalen.ts` en de stand beurt.

Daarna één meting op acc: CPU en fps in de drie standen, op een gewone werkplek en op een virtuele werkplek, als die er is.

## 10. Besluiten over de uitwerking (gebruiker, 29 nov 2026)

1. **De begroeting staat op de graaf.** In een leeg gesprek wijkt de kopbalk met de skyline (`WerkplekHeader`, niet
   compact) voor de begroeting en de suggesties, midden op de graaf met een zachte waas erachter. In een gesprek
   blijft de smalle strook. Is de achtergrond uit (thema Rijkshuisstijl, mobiel, geen GPU), dan blijft de kopbalk met de
   skyline zoals nu.
2. **Het wordt een thema, als plug-in** (§5, *Thema's als plug-in*). Een thema omvat de kopbalk en de achtergrond;
   licht of donker is een aparte keuze. De thema's staan in een register in de code en elke gebruiker kiest zelf, in
   een nieuwe tab *Weergave* onder Persoonlijk. Niet onder *Aanpassingen › Plugins*: die gaan over wat Lex doet,
   een thema alleen over het uiterlijk.
3. **Tijdens een beurt draait hij**, hooguit 60 s (§3a).
4. **Tot vier regelingen lichten tegelijk op**, die met de meeste treffers eerst (§4).
5. **Standaard het thema Kennisgraaf.** Niet apart gevraagd; dit volgt het advies. Uitzetten kan per gebruiker (thema Rijkshuisstijl), en zonder GPU gaat hij
   vanzelf uit.
