# Offline hulp
Druk op **F1** of klik op een knop **Hulp** in Gramps, en de handleiding opent bij het gedeelte over wat u aan het doen bent. De hele Gramps-handleiding staat op de computer zelf, in één venster, met een zoekfunctie voor alle bladzijden.

## Waarom een offline handleiding?
Zonder deze handleiding openen de hulpknoppen van Gramps pagina's van de wiki, op de website `gramps-project.org`. Dat gaat redelijk goed, zolang de computer online is en de website ook. Elke klik wacht op de website, en laat weer een tabblad achter in de browser.

De offline handleiding biedt dezelfde hulp in een vorm die gemakkelijker te gebruiken is:
- **F1 weet waar u bent.** In Gramps opent F1 normaal de eerste bladzijde van de handleiding, en moet u het juiste gedeelte zelf zoeken tussen 500 bladzijden. Hier kijkt F1 naar wat er op het scherm actief is: een weergave, een Gramplet, een verslag, een hulpmiddel of een ander venster. De handleiding opent dan bij het gedeelte daarover. De knoppen **Hulp** doen hetzelfde.
- **Niet wachten.** Soms is de website overbelast. De pagina's openen dan langzaam, of helemaal niet. Een handleiding op de computer zelf is er altijd.
- **Eén venster, geen rij tabbladen.** De handleiding komt naar voren als er hulp nodig is. Met **Esc** gaat het terug naar dezelfde plek in Gramps.
- **Zoeken dat bij het onderwerp blijft.** De wiki heeft duizenden pagina's, in veel talen en voor veel versies van Gramps, en een zoekopdracht kan daar elk van die pagina's vinden. Offline zoeken gaat over één boek, in één taal, voor één versie. De resultaten verschijnen tijdens het typen, en **Tab** gaat van het ene naar het volgende.
- **Het werkt overal.** In een archief, in de trein, of waar de verbinding slecht is.

Eén knop is genoeg, en maar één keer. De wiki blijft ook beschikbaar: een onderwerp dat niet in de handleiding staat, wordt nog steeds daar geopend, en de wiki heeft de nieuwste wijzigingen en meer talen. Eén keuze in het menu Hulp zet alle hulp weer op de wiki, op elk moment.

## De handleiding installeren
Hiervoor is internet nodig. De afbeeldingen in deze gids tonen Gramps in het Engels.

1. Kies **Hulp -> Aanbevolen uitbreidingen**.
2. Klik op de eerste knop **Installeren**. Die haalt de handleiding en een kleine PDF-bibliotheek samen op: 29 MB in het Engels, of 34 MB in het Duits. De bibliotheek is de vrije Python-module `pypdfium2`, van `pypi.org`. De offline hulp heeft die nodig om de handleiding in Gramps te tonen. Als die er nog niet is, staat er in de lijst **Ontbreekt: pypdfium2**. Houd de muis op die regel om te zien waar de bibliotheek vandaan komt, en in welke map ze komt.
![Het venster met aanbevolen uitbreidingen, met twee installatieknoppen](../../media/recommended.png)
3. Wacht tot het downloaden klaar is. Gramps is intussen gewoon te gebruiken, en dit venster mag zelfs dicht. **Annuleren** stopt het downloaden.
![De eerste download loopt, met een knop om te annuleren en een voortgangsbalk](../../media/installing.png)
4. De handleiding opent vanzelf, bij het gedeelte over het menu Hulp. De offline hulp staat vanaf nu aan. Gramps hoeft niet opnieuw gestart te worden.
5. Klik voor hulp bij uitbreidingen ook op de tweede knop **Installeren**. Die haalt de handleiding van de uitbreidingen op (18 MB, in het Engels). Deze knop werkt pas als de eerste handleiding geïnstalleerd is.

De handleiding komt in de taal die voor Gramps gekozen is, als ze vertaald is. Voorlopig is ze er in het Engels en het Duits. Bij andere talen wordt de Engelse handleiding aangeboden, en de lijst meldt dat vóór het downloaden. Handleidingen in andere talen staan onderaan in de lijst, zodra de eerste geïnstalleerd is.

**Handleiding openen**, naast een geïnstalleerde handleiding, opent die opnieuw. De knop **Hulp**, linksonder in het venster, opent deze gids.

## Als het installeren niet lukt
De reden staat in de kleur voor fouten, onder de tekst naast de knop **Installeren**.

![Een foutmelding in het Engels: Gramps kon het internet niet bereiken](../../media/error.png)

- **Gramps kon het internet niet bereiken**: controleer de internetverbinding, en klik opnieuw op **Installeren**.
- **De website deed er te lang over om te antwoorden**, of **heeft een probleem**: de website is overbelast of in onderhoud. Probeer het later opnieuw.
- **De website stuurde een webpagina en niet de PDF**: sommige netwerken, bijvoorbeeld in een hotel of bibliotheek, vragen eerst om aanmelding. Open een willekeurige webpagina in de browser, meld aan, en klik opnieuw op **Installeren**.
- **Gramps kon geen beveiligde verbinding met de website maken**: controleer de datum en tijd van de computer.
- **Er is niet genoeg ruimte op de schijf**: maak ruimte vrij, en probeer het opnieuw.

Er gaat niets stuk als het installeren niet lukt. De hulp opent dan de wiki, net als voorheen.

## Wisselen tussen handleiding en wiki
**Hulp -> Offline hulp inschakelen** zet de offline hulp aan. Hetzelfde menu-item heet daarna **Terug naar hulp op de wiki**, en zet haar weer uit. Het staat alleen in het menu als de PDF-bibliotheek en een handleiding geïnstalleerd zijn. Tot die tijd opent de hulp de wiki.

Als de offline hulp aan staat:

- **Handleiding**, **FAQ**, **Sneltoetsen** en de hulpknoppen openen de handleiding bij het gedeelte over dat onderwerp.
- Hulp bij een uitbreiding opent het hoofdstuk erover in de handleiding van de uitbreidingen, als die geïnstalleerd is en zo'n hoofdstuk heeft.
- Een onderwerp dat in geen handleiding staat, wordt op de wiki geopend.
- Een hulpknop die de README van een uitbreiding toont, verandert niet.

Het venster van de handleiding heeft nog meer manieren om te kiezen:

![Het menu van de hamburger in het Engels, met Help opens als laatste deel](../../media/helpMenu.png)

- **Wiki** en **PDF**, onderaan in het venster, zijn dezelfde schakelaar.
- **Hulp opent**, in het menu van de **hamburger** (de knop met drie streepjes), heeft drie keuzes: **Handleiding in Gramps**, **Handleiding in** uw PDF-programma, en **Wiki-handleiding in** uw webbrowser. Het menu toont de namen van uw programma's, bijvoorbeeld Okular en Firefox. Een PDF-programma opent op de bladzijde van het gedeelte als het die bladzijde kan doorkrijgen, zoals Okular. Andere programma's, en alle programma's op een Mac, openen de handleiding aan het begin.
- **Hulp opent** kan ook zelf gekozen worden. De hulp opent dan meteen, op de plaats die eronder gemarkeerd is. **F1** doet hetzelfde.
- **Een rechtsklik op een bladzijde** kan dit gedeelte op de wiki openen, of deze handleiding in het PDF-programma, voor één keer. De hulpknoppen veranderen niet.

Met **Ctrl+F1** opent de hulp weer de handleiding in Gramps. Ook de bewaarde instellingen worden dan gewist: zie "Hulp met F1".

Sommige van deze manieren doen hetzelfde. Ze zijn er allemaal om te ontdekken welke het beste bevallen. Meningen zijn welkom op het [Gramps-forum](https://gramps.discourse.group/t/3773/26).

## Het venster van de handleiding
Het venster opent de eerste keer op 95% van het scherm. Daarna onthoudt het zijn grootte. **F1** in dit venster gaat terug naar het gedeelte dat de hulp geopend heeft. Is het venster daar al, dan opent **F1** deze gids bij dit gedeelte. Nog een keer **F1** gaat terug.

![Het venster van de handleiding in het Engels, met een nummer bij elk onderdeel](../../media/GUI-numbered.png)

1. **Hamburger**: de knop met drie streepjes. Die kiest het document, de taal ervan en de bladzijdeweergave: Doorlopend, Eén bladzijde of Halve bladzijde. Halve bladzijde toont grotere letters: eerst de bovenste helft van de bladzijde, dan de onderste. **Hulp opent** kiest wat de hulpknoppen openen: zie "Wisselen tussen handleiding en wiki".
2. **Terug**: gaat terug naar de vorige weergave, vóór de laatste sprong. De knop zit naast de hamburger.
3. **Bladzijdenummer**: typ een nummer en druk op Enter om naar die bladzijde te gaan.
4. **Bladzijdepijlen**: gaan naar de vorige of de volgende bladzijde.
5. **Documentmenu**: kiest de handleiding van Gramps, de handleiding van de uitbreidingen, of deze gids. Het staat midden in de rij onder de titelbalk.
6. **Titelbalk**: toont de naam van het document. Het is de gewone titelbalk van de computer.
7. **Uitzoomen**: maakt de bladzijde kleiner.
8. **Inzoomen**: maakt de bladzijde groter.
9. **Sluiten**: sluit het venster. **Esc** doet hetzelfde, maar beëindigt eerst een zoekopdracht.
10. **Aanpassen aan de breedte**: maakt de bladzijde zo breed als het venster.
11. **Getoonde treffer**: is groen. De andere treffers zijn geel.
12. **Inhoudsopgave**: de smalle knop met een driehoekje, aan de linkerrand. De inhoudsopgave schuift over de bladzijde. Kies een kop om erheen te gaan.
13. **Bladzijde**: houd de muis op een koppeling om te zien waar die heen gaat. Een koppeling naar een webpagina opent in de browser. Sleep over tekst om die te kopiëren, of dubbelklik op een woord, en druk op Ctrl+C. Klik voor een lang stuk aan het begin, houd dan Shift ingedrukt en klik aan het einde. Een rechtsklik kan ook dit gedeelte op de wiki openen, of deze handleiding in het PDF-programma.
14. **Schuifbalk**: sleep eraan om door de bladzijden te gaan. Het muiswiel doet hetzelfde. Een **linksklik** springt direct naar die plaats. **Ctrl** en een linksklik schuift per bladzijde. Een **rechtsklik** schuift vloeiend. Houd de knop ingedrukt om door te gaan.
15. **Openen**: opent de handleiding in het PDF-programma van de computer, bijvoorbeeld om bladzijden af te drukken. Die opent op de getoonde bladzijde, als het programma die bladzijde kan doorkrijgen. Als de schakelaar op Wiki staat, opent deze knop de wikipagina. Bij deze gids is dat de discussie op het Gramps-forum.
16. **Wiki en PDF**: zet alle hulpknoppen op de wiki of op de handleiding.
17. **Zoekveld**: toont de tekst die gezocht wordt. Typen op een willekeurige plek in het venster begint een zoekopdracht.
18. **Wisknop**: maakt het zoekveld leeg en beëindigt de zoekopdracht.
19. **Aantal treffers**: vertelt welke treffer getoond wordt, en hoeveel er zijn.
20. **Trefferpijlen**: gaan naar de vorige of de volgende treffer. **Shift+Tab** en **Tab** doen hetzelfde.
21. **Resultatenlijst**: toont de lijst met gevonden plaatsen opnieuw.

**De toetsen** werken zodra het venster open is: **Page Up**, **Page Down**, **Home**, **End** en de pijlen **omhoog** en **omlaag** gaan door de bladzijden. De **pijl naar links** gaat terug naar de vorige weergave. Is de bladzijde breder dan het venster, dan verschuift die pijl de bladzijde. **Alt+pijl naar links** gaat altijd terug.

## Het document en de taal kiezen
Het **documentmenu**, midden in de rij onder de titelbalk, bevat de documenten:
- **Naslagwerk Gramps**: de handleiding van Gramps, in het Engels of Duits.
- **Naslagwerk uitbreidingen van Gramps**: de handleiding van de uitbreidingen, in het Engels.
- **Offline hulp**: deze gids. Die staat in het menu zodra hij één keer in dit venster geopend is.

De **hamburger**, de knop met drie streepjes, bevat dezelfde documenten, en de talen van het gekozen document. Engels is er altijd bij. Het venster blijft bij hetzelfde gedeelte als de taal verandert.

Is het document in een andere taal dan de taal die voor Gramps gekozen is, dan staat links van de titel een vlag voor die taal. Een klik op de vlag gaat terug naar de taal van Gramps, of naar Engels, bij hetzelfde gedeelte.

Ook een document met de aanduiding "(niet gedownload)" is te kiezen. Het venster toont dan een knop om het te downloaden.

## Hulp met F1
**In een Gramplet**: Klik in een Gramplet en druk op **F1**. De hulppagina die voor die Gramplet is opgegeven, gaat open. Dat werkt op het Dashboard, in een zijbalk of onderbalk, en in een Gramplet met een eigen venster.

Als de Gramplet een README heeft, en de uitbreiding Markdown Utils geïnstalleerd is, toont F1 die README.

**In een verslag of hulpmiddel**: druk op **F1** in het venster ervan. De handleiding opent bij het gedeelte over dat verslag of hulpmiddel. Bij een uitbreiding opent het hoofdstuk in de handleiding van de uitbreidingen. Is er geen hoofdstuk, dan opent de README of de hulppagina van de uitbreiding. In de keuzevensters voor verslagen en hulpmiddelen gaat F1 over het gekozen onderdeel.

**De Wiki-knoppen**: in de keuzevensters voor verslagen en hulpmiddelen, in het beheer van uitbreidingen en in Addon Marketplace opent de knop **Wiki** de handleiding op dezelfde manier, bij het gedeelte of hoofdstuk over het gekozen onderdeel. Een uitbreiding zonder hoofdstuk opent haar README of haar webpagina.

**In elk ander venster met een hulpknop**, zoals dat van de stambomen: **F1** doet hetzelfde als die knop.

**In een weergave**, zoals die van gegroepeerde personen of de stamboom: als er geen Gramplet actief is, opent **F1** de handleiding bij het gedeelte over die weergave. Bij de weergave van een uitbreiding opent de hulp van die uitbreiding. De keuze voor de handleiding in het menu **Hulp** opent de handleiding zelf, net als voorheen.

**Op het Dashboard**, zonder stamboom of met een lege stamboom: als er geen Gramplet actief is, opent **F1** het gedeelte over het kiezen van een stamboom.

**In het venster van de handleiding**: **F1** gaat terug naar het gedeelte dat de hulp geopend heeft. Is het venster daar al, dan opent **F1** deze gids, en nog een keer **F1** gaat terug. Als de hulp de wiki of een PDF-programma opent, sluit **F1** het venster en opent de hulp daar.

**Als de hulp de wiki opent**: **F1** kijkt op dezelfde manier naar het scherm, en opent de wikipagina daarover.

**Ctrl+F1** opent dezelfde hulp als F1, maar wist eerst de bewaarde instellingen: de grootte van het venster, de bladzijdeweergave, de taal, en de keuze tussen de handleiding en de wiki. Zo kunt u opnieuw beginnen.

**Op een Mac** doet **Command+?** hetzelfde als F1. De toets F1 zelf regelt daar vaak de helderheid van het scherm. Houd dan **Fn** (de toets met de wereldbol) ingedrukt en druk op **F1**. Of zet in Systeeminstellingen, onder Toetsenbord -> Toetscombinaties -> Functietoetsen, het gebruik van F1, F2, enz. als standaardfunctietoetsen aan.

## Zoeken in de handleiding
Begin gewoon te typen om te zoeken. De tekst verschijnt in het veld **Zoeken in de handleiding**, en de treffers staan meteen in een lijst, koppen eerst. Hoofdletters en accenten maken niet uit. Zoek in de Engelse handleiding met Engelse woorden.

- **Meerdere woorden**: eerst de plaatsen waar ze bij elkaar staan, dan de bladzijden waar ze allemaal op staan.
- **Een term uit de woordenlijst van Gramps**: de uitleg staat bovenaan de lijst.
- **Een woordgroep tussen aanhalingstekens**: alleen precies die woordgroep. `"family tree"` vindt ook "family trees". Met een spatie aan het einde, `"family tree "`, niet.
- **Klik op een plaats** om erheen te gaan. De knop **Resultatenlijst** toont de lijst opnieuw.
- **Tab** gaat naar de volgende treffer, en **Shift+Tab** naar de vorige. **Esc** beëindigt de zoekopdracht.
- **Het adres van een bladzijde van de handleiding op de wiki**: plak het, en druk op Enter. Die bladzijde opent dan in de handleiding.

## De handleiding in het Gramps-venster houden
Voeg de Gramplet **Offline hulp** toe aan een zijbalk, een onderbalk of het Dashboard. Die heeft dezelfde knoppen als het venster van de handleiding, zonder de titelbalk en **Sluiten**.

## Nieuwere handleidingen
Een nieuwere versie van deze uitbreiding kan een lijst met nieuwere handleidingen bevatten. Er wordt niets gedownload voordat er op een knop geklikt is. Een bestand dat niet precies overeenkomt met het bestand in de lijst, wordt geweigerd.

Dit bestand is geschreven door Claude (Anthropic). De vertaling is een eerste versie. Verbeteringen zijn welkom.
