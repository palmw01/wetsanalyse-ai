# Bronnen en herleidbaarheid — methode 3.0

Dit register hoort bij de skill. M-ID's verwijzen naar oorspronkelijke methodebronnen;
P-ID's hieronder zijn **projectbesluiten**, geen citaten of wetenschappelijke claims.
Bewaarlocaties, versies en hashes: [manifest](../../../../docs/wetsanalyse/bronnen/manifest.json).
De oorspronkelijke bronbestanden worden niet aangepast bij een wijziging van de skill.

## Methodebronnen

| ID | Bron en specifieke vindplaats | Waarvoor gebruikt / beperking |
|---|---|---|
| M01 | Ausems, Bulles & Lokin (2021), *Wetsanalyse*, lokaal boek: h.3 de aanpak in zes stappen (stap 1 werkgebied, stap 2 structuur, stap 3 betekenis en interpretatie, stap 4 valideren, stap 5 uitvoeringsbeleid, stap 6 kennismodel; zie *De zes stappen van het boek*), h.5 §5.5.3 twee soorten uitvoeringsbeleid en §5.5.4 een mogelijke stap 7, h.4 het analyseschema (per klasse: omschrijving, vraag, uitdrukkingswijze, subklassen, relatie met eigen en andere klassen), h.6 en 7 toepassingen | Juridische functies, interpretatie, fragmenten en grammaticale reconstructie. Voorbeelden hebben hun eigen historische context. |
| M02 | Handleiding 1.0 (2023): §3.3 activiteit 1 (deelactiviteiten 1a–1g), §3.4 activiteit 2 (deelactiviteiten a–c; PDF p.33–36, gedrukt p.31–35), §3.5 activiteit 3, §3.6 activiteit 4 | Het werkgebied, de markeerregels en de centrale klasse met samenhang, het valideren; diagrammen controleren naast tekstextractie. Alleen in eigen woorden; niet herpubliceren. |
| M03 | Leidraad 1.0 (2023), tabellen activiteiten/producten, p.17–22 | Afbakening afhankelijk van doel en samenwerking van disciplines. |
| M04 | [Rijksspecificatie](https://minbzk.github.io/wetsanalyse/), publicatieversie 1.0.10 (2024-11-29, commit 5ae93cc; zie `docs/wetsanalyse/wetsanalyse-rijk/BRON.md` en ADR-001 §1), lokaal H2 per klasse; H3 begrippenkader | Bronvelden van dertien gecombineerde labels. H2 Tijdsaanduiding/Plaatsaanduiding bevat expliciete prioriteit; geen algemene voorrang afleiden uit H3. |
| M05 | [WetsTaal 1](https://regels.overheid.nl/standaarden/wetstaal), lokale werkversie 2024-10-18, §4 en §§5–13 | Patronen van rechtsbetrekkingen; onvoltooide onderdelen en voorbeeldinconsistenties niet tot harde regels verheffen. |
| M06 | [Bulles & Van der Hoven](https://regels.overheid.nl/publicaties/doorontwikkelingen-en-voortschrijdend-inzicht-in-wetsanalyse/download), 2024-11-18, §1.4–1.5, §2, §3 | Onderbouwt JAS-keuzes waar de werkversie het analyseschema toelicht (de soorten rechtsbetrekkingen, de plaats van voorwaarden); wat zij aan het JAS toevoegt, staat in de skill wetsuitvoering. Werkversie; [lokale PDF](../../../../docs/wetsanalyse/bronnen/jrm2-2024-11-18.pdf) en [doorzoekbare tekst](../../../../docs/wetsanalyse/bronnen/jrm2-2024-11-18.pages.md), via PNA bewaard; zie manifest. |
| M07 | [Aanwijzingen voor de regelgeving](https://www.kcbr.nl/print-instrument/12640), 3.2, 3.10–3.12, 3.35, 3.60, 4.43, 4.47 | Formulering, ficties/vermoedens, bereik en wetstoelichting. Schrijfrichtlijnen zijn geen mechanische interpretatiemachine. |
| M08 | [An Annotation Language for Semantic Search of Legal Sources](https://aclanthology.org/L18-1177/), 2018, annotatieschema en evaluatie, p.1096–1100 | Onderscheid talige signalen en juridische betekenis; annotatievragen contextueel beoordelen. |
| M09 | [Deciphering disagreement in the annotation of EU legislation](https://link.springer.com/article/10.1007/s10506-024-09423-9), annotatieproces, disagreement en discussion | Gescheiden beoordeling, adjudicatie, interpretatieruimte en beperkingen van agreement-metingen. |
| M10 | [W3C Web Annotation Data Model](https://www.w3.org/TR/2017/REC-annotation-model-20170223/), §4.2.4 Text Quote Selector en §4.2.5 Text Position Selector | Exact citaat/context/positie; posities zijn versiegevoelig. Geen reden om de bestaande ankers te vervangen. |
| M11 | [NL-SBB 1.0](https://docs.geostandaarden.nl/nl-sbb/nl-sbb/), §§ Definitie, Uitleg, Toelichting, Voorbeeld; Forum Standaardisatie: pas-toe-of-leg-uit sinds 1 jan 2026 | Rol van definitie (`skos:definition`), uitleg in eenvoudige taal (`rdfs:comment`), toelichting (`skos:scopeNote`), voorbeeld (`skos:example`) en bron (`dct:source`). |
| M12 | [Schrijven op B1-niveau – Rijksoverheid/Direct Duidelijk](https://www.communicatierijk.nl/vakkennis/rijkswebsites/aanbevolen-richtlijnen/taalniveau-b1) | Korte zinnen, actieve vorm, bekende woorden, vaktermen uitleggen, voorbeelden. Richtlijn, geen meetbare norm: de drempels zijn projectkeuzes. |
| M13 | [TOOI – Thesauri en Ontologieën voor Overheidsinformatie](https://standaarden.overheid.nl/tooi), waardelijsten rwc_ministeries_compleet (versie 6) en scw_toplijst (versie 1), CC0 | Vaste URI's voor ministeries en thema's; snapshots in `tools/bwb-import/app/tooi_ministeries.json` en `api/app/tooi_themas.json`, met bron en datum. |
| M14 | Expertisecentrum BRM Belastingdienst, tabel *soorten zoekvragen* bij de bronselectie (intern, lokaal bewaard, zie manifest) | Vier zoekvragen vanuit een gebeurtenis: bestaansrecht, rechtsgeldigheid, rechtsgevolgen en nadere invulling. Alleen in eigen woorden in de skill; niet herpubliceren. |
| M15 | Gevalideerd praktijkwerk van een uitvoeringsorganisatie over betalingstermijnen en invorderbaarheid: een begrippenbibliotheek, een afleidingsregelbibliotheek en de bijbehorende wetsanalyse (activiteit 1 tot en met 4), export van oktober en november 2026; lokaal bij de eigenaar, niet in deze repo en nog niet in het manifest | Hoe een team de methode toepast in activiteit 3 en 4: de werklijst, het ja/nee-begrip, het waardebereik, kleine regels, de voorbeeldtabel. Eén analyse, geen norm; alleen in eigen woorden. Vergelijking met Lex: `docs/architectuur/plan-lessen-termijnen-bibliotheek.md`. |
| M16 | Lokin (2018), *Wendbaar wetgeven: de wetgever als systeembeheerder*, proefschrift VU, Boom juridisch: §3.2.3 materiële structuur (soorten rechtsnormen en afleidingsregels, ficties, begripsbepalingen, opsommingen, verwijzingen, derogatie), §3.3 rechten, plichten en bevoegdheden (Hohfeld, uitdrukkingswijzen), §4.3 taalmodel, bijlagen B (gedachtewisseling over art. 6–11 Awr), C (rechtsbetrekkingen in hoofdstuk II en III Awr) en F (analyse van de Aanwijzingen). Lokaal bewaard, zie manifest | De voorloper van het JAS: leesregels en voorbeelden waar het boek zwijgt. Waar het boek (M01) iets anders zegt, gaat het boek voor. Auteursrecht bij de auteur en Boom; de VU-portal staat alleen eigen studie of onderzoek toe. Alleen in eigen woorden. |

## De zes stappen van het boek

Het boek (M01 h.3) beschrijft Wetsanalyse in zes stappen. De Handleiding (M02) en de Leidraad (M03) werken met
activiteiten. Deze tabel zegt waar elke stap in deze skill zit, en wat erbuiten valt.

| Stap in het boek (M01 h.3) | In deze skill | Waar |
|---|---|---|
| 1. Bepalen van het werkgebied | Activiteit 1, werkstroom A, met het juridisch scenario (1c, 1e) | [werkgebied](werkgebied.md), [deelvragen en bronnen](deelvragen-en-bronnen.md), [juridisch scenario](juridisch-scenario.md) |
| 2. Zichtbaar maken van de structuur (het JAS) | Activiteit 2a–2c, werkstromen B en C | [fragmentgrenzen](markeren-fragmentgrenzen.md), [klassenreferentie](jas-klassen-referentie.md), [relaties](relaties.md) |
| 3. Vastleggen van de betekenis: a begrippen, b regels, c interpretatie, d jurisprudentie | Activiteit 3a (werkstroom D) en 3b (werkstroom F); de interpretatiekeuzes in het analyseprotocol (jurisprudentie noemt de skill daar niet apart) | [begrippen](begrippen.md), [afleidingsregels](afleidingsregels.md), [analyseprotocol §3](analyseprotocol.md) |
| 4. Valideren: review, concrete voorbeelden, juridische scenario's | De review door de jurist, voorbeelden bij een begrip, de voorbeeldtabel bij een regel en het naspelen van het juridisch scenario (4a) | [analyseprotocol §5](analyseprotocol.md), [afleidingsregels](afleidingsregels.md), [juridisch scenario](juridisch-scenario.md) |
| 5. Signaleren van ontbrekend uitvoeringsbeleid | Het open punt *ontbrekend uitvoeringsbeleid*, met de vorm die het nodig heeft | [afleidingsregels](afleidingsregels.md), *Wat open blijft* |
| 6. Opstellen van het kennismodel: begrippen, feitmodel, regelmodel, procesmodel | Buiten deze skill. De begrippen gaan als NL-SBB-begrippenkader de graaf in; de afleidingsregels staan in natuurlijke taal, niet in RegelSpraak; een feitmodel en een procesmodel maakt het platform niet | [platform](platform.md) |

De stappen lopen in de praktijk door elkaar en worden telkens op een klein deel van de wetgeving toegepast (M01 h.3).
Het boek oppert een stap 7, het terugkoppelen van bevindingen aan de wetgever (M01 h.5 §5.5.4). Dat is een
ontwikkelpunt van de auteurs, geen stap van de methode. Deze skill zegt al bij een interpretatiekeuze of zij naar het
beleid of naar de wetgever gaat ([afleidingsregels](afleidingsregels.md), *Wat open blijft*).

## Beslisregister: van bron naar instructie

| Regel | Skillonderdeel | Basis | Eigen keuze / afwijking |
|---|---|---|---|
| P01 | Analyseprotocol §1 | M01 h.3 stap 1 en stap 2; M03 tabellen activiteiten/producten (p.17–22) | Vast Markdown-contract, B/N/E/R-ID's en expliciete peildatum. |
| P02 | Analyseprotocol §2 | M01 h.7, bespreking Awb 2:9 en2:10; M07; M08 | Grammatica als expliciete voorafgaande controle; geen nieuwe parser vereist. |
| P03 | Analyseprotocol §3; verwijzingen | M01 h.3 stap 3, onderdelen c (interpretatie) en d (jurisprudentie); M07 4.43/4.47 | Materiële keuzes en onzekerheid in een afzonderlijk beslisregister. |
| P04 | Fragmentgrenzen | M02 §3.4 activiteit 2, deelactiviteit a; M01 h.4 (uitdrukkingswijze per klasse) en h.7 | Normeenheid, letterlijk fragment en semantisch element apart vastleggen; geen contextloze woordregels. |
| P05 | Samenloop | M04 H2:107 en H2:116 (voorrang van tijd en plaats), H2:71 (vaste waarden in een afleidingsregel zijn parameters), H2:98 (operator); M02 §3.4 activiteit 2, deelactiviteit b (overlappende markeringen); M01 h.4 §9–10 (wachttijd van 104 weken) en h.7 (Awb 2:10, termijn en getal apart; Awb 2:11 en 2:19, een afgeleid tijdstip is een afleidingsregel) | Eerdere veralgemening van H3 ingetrokken; overlap en alternatieven apart behandelen. Een termijn die een handeling, recht of plicht begrenst, is één Tijdsaanduiding; leidt de zin uit de termijn een tijdstip af, dan is er een Afleidingsregel met de duur als eigen Tijdsaanduiding (*verbijzondert parameter*), "na"/"voor"/"later" als Operator en de termijn als afgeleid tijdstip (*verbijzondert variabele*). Besluit van de eigenaar, 29 nov 2026; de grens tussen beide gevallen is een projectkeuze. |
| P06 | Verwijzingen volgen | M01 h.3 stap 1 (werkgebied); M04 H2:125 (delegatie) en H2:134 (brondefinities) | Relevantiegestuurde wachtrij; startbudget 20 passages; geen vaste dieptecap. Budget is niet uit een bron afkomstig. |
| P07 | Zorgvuldig duiden van rechtsbetrekking en rechtsfeit ([relaties](relaties.md)) | M01 h.4, rechtsbetrekking en rechtsfeit (subklassen); M06 §3 | De dertien JAS-labels blijven. Een onderbouwde immuniteit blijft staan; één passage zonder sanctie maakt een verplichting niet zwak; niet elke handeling is een rechtshandeling. Tot 13 nov 2026 heette deze regel *JRM-verrijking*; wat over het JRM ging, staat nu in de skill wetsuitvoering (JP05). |
| P08 | Toetsen met praktijkvoorbeelden ([analyseprotocol §5](analyseprotocol.md)) | M01 h.3 stap 4 (review, concrete voorbeelden) en stap 5 (ontbrekend beleid signaleren); M02 §3.6 activiteit 4, deelactiviteit b (voorbeeldreeksen) en §3.7 | Een review, praktijkvoorbeelden en bij een afleidingsregel een voorbeeldreeks; minstens een normaal geval en een grensgeval, herkenbaar als hypothetisch; de uitkomst herleid tot normen en bronnen. Ontbrekend beleid is een eigen soort open punt. Geen dekkingsclaim over alle denkbare gevallen. Het naspelen van het juridisch scenario is de vierde manier (P25); de akte en de vier gevallen per beslispunt van het JRM staan in de skill wetsuitvoering (JP06). |
| P09 | Kwaliteit en review | M09; M08; verder projectkeuze | Rubriek, blokkerende kritieke fouten, 24 casussen, familie-split en drie herhalingen zijn projectkeuzes. |
| P10 | Bronverankering | M10 §4.2.4 en §4.2.5; bestaand Anker-contract (projectkeuze) | Bestaande offsets/context/hash behouden; versie apart in document vastleggen. |
| P11 | Runtimeprotocol | P02–P05, P09; projectkeuze (de huidige beperkte API) | Compacte secties genereren naar prompts; ontbrekende context melden, geen brononderzoek veinzen. |
| P12 | Agentimport | P01–P11; projectkeuze | Selectie per bestaande rol, stabiele sectie-ID’s, generatie, hashes en technische logging; geen uitbreiding van tools of uitvoercontracten. |
| P13 | Werkgebied samenstellen in het gesprek (graph-qa, PLAN spoor F) | M03 (Leidraad 1.0) §2.2 startactiviteit a en §2.4 activiteit 1 (p.5–11); M02 (Handleiding 1.0) §3.3 deelactiviteiten 1a–1g | Volgorde naam → aanleiding, context, doel → analysevraag → praktijkvoorbeeld → deelvragen → wat erbuiten valt → bronnen (1f: bronnen pas na vraag en deelvragen). De vaste lijsten van aanleidingen en doelen staan in eigen woorden in [startactiviteiten.json](startactiviteiten.json) (P27). Het juridisch scenario van 1c en 1e hoort bij deze skill (P25, besluit 7 dec 2026, dat het besluit van 13 nov 2026 herziet); de intake van het platform zet het scenario sinds 7 dec 2026 vóór de deelvragen (P26), met de gebeurtenis als eigen veld. Startactiviteit b en c sinds G8 (P27); d (het team) bewust niet. |
| P14 | Deelvragen en bronnen (graph-qa, deelvragen-agent en intake, PLAN spoor F3) | M02 (Handleiding 1.0) §3.3 deelactiviteiten 1d–1g; M03 §2.4 activiteit 1 | Wat een goede deelvraag is, splitsen en samenvoegen, van deelvraag naar bronnen (lidniveau, verwijzingen één stap) en dekking, in eigen woorden. Dekking = een bron om te analyseren (1g). Begrippen horen bij het werkgebied, niet bij een deelvraag (M04 H3: het begrippenkader gaat over het hele scenario); sinds spoor K telt een begrip niet meer mee in de dekking per deelvraag. |
| P15 | Begrippen (graph-qa, begrippen-agent, PLAN spoor D/F3) | M04 H3 begrippenkader; M01 h.3 stap 3, onderdeel a; NL-SBB 1.0; ADR-003, ADR-004 | Begrip = analyse-uitkomst; herkomst letterlijk > samengesteld > geformuleerd; voorbeelden op een overgenomen definitie, of op de voorgestelde, die vervallen als die niet of anders wordt overgenomen (B-6, 16 nov 2026); relaties met type en richting. De drempels en de volgorde zijn projectkeuzes van de begrippenketen. **Afwijking van M01:** het boek legt bij een begrip ook de soort en een verdieping van de klasse vast (het type rechtsbetrekking of rechtsfeit). Hier krijgt een begrip geen JAS-klasse en geen begripstype: het begrip volgt het slanke NL-SBB-profiel (ADR-003), en de klasse blijft bij de markeringen waarop het rust. Besluit 13 nov 2026. |
| P17 | Zoekvragen bij de bronselectie ([zoekvragen-bronselectie](zoekvragen-bronselectie.md), graph-qa bronnenrun, PLAN spoor F) | M14; M02 deelactiviteit 1f; P06 | De gebeurtenis in de term van de wet als vertrekpunt, de vier zoekvragen als keten vanaf de grondslag, één zoekvraag per kandidaat als label. Projectkeuzes: het platform herkent de zoekvragen zonder model, met tekstsignalen en verwijzingen in de graaf (een voorstel, geen kwalificatie); de koppeling zoekvraag → rol is een vuistregel; de analist kiest de gebeurtenis. |
| P19 | Opbouw van de skill (sinds skillversie 3.0) | Aanbevelingen voor Claude-skills (progressive disclosure, werkstromen met checklists, voorbeelden); P11–P12; projectkeuze | `SKILL.md` kiest de werkstroom per activiteit; de protocollen en voorbeelden staan in references; de runtime-secties blijven byte-gelijk tot een meting een wijziging onderbouwt. De voorbeelden zijn een illustratie van de werkwijze, geen referentieset. |
| P16 | NL-SBB-velden en uitleg in B1 (graph-qa, begrippen-agent, PLAN spoor I) | M11; M12; ADR-003 | Een slank begrip (term, definitie, uitleg, toelichting, voorbeelden). De uitleg op B1 met toetsen in code (`begrip_b1`): ≤ 20 woorden per zin, ≤ 5 zinnen, lijdende vorm, moeilijk woord (eigen lijst), onverklaarde vakterm, herhaalde definitie. Drempels en woordenlijst zijn projectkeuzes; een treffer is een aandachtspunt, geen weigering. |
| P25 | Het juridisch scenario ([juridisch scenario](juridisch-scenario.md)) | M01 h.3 stap 4, onderdeel b; M02 §3.3 activiteit 1, deelactiviteiten c en e, §3.4 activiteit 2, deelactiviteit c, §3.5 activiteit 3, deelactiviteit c, §3.6 activiteit 4, deelactiviteit a; M03 tabellen activiteiten/producten (p.17–22) | Het scenario is een stap van de methode Wetsanalyse: één pad van één persoon, eerst het happy scenario, de controle deelvraag ↔ gebeurtenis in twee richtingen, het markeren vanaf de eerste gebeurtenis, aanvullen en naspelen. De vaste vorm van een stap (toestand ervoor, rechtsfeit, rechtsgevolgen, toestand erna) in JAS-termen: een toestand is een verzameling rechtsbetrekkingen, een rechtsgevolg is de relatie creëert, wijzigt of beëindigt (ADR-011), geen eigen element. S-ID's voor scenario en stap zijn een projectkeuze. Aktes, het rechtsgevolg als eigen element en juridisch relevante feiten blijven bij de skill wetsuitvoering. Besluit van de eigenaar, 7 dec 2026. |
| P26 | Lex stelt het juridisch scenario op in de intake (graph-qa `agent/scenario_opzet.py`, G10c) | M01 h.3 stap 4, onderdeel b; M02 §3.3 activiteit 1, deelactiviteit c | Het scenario komt in de intake na het praktijkvoorbeeld en vóór de deelvragen (besluit V1, 7 dec 2026). Lex stelt alleen de stappen op (gebeurtenis, moment, soort) en het rechtssubject; toestanden en rechtsgevolgen volgen later. Een datum, bedrag, termijn of getal dat niet in het praktijkvoorbeeld staat, haalt de code eruit en wordt een vraag; een variant verzint Lex niet. De methodesectie `scenario` is de methode van de agentrol `intake` (methodeversie 3.1). Projectkeuze, met een meting. |
| P27 | Aanleiding, doel, typologie en de minimale set activiteiten (startactiviteiten a–c, [startactiviteiten.json](startactiviteiten.json), G8; gegenereerd door `tools/graph-qa/scripts/genereer_startactiviteiten.py` naar de api, graph-qa en de werkplek) | M03 (Leidraad 1.0) §2.2 startactiviteiten a–c en h. 3 (tabel met minimale activiteiten per aanleiding) | De lijsten en de tabel in eigen woorden. Het advies volgt uit de aanleiding alleen: de tabel heeft geen kolom per typologie, dus de typologie wordt vastgelegd maar verandert het advies niet (projectkeuze, open punt). Waar de tabel niet eenduidig is, staat een `open_punt` bij de aanleiding. Lex stelt de set niet vast: het advies is een voorstel, de jurist neemt het over of wijkt af met een reden per activiteit. |
| P21 | Welke formulering krijgt wat, en de dekking per klasse (api `dekking`, werkplek tab Elementen; plan begrip per formulering) | M01 h.3 stap 3a–3b, h.4 punt 16, h.6, h.7; M02 §3.4.2c, §3.5.1–3.5.2; M03 hoofdactiviteit 2–3 | Elke geclassificeerde formulering krijgt een begrip, behalve de voorwaarde (omschrijving bij haar drager) en de brondefinitie (definitie van een begrip); per klasse in `begripverwachting.json`. Een voorwaarde telt als verwerkt zodra een relatie (ADR-011) haar aan een drager hangt; een element zonder relatie is een signaal, geen stand. Plaatsaanduiding is een projectkeuze (geen voorbeeld in de bron). "Geen eigen gegeven" is geen afwijsreden (M03 hoofdactiviteit 3a). Een tussenresultaat zonder eigen formulering krijgt een begrip (M01 §2.2.2, h.6; M02 §1.2); dat het op de markering van de afleidingsregel rust (koppelrol `afgeleid`), is een projectkeuze die de grondslag uit M03 (analyseresultaat 17) vastlegt. |
| P22 | Afleidingsregels maken (deelactiviteit 3b, [afleidingsregels](afleidingsregels.md)) | M01 §2.2.2, h.3 stap 3b en stap 5, h.5 §5.5.3 (beleidsregel, intern beleidsdocument, werkinstructie), h.6, h.7; M02 §1.2, §3.5.2b; M03 hoofdactiviteit 3 en analyseresultaat 17; M04 H2 *Afleidingsregel*, *Operator*, *Tijdsaanduiding*, *Parameter* | Soorten (reken-, beslis-, specialisatieregel), één uitvoer, een begrip "bepalen …", tussenresultaten als begrip, operatoren bij een formulering, de parameter in de regel en de waarde als eigen begrip. Eén beslistabel per uitvoer, de grondslag op de formulering van het afgeleide begrip als er geen Afleidingsregel-markering is, en de vorm van een open punt zijn projectkeuzes die de bron volgen. De gaten van een regel (`regelgaten.json`, *Wat een regel mist*) volgen ADR-018 bijlage A §4.2; hun codes en plek zijn projectkeuzes. De operatoren waarmee het platform een voorbeeld narekent (`operatoren.json`, *Narekenen met de operatoren*) volgen M01 h.6 en M04 H2 *Operator*; de taalpatronen, de codes en dat het platform alleen deze rekent, zijn projectkeuzes. Bij ontbrekend uitvoeringsbeleid de vorm noemen (beleidsregel of intern document) volgt M01 h.5 §5.5.3; dat de analist die vorm alleen signaleert en het beleid haar kiest, is een projectkeuze. |
| P28 | Elke formulering landt, en een waarde is geen eigen begrip ([begrippen](begrippen.md), *Welke formulering krijgt wat*; `begripverwachting.json` veld `ook_waarde`; api `dekking`, koppelrol `waarde`; plan begrippen uit markeringen) | M01 h.3 stap 3a, h.4, h.6; M02 §3.5; M03 tabellen activiteiten/producten (p.17–22) | Een variabelewaarde, een parameterwaarde als getal of bedrag en een kale duur landen als waarde bij een begrip in plaats van als eigen begrip (besluit V1, 10 dec 2026): de bron werkt zulke begrippen niet uit. Twee maten in de dekking, landing en begrip af, in plaats van alleen "gekoppeld aan een geaccordeerd begrip" (besluit V2). Een voorwaarde telt pas als bij haar drager als de drager zelf geland is. Projectkeuzes die de bron volgen. |
| P23 | Wat de praktijk toevoegt aan begrippen en afleidingsregels ([begrippen](begrippen.md), *Wat de praktijk aan een begrip toevoegt*; [afleidingsregels](afleidingsregels.md), *Ontleden in kleine regels* en *Toetsen met een voorbeeldtabel*; [markeringslijst](markeringslijst.md), het rekenvoorbeeld; [voorbeelden](voorbeelden.md), voorbeeld 5) | M15, de begrippagina's, de regelpagina's en het werkbestand van activiteit 3; M01 §2.2.2, h.3 stap 3a en stap 4, h.6; M02 §1.2 en §3.6; voor het rekenvoorbeeld in de bron alleen M15, verder projectkeuze (het boek, de handleiding, de leidraad en het JAS bespreken geen rekenvoorbeeld in een bron, alleen het concrete voorbeeld dat de analist zelf maakt) | Een voorwaarde die iets afleidt, wordt een eigen regel met een ja/nee-begrip; een werklijst vóór de begrippen; het waardebereik bij een variabele of parameter; de naam van een kenmerk noemt zijn object; een voorbeeldtabel met een oordeel over de invoer en over de uitkomst; een rekenvoorbeeld in beleid draagt begrippen en toetst de regel (de annotatieketen past dat toe zonder model, graph-qa `agent/jas_pipeline/voorbeeld.py`). Het waardebereik en de klasse op het begrip zijn nog geen veld in het platform (P15 staat open). De praktijk wijkt op drie punten af die hier niet zijn overgenomen: geen operatorbegrippen, geen begrip voor een rechtsbetrekking, en een termijn als parameter én tijdsaanduiding. Sinds 29 nov 2026 (P05) krijgt de duur binnen een afleidingsregel wel een eigen element, als Tijdsaanduiding en niet als Parameter. |
| P18 | Relaties tussen markeringen ([relaties](relaties.md), catalogus `relaties.json`, ADR-011) | M01 h.4 per klasse; M02 deelactiviteit 2c; M04 H2; M05; M06 | Relaties horen bij activiteit 2 (2c). De rollen en verbanden komen uit de methode; codes, leesvormen, richting en drager zijn projectkeuzes. Een plaatsaanduiding verbijzondert net als een tijdsaanduiding een parameter of variabele (M01 h.4 §13; `verbijzonderingen`). Wat de bron per klasse *altijd* verwacht, staat als `verwacht` in de catalogus; daaruit volgt wanneer een diagram sluitend is (M01 h.4 *Relatie met andere klassen*; M02 p. 33–35). `onderdeel`, `uitzondering_op` en `toepassing` zijn projecttypen, de laatste twee alleen waar de tekst ze uitdrukt. Een impliciete partij is alleen een Rechtssubject en alleen door de jurist; relaties tussen afleidingsregels en waarden op een lijn horen bij activiteit 3b. |
| P20 | De prompts van de annotatieketen (graph-qa `agent/jas_pipeline/classificatie.py` en `review.py`) | M04 H2:53 (een rechtsfeit heeft een rechtsgevolg), H2:107 en H2:116 (voorrang van tijd en plaats); ADR-001; projectkeuze | De systeemprompts van classifier en reviewer staan in code, niet in deze skill. Ze dragen een paar methoderegels uit de bron en noemen de publicatieversie van het JAS (1.0.10, zie M04). De klasseduiding zelf komt wel uit deze skill (`agent/jas_klassen.py`). Een wijziging van die prompts is een wijziging van de annotatieketen en vraagt een annotatiemeting. |
| P24 | Leesregels uit de Aanwijzingen en uit Lokin ([fragmentgrenzen](markeren-fragmentgrenzen.md), *Opsommingen en getallen*, *Voorwaarden die je makkelijk mist*, *Gelijkstellingen en ficties*; [relaties](relaties.md), *Zorgvuldig duiden*; [verwijzingen volgen](verwijzingen-volgen.md), *Impliciete verwijzingen*; [afleidingsregels](afleidingsregels.md)) | M07 Ar 2.47, 3.10, 3.11, 3.12, 3.32, 3.35, 3.60 en 5.17; M16 §3.2.3.2–3.2.3.4, §3.3.2, §3.3.3 en §4.3; M01 h.4 §4.2.2 en §16 | De grens tussen brondefinitie (in een definitieartikel) en specialisatieregel (in een gewoon artikel) bij "wordt aangemerkt als", "wordt geacht" en "wordt gerekend tot" is een projectkeuze; het boek zegt alleen iets over het definitieartikel. Een onduidelijke fictie of opsomming wordt een open punt (projectkeuze). De vuistregel tijd-of-voorwaarde komt uit M16 (naar Brouwer) en is een hulpmiddel, geen regel. De annotatieketen volgt: de detectoren `afleiding` (*wordt gerekend tot*) en `voorwaarde` (omgekeerde zin, *bij* + handeling), en de begrippenketen (*wordt gerekend tot* als inclusie of uitsluiting); een annotatiemeting volgt op acceptatie (P20). |

## Hoe je dit register leest

- Elke reference in deze skill begint met een regel *Grondslag* die naar codes in dit register wijst.
- Een P-regel noemt in de kolom *Basis* de bron met de plek erin (hoofdstuk, stap, paragraaf, activiteit of regel),
  of zegt dat het een projectkeuze is. `tools/graph-qa/tests/test_methodebronnen.py` toetst beide.
- Het boek (M01), de readers (M02, M03, M14), de werkversie (M06) en het praktijkwerk (M15) staan niet in deze repo; ze staan hier alleen in
  eigen woorden.

## Onderhoud

Bij iedere inhoudelijke wijziging: pas de betrokken P-regel aan, vermeld bron + sectie
of markeer het als projectkeuze, verhoog de methodeversie bij betekeniswijziging en
regenereer het runtimeprotocol. Controleer de regressies en beoordeel geraakte voorbeelden
opnieuw. Een SHA-wijziging vereist controle van het nieuwe bronexemplaar; gebruik geen
stil bijgewerkte webpagina onder een oude versieaanduiding.

## Historie

**Het juridisch scenario hoort bij wetsanalyse (7 dec 2026): P08, P13, P25.** De eigenaar heeft het besluit van
13 nov 2026 herzien dat het scenario bij de skill wetsuitvoering legde. Boek en Handleiding gebruiken het scenario als
stap van de methode (1c, 1e, het omslagpunt in activiteit 2, 3c en 4a); in een skill die aan geen rol gekoppeld was,
viel die stap weg, en daarmee het verband tussen deelvraag en gebeurtenis. Nu: de reference
[juridisch scenario](juridisch-scenario.md), een rij in de router, het scenario in de checklist van A, in §C, in E en
bij *Grenzen*, in het werkgebied, het analyseprotocol §5, het sjabloon (S-ID's) en de kwaliteitsrubriek. De grens met
wetsuitvoering ligt nu bij de akte, het rechtsgevolg als eigen element en het juridisch relevante feit. Buiten de
methodemarkers; de methodetekst per rol is niet gewijzigd. Skillversie 4.2. Plan:
`docs/architectuur/plan-methode-gaten.md`, G10a.

**Lokin (2018) naast de skill (1 dec 2026): M16, P24.** Het proefschrift *Wendbaar wetgeven* is als bron toegevoegd en
naast de skill gelegd (h.3, h.4, bijlagen B, C, F). Het verwijst vaak naar de Aanwijzingen (M07), die we al hadden. Nu
in de skill: ficties ("wordt geacht" onweerlegbaar, "wordt vermoed" weerlegbaar, Ar 3.10) en gelijkstellingen als
specialisatieregel buiten een definitieartikel; "voor zover" als "in de mate dat" (Ar 3.11); "of" in een opsomming
sluit gelijktijdigheid niet uit, en limitatief tegenover niet-limitatief (Ar 3.12, 3.60); voorwaarden zonder
voegwoord; de vuistregel tijd of voorwaarde; immuniteit na een vervaltermijn, de plicht uit een uitgeoefende
bevoegdheid en vergunning, ontheffing, vrijstelling en erkenning (Ar 5.17); impliciete verwijzingen via Awb-termen,
regelend recht en derogatie. De annotatieketen en de begrippenketen zijn in dezelfde stap bijgewerkt (P24). Buiten de
methodemarkers; geen meting van Lex nodig voor de skill, wel een annotatiemeting voor de detectoren.

**Input van een collega naast het boek (1 dec 2026): M01, P22.** Een samenvatting van het boek en het JRM door een
collega is naast de bronnen gelegd. Wat erin klopte en de skill niet zei: het boek kent zes stappen, niet vijf (stap 6
is het kennismodel), en het valideert in stap 4 ook met juridische scenario's. Nu: de tabel *De zes stappen van het
boek*, stap 6 expliciet buiten scope bij *Grenzen*, en een zin in §C dat het boek met scenario's valideert en dat dat
in dit platform de skill wetsuitvoering is. Uit h.5 §5.5.3: bij ontbrekend uitvoeringsbeleid de vorm noemen
(beleidsregel of intern beleidsdocument; een werkinstructie is geen uitvoeringsbeleid). Niet overgenomen, omdat het de
bronnen tegenspreekt: een brondefinitie als definitie uit een externe bron (M01 h.4 §16: een definitie in de wetgeving
zelf). Buiten de methodemarkers; geen meting van Lex nodig. Skillversie 4.1.

**Het diagram sluitend (30 nov 2026): P18.** Naast de bron gelegd: de handleiding begint het diagram bij de
rechtsbetrekking die bij een gebeurtenis hoort, neemt de verbanden van de niet-centrale formuleringen mee en laat alleen
formuleringen meedoen die aan een centrale klasse hangen (M02 p. 33–35); het boek zegt per klasse welk verband er altijd
is en welk vaak (M01 h.4). De skill noemde per centrale klasse een checklist zonder dat onderscheid (wie een rechtsfeit
verricht stond als eis, het tijdstip van een rechtsfeit en wat een voorwaarde toetst niet), niets over de niet-centrale
klassen en niets over een markering die nergens aan hangt. Nu: `relaties.md` §*Wanneer is een diagram sluitend* en de
lijst `verwacht` in de catalogus, die de api gebruikt voor wat een diagram als ontbrekend noemt. Buiten de
methodemarkers; geen meting van Lex nodig. Daarna, dezelfde dag: de maat per bepaling (gaten en losse markeringen;
M02 p. 36, M03 p. 12) en de afhandeling van een gat, met het open punt *gat in de annotatie* als besluit dat de tekst het
verband niet draagt. En een type dat de catalogus miste: een rechtssubject staat in relatie tot rechtsobjecten (eigenaar,
houder; M01 h.4 §1), `betrokken_object`.

**Skill naast boek en handleiding, tweede ronde (30 nov 2026): P05, P18.** Een ruimere toets (de uitdrukkingswijzen
van H2 en de geclassificeerde formuleringen van M01 h.4, h.6 en h.7 langs de keten) liet zien wat het boek doet en de
skill niet zei: "voor zover" leidt een voorwaarde in (M01 h.7); de propositie in een voorwaardelijke bijzin is een
ja/nee-variabele en een handeling daarin een rechtsfeit (M01 h.7); de onderdelen onder "bevat ten minste:" zijn
voorwaarden (M01 h.4 §5); in de nihilstelling is "ten minste op nihil gesteld" een voorwaarde (M01 h.6); "het bij
regeling vastgestelde bedrag" is delegatiebevoegdheid én parameter, en "bij of krachtens de wet worden voorgeschreven"
een delegatie (M01 h.6, h.7); een leeftijd en wat "als tijdstip geldt" zijn tijdsaanduidingen (M01 h.4 §12, h.7); de
plaatsaanduiding verbijzondert een parameter of een variabele (M01 h.4 §13), ook in de catalogus. Voorgelegd, omdat
het boek zichzelf tegenspreekt: of "niet" bij een ja/nee-variabele in de markering hoort. De methodemarkers zijn
byte-gelijk.

**Skill naast boek en handleiding (29–30 nov 2026): P05, P22.** De klassenreferentie, de fragmentgrenzen, de
markeringslijst, de afleidingsregels en voorbeeld 1 zijn naast het boek, de handleiding en de leidraad gelegd. Hersteld:
de duur binnen een afleidingsregel is een eigen Tijdsaanduiding, met "na" als operator, en voorbeeld 1 (Iw 1990 art. 9
lid 1) heeft nu een afleidingsregel (besluit van de eigenaar); een termijn kan ook als voorwaarde werken (M01 h.4
§4.2.2); de nihil- en maximumstelling als afleiding (M01 h.6); "met uitzondering van" als operator in een berekening
(M01 h.6); "wordt mede verstaan" en de aanhef van een definitieartikel komen uit het boek (M01 h.4 §16); een gebonden
bevoegdheid ook met "moeten" (M01 h.4 §4.2.2). De tekst tussen de methodemarkers en de drie bronvelden per klasse zijn
byte-gelijk, dus de vingerafdrukken van de rollen bewegen niet; de toelichting per klasse (`agent/jas_toelichting.py`,
de tool `jas_klasse_opvragen`) verandert wel. De annotatieketen volgt in een eigen stap.

**Lessen uit gevalideerd praktijkwerk (24 nov 2026): P23, M15.** Begrippen, afleidingsregels, de markeringslijst, het
analyseprotocol, de kwaliteitsrubriek en de voorbeelden zijn aangevuld met wat een team in de praktijk doet: de werklijst,
het ja/nee-begrip, het waardebereik, kleine regels en de voorbeeldtabel. De tekst tussen de methodemarkers is
byte-gelijk, dus de methodeversie blijft 3.0 en er is geen meting nodig. Wat het gedrag van Lex wél zou veranderen, staat
als voorstel in `docs/architectuur/plan-lessen-termijnen-bibliotheek.md` §5b.

**ADR-016 §A7 (15 nov 2026): de rollen `supervisor` en `definitie` vervallen.** De supervisor is weg, en het profiel
`definitie` was alleen nog een specialist van de supervisor. De sectie `supervisor` vervalt met haar rol; de sectie
`definitie` blijft, want de rol `agent` van de centrale agent draagt haar. De tekst van de andere secties is
byte-gelijk, dus de vingerafdrukken van de overige rollen bewegen niet en er is geen meting nodig.

**Methodeversie 3.0, derde stap (G1b): een lijdende vorm noemt de handelende partij niet.** De meting van G1 liet zien
dat Lex bij een passieve zin ("De motivering wordt vermeld …") de handelende partij als genoemd behandelde, soms zelfs
tussen aanhalingstekens. De sectie `duiding` zegt nu dat een partij alleen genoemd is als haar woord letterlijk in de
tekst staat, en dat een lijdende vorm de handelende partij niet noemt (M01 h.4 §4.2.2 en §4.3.1). Dit verandert de
vingerafdruk van `duiding` en `agent`; gemeten met G1 als nulpunt.

**Methodeversie 3.0, tweede stap (13 nov 2026): `duiding` maakt de partij die de tekst niet noemt expliciet.** De
sectie vraagt Lex de andere partij van een rechtsbetrekking te zoeken en te benoemen als interpretatie met haar
vindplaats, of te zeggen dat zij onbekend is, en de soort rechtsbetrekking of rechtsfeit te noemen waar de tekst haar
draagt (M01 h.4 §3, §4, §4.2.2 en §4.3.1; P18). Dit verandert de vingerafdruk van `duiding` en `agent`; gemeten met
de vorige stap als nulpunt.

**Methodeversie 3.0 (13 nov 2026): de methodetekst zonder JRM.** De sectie `duiding` beschrijft de rechtsbetrekking
volgens het JAS (partijen, voorwerp, voorwaarden, en het rechtsfeit dat haar creëert, wijzigt of beëindigt) in plaats
van "volgens JRM 2"; de slotzin over de JRM-verrijking vervalt. De sectie `supervisor` belooft geen "JAS/JRM-dossier"
meer maar een analysedossier. M06 is geen grondslag van `duiding` meer; wat over het JRM ging, staat in de skill
wetsuitvoering. Dit verandert de vingerafdruk van de rollen
`duiding`, `agent` en `supervisor`, en de kop van elke systeemprompt met methodetekst; gemeten volgens P19 (zie
`docs/architectuur/metingen/README.md`).

**Skillversie 4.0 (13 nov 2026): wetsanalyse en wetsuitvoering gescheiden.** Alles wat uit het JRM komt (het
juridische scenario met aktes, het rechtsgevolg als eigen element, het juridisch relevante feit, de juridische toestand)
staat nu in de skill wetsuitvoering. Deze skill houdt de dertien JAS-klassen, de relaties en de begrippen, en heet
"Wetsanalyse: JAS". `references/jrm-verrijking.md` is vervallen; P07 en P08 zijn herschreven tot hun JAS-kern. De
methodetekst per rol is in deze stap niet gewijzigd: dat is een eigen stap met een meting.

**Skillversie 3.0 (12 nov 2026).** De skill is opnieuw opgezet volgens de eisen voor Claude-skills: een router per
activiteit, werkstromen met checklists, een markeringslijst als uitvoerformaat, uitgewerkte voorbeelden, de
beheerdersinformatie apart ([platform](platform.md)) en testgevallen in `evals/`. De methodetekst per rol (de secties
in [agentrollen](agentrollen.md), [deelvragen en bronnen](deelvragen-en-bronnen.md) en [NL-SBB en B1](nl-sbb-en-b1.md))
is bewust ongewijzigd: een wijziging daarvan vraagt een meting (P19).

**Bijstelling 2.1 na eerste modelproef.**

Op 2026-09-12 liet de proef met protocol 2.0 nog losse gezegden en dubbele
tijdsduur/parameterduidingen zien. P04/P05 zijn daarom explicieter gemaakt voor
enkelvoudige normzinnen en dezelfde temporele functie. Dit is een operationele
verduidelijking van de projectregels, geen nieuw voorschrift uit een bron. De eerste
uitkomsten blijven ongewijzigd in modelvergelijking.json; de gerichte hertoets
wordt afzonderlijk opgeslagen.
