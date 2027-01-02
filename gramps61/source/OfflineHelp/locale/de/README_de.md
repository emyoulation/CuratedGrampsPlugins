# Offline-Hilfe
**F1** oder eine **Hilfe**-Schaltfläche in Gramps drücken, und das Handbuch öffnet sich bei dem Abschnitt über das, was man gerade tut. Das ganze Gramps-Handbuch ist auf dem eigenen Computer, in einem einzigen Fenster, mit einer Suche über alle Seiten.

## Warum ein Offline-Handbuch?
Ohne das Offline-Handbuch öffnen die Hilfe-Schaltflächen von Gramps Seiten des Wikis auf der Website `gramps-project.org`. Das klappt einigermaßen gut, solange der Computer online ist und die Website auch. Jeder Klick wartet auf die Website und hinterlässt einen weiteren Tab im Browser.

Das Offline-Handbuch bietet dieselbe Hilfe in einer Form, die leichter zu benutzen ist:
- **F1 weiß, wo man ist.** Normalerweise öffnet F1 in Gramps die erste Seite des Handbuchs, und den richtigen Abschnitt muss man unter 500 Seiten selbst finden. Hier richtet sich F1 danach, was auf dem Bildschirm aktiv ist: eine Ansicht, ein Gramplet, ein Bericht, ein Werkzeug oder ein anderes Fenster. Das Handbuch öffnet sich dann beim Abschnitt darüber. Die **Hilfe**-Schaltflächen tun dasselbe.
- **Kein Warten.** Manchmal ist die Website überlastet. Dann öffnen sich ihre Seiten langsam oder gar nicht. Das Handbuch auf dem eigenen Computer ist immer da.
- **Ein Fenster statt vieler Browser-Tabs.** Das Handbuch kommt nach vorne, wenn man Hilfe braucht. Mit **Esc** ist man wieder an derselben Stelle in Gramps.
- **Eine Suche, die beim Thema bleibt.** Das Wiki hat Tausende von Seiten, in vielen Sprachen und für viele Versionen von Gramps, und eine Suche kann dort jede davon finden. Hier durchsucht man ein einziges Buch, in einer Sprache und für eine Version. Die Treffer erscheinen beim Tippen, und **Tab** führt von einem zum nächsten.
- **Es funktioniert überall.** Im Archiv, im Zug und überall, wo die Verbindung schlecht ist.

Dafür genügt eine Schaltfläche, ein einziges Mal. Auch das Wiki bleibt: Ein Thema, das nicht im Handbuch steht, wird weiterhin dort geöffnet, und dort gibt es auch den neuesten Stand und die anderen Sprachen. Ein Eintrag im Menü Hilfe stellt die ganze Hilfe jederzeit wieder auf das Wiki um.

## Das Handbuch installieren
Dafür ist das Internet nötig.

1. **Hilfe -> Empfohlene Erweiterungen** wählen.

2. Die erste Schaltfläche **Installieren** drücken. Sie holt das Handbuch und eine kleine PDF-Bibliothek zusammen: 34 MB auf Deutsch oder 29 MB auf Englisch. Die Bibliothek ist das freie Python-Modul `pypdfium2` von `pypi.org`. Die Offline-Hilfe braucht sie, um das Handbuch in Gramps anzuzeigen. Wenn sie noch nicht da ist, steht in der Liste **Fehlt: pypdfium2**. Hält man die Maus über diese Zeile, sieht man, woher sie kommt und in welchen Ordner sie gehört.

![Das Fenster „Empfohlene Erweiterungen“ mit zwei Schaltflächen „Installieren“](../../media/recommended-de.png)

3. Warten, bis alles heruntergeladen ist. Man kann in Gramps weiterarbeiten und sogar dieses Fenster schließen. **Abbrechen** beendet das Herunterladen.

![Das Herunterladen läuft, mit der Schaltfläche „Abbrechen“ und einem Fortschrittsbalken](../../media/installing-de.png)

4. Das Handbuch öffnet sich von selbst, beim Abschnitt über das Menü Hilfe. Ab jetzt ist die Offline-Hilfe eingeschaltet. Gramps muss nicht neu gestartet werden.

5. Wer Erweiterungen benutzt, drückt auch die zweite Schaltfläche **Installieren**. Sie holt das Handbuch der Erweiterungen (18 MB). Es ist auf Englisch. Diese Schaltfläche geht erst, wenn die erste Empfehlung installiert ist.

Das Handbuch kommt in der Sprache, die man für Gramps benutzt, wenn es eine Übersetzung gibt. Wenn nicht, kommt das englische Handbuch, und das steht in der Liste, bevor etwas heruntergeladen wird. Handbücher in anderen Sprachen stehen am Ende der Liste, sobald das erste installiert ist.

**Handbuch öffnen**, neben einem installierten Handbuch, öffnet es wieder. Die Schaltfläche **Hilfe** unten links im Fenster öffnet diese Anleitung.

## Wenn die Installation nicht funktioniert
Der Grund steht in der Farbe für Fehler unter dem Text der Schaltfläche, die gedrückt wurde. Das Bild zeigt ein Beispiel auf Englisch.

![Eine Fehlermeldung auf Englisch: Gramps konnte das Internet nicht erreichen](../../media/error.png)

- **Gramps konnte das Internet nicht erreichen**: prüfen, ob der Computer online ist, und noch einmal **Installieren** drücken.
- **Die Website hat zu lange nicht geantwortet** oder **hat ein Problem**: Die Website ist überlastet oder wird gewartet. Später noch einmal versuchen.
- **Die Website hat eine Webseite geschickt und nicht das PDF**: In manchen Netzwerken, etwa im Hotel oder in der Bibliothek, muss man sich zuerst anmelden. Eine beliebige Webseite im Browser öffnen, sich anmelden und noch einmal **Installieren** drücken.
- **Gramps konnte keine sichere Verbindung zur Website herstellen**: Datum und Uhrzeit des Computers prüfen.
- **Auf dem Datenträger ist nicht genug Platz**: Platz schaffen und es noch einmal versuchen.

Wenn die Installation nicht funktioniert, geht nichts kaputt. Die Hilfe öffnet dann das Wiki, wie bisher.

## Zwischen Handbuch und Wiki wechseln
**Hilfe -> Offline-Hilfe einschalten** schaltet die Offline-Hilfe ein. Derselbe Eintrag heißt dann **Zurück zur Wiki-Hilfe** und schaltet sie wieder aus. Er steht nur im Menü, wenn die PDF-Bibliothek und ein Handbuch installiert sind. Bis dahin öffnet die Hilfe das Wiki.

Wenn die Offline-Hilfe eingeschaltet ist:

- **Benutzerhandbuch**, **FAQ**, **Tastenbelegungen** und die Hilfe-Schaltflächen öffnen das Handbuch beim Abschnitt zu diesem Thema.
- Die Hilfe zu einer Erweiterung öffnet ihr Kapitel im Handbuch der Erweiterungen, wenn dieses installiert ist und ein Kapitel über die Erweiterung hat.
- Ein Thema, das in keinem Handbuch steht, wird im Wiki geöffnet.
- Eine Hilfe-Schaltfläche, die die README einer Erweiterung zeigt, ändert sich nicht.

Im Handbuch-Fenster gibt es weitere Wege:

![Das Menü des Hamburgers auf Englisch, mit „Help opens“ als letztem Teil](../../media/helpMenu.png)

- **Wiki** und **PDF**, unten im Fenster, sind derselbe Schalter.
- **Hilfe öffnet**, im Menü des **Hamburgers** (der Schaltfläche mit den drei Strichen), bietet drei Möglichkeiten: **Benutzerhandbuch in Gramps**, **Benutzerhandbuch in** Ihrem PDF-Programm und **Wiki-Benutzerhandbuch in** Ihrem Webbrowser. Das Menü zeigt die Namen Ihrer Programme, zum Beispiel Okular und Firefox. Ein PDF-Programm öffnet die Seite des Abschnitts, wenn man ihm die Seite mitteilen kann, wie bei Okular. Andere Programme, und alle Programme auf einem Mac, öffnen das Handbuch am Anfang.
- **Hilfe öffnet** lässt sich auch selbst wählen. Dann öffnet sich die Hilfe sofort, und zwar dort, wo es darunter markiert ist. **F1** tut dasselbe.
- **Ein Rechtsklick auf eine Seite** kann diesen Abschnitt im Wiki oder dieses Handbuch im PDF-Programm öffnen, nur dieses eine Mal. An den Hilfe-Schaltflächen ändert das nichts.

Mit **Strg+F1** öffnet die Hilfe wieder das Handbuch in Gramps. Dabei werden auch die gespeicherten Einstellungen gelöscht: siehe „Hilfe mit F1“.

Einige dieser Wege tun dasselbe. Es gibt sie alle, um herauszufinden, welche am besten ankommen. Meinungen dazu sind im [Gramps-Forum](https://gramps.discourse.group/t/3773/26) willkommen.

## Das Handbuch-Fenster
Das Fenster öffnet sich beim ersten Mal mit 95 % der Bildschirmgröße. Danach merkt es sich seine Größe. **F1** in diesem Fenster geht zurück zu dem Abschnitt, den die Hilfe geöffnet hat. Ist das Fenster schon dort, öffnet **F1** diese Anleitung bei diesem Abschnitt. Noch einmal **F1** geht zurück.

![Das Handbuch-Fenster auf Englisch, mit einer Nummer für jedes Bedienelement](../../media/GUI-numbered.png)

1. **Hamburger**: die Schaltfläche mit den drei Strichen. Sie wählt das Dokument, seine Sprache und die Seitenansicht: Fortlaufend, Eine Seite oder Halbe Seite. Halbe Seite zeigt größere Buchstaben: zuerst die obere Hälfte der Seite, dann die untere. **Hilfe öffnet** legt fest, was die Hilfe-Schaltflächen öffnen: siehe „Zwischen Handbuch und Wiki wechseln“.
2. **Zurück**: geht zur letzten Ansicht, vor dem letzten Sprung. Die Schaltfläche ist neben dem Hamburger.
3. **Seitenzahl**: eine Zahl eingeben und die Eingabetaste drücken, um zu dieser Seite zu gehen.
4. **Seitenpfeile**: gehen zur vorherigen oder nächsten Seite.
5. **Dokument-Menü**: wählt das Handbuch von Gramps, das Handbuch der Erweiterungen oder diese Anleitung. Es ist in der Mitte der Zeile unter der Titelleiste.
6. **Titelleiste**: zeigt den Namen des Dokuments. Es ist die normale Titelleiste des Computers.
7. **Verkleinern**: macht die Seite kleiner.
8. **Vergrößern**: macht die Seite größer.
9. **Schließen**: schließt das Fenster. **Esc** tut dasselbe, beendet aber zuerst eine Suche.
10. **An die Breite anpassen**: macht die Seite so breit wie das Fenster.
11. **Angezeigter Treffer**: ist grün. Die anderen Treffer sind gelb.
12. **Inhaltsverzeichnis**: die schmale Schaltfläche mit dem Dreieck am linken Rand. Das Inhaltsverzeichnis schiebt sich über die Seite. Eine Überschrift wählen, um dorthin zu gehen.
13. **Seite**: Hält man die Maus über einen Link, sieht man, wohin er führt. Ein Link zu einer Webseite öffnet sich im Browser. Zum Kopieren Text mit der Maus markieren oder ein Wort doppelt anklicken und Strg+C drücken. Für einen langen Abschnitt an den Anfang klicken, dann die Umschalttaste halten und an das Ende klicken. Ein Rechtsklick kann auch diesen Abschnitt im Wiki oder dieses Handbuch im PDF-Programm öffnen.
14. **Bildlaufleiste**: ziehen, um durch die Seiten zu blättern. Das Mausrad tut dasselbe. Ein **Linksklick** springt direkt zu dieser Stelle. **Strg** und ein Linksklick blättert seitenweise. Ein **Rechtsklick** blättert sanft. Die Maustaste gedrückt halten, um weiterzublättern.
15. **Öffnen**: öffnet das Handbuch im PDF-Programm des Computers, zum Beispiel um Seiten zu drucken. Es öffnet die angezeigte Seite, wenn man dem Programm die Seite mitteilen kann. Steht der Schalter auf Wiki, öffnet es die Wiki-Seite. Bei dieser Anleitung ist das die Diskussion im Gramps-Forum.
16. **Wiki und PDF**: schaltet alle Hilfe-Schaltflächen zwischen dem Wiki und dem Handbuch um.
17. **Suchfeld**: zeigt den gesuchten Text. Tippen an einer beliebigen Stelle im Fenster beginnt eine Suche.
18. **Löschen**: leert das Suchfeld und beendet die Suche.
19. **Trefferzahl**: zeigt, welcher Treffer angezeigt wird und wie viele es gibt.
20. **Trefferpfeile**: gehen zum vorherigen oder nächsten Treffer. **Umschalt+Tab** und **Tab** tun dasselbe.
21. **Ergebnisliste**: zeigt die Liste der gefundenen Stellen wieder an.

**Die Tasten** funktionieren, sobald das Fenster offen ist: **Bild auf**, **Bild ab**, **Pos1**, **Ende** und die Pfeiltasten **nach oben** und **nach unten** blättern durch die Seiten. Die **Pfeiltaste nach links** geht zur letzten Ansicht zurück. Ist die Seite breiter als das Fenster, verschiebt sie stattdessen die Seite. **Alt+Pfeil nach links** geht immer zurück.

## Dokument und Sprache wählen
Das **Dokument-Menü**, in der Mitte der Zeile unter der Titelleiste, enthält die Dokumente:
- **Gramps-Referenzhandbuch**: das Handbuch von Gramps, auf Deutsch oder Englisch.
- **Gramps-Referenzhandbuch der Erweiterungen**: das Handbuch der Erweiterungen, auf Englisch.
- **Offline-Hilfe**: diese Anleitung. Sie steht im Menü, sobald sie einmal in diesem Fenster geöffnet wurde.

Der **Hamburger**, die Schaltfläche mit den drei Strichen, enthält dieselben Dokumente und die Sprachen des gewählten Dokuments. Englisch ist immer dabei. Beim Wechsel der Sprache bleibt das Fenster beim selben Abschnitt.

Ist das Dokument in einer anderen Sprache als der, die für Gramps gewählt ist, erscheint links vom Titel eine Flagge für diese Sprache. Ein Klick auf die Flagge wechselt zurück zur Sprache von Gramps oder zu Englisch, beim selben Abschnitt.

Auch ein Dokument mit dem Zusatz „(nicht heruntergeladen)“ lässt sich wählen. Das Fenster zeigt dann eine Schaltfläche, um es herunterzuladen.

## Hilfe mit F1
**In einem Gramplet**: In ein Gramplet klicken und **F1** drücken. Die Hilfeseite, die für dieses Gramplet eingetragen ist, öffnet sich. Das geht in der Übersicht, in einer Seitenleiste oder unteren Leiste und in einem Gramplet mit eigenem Fenster.

Hat das Gramplet eine README, und ist die Erweiterung Markdown Utils installiert, dann zeigt F1 diese README.

**In einem Bericht oder Werkzeug**: im Fenster **F1** drücken. Das Handbuch öffnet sich bei dem Abschnitt über diesen Bericht oder dieses Werkzeug. Bei einer Erweiterung öffnet sich ihr Kapitel im Handbuch der Erweiterungen. Gibt es kein solches Kapitel, öffnet sich die README oder die Hilfeseite der Erweiterung. In den Fenstern Berichtauswahl und Werkzeugauswahl gilt F1 für den gewählten Eintrag.

**Die Wiki-Schaltflächen**: In der Berichtsauswahl, der Werkzeugauswahl, der Erweiterungsverwaltung und im Addon Marketplace öffnet die Schaltfläche **Wiki** das Handbuch auf dieselbe Weise, beim Abschnitt oder Kapitel über den gewählten Eintrag. Eine Erweiterung ohne Kapitel öffnet ihr README oder ihre Webseite.

**In jedem anderen Fenster mit einer Hilfe-Schaltfläche**, zum Beispiel Stammbäume: **F1** tut dasselbe wie diese Schaltfläche.

**In einer Ansicht**, zum Beispiel Gruppierte Personen oder Ahnentafel: Ist kein Gramplet aktiv, öffnet **F1** das Handbuch beim Abschnitt über diese Ansicht. Bei der Ansicht einer Erweiterung öffnet sich die Hilfe dieser Erweiterung. Der Eintrag für das Handbuch im Menü **Hilfe** öffnet das Handbuch selbst, wie bisher.

**In der Übersicht**, ohne Stammbaum oder mit einem leeren Stammbaum: Ist kein Gramplet aktiv, öffnet **F1** den Abschnitt über die Auswahl eines Stammbaums.

**Im Handbuch-Fenster**: **F1** geht zurück zu dem Abschnitt, den die Hilfe geöffnet hat. Ist das Fenster schon dort, öffnet **F1** diese Anleitung, und noch einmal **F1** geht zurück. Öffnet die Hilfe das Wiki oder ein PDF-Programm, schließt **F1** das Fenster und öffnet die Hilfe dort.

**Wenn die Hilfe das Wiki öffnet**: **F1** richtet sich genauso nach dem Bildschirm und öffnet die Wiki-Seite darüber.

**Strg+F1** öffnet dieselbe Hilfe wie F1, löscht aber zuerst die gespeicherten Einstellungen: die Größe des Fensters, die Seitenansicht, die Sprache und die Wahl zwischen Handbuch und Wiki. So kann man neu anfangen.

**Auf einem Mac** tut **Befehl+?** dasselbe wie F1. Die Taste F1 selbst ändert dort oft die Helligkeit des Bildschirms. Dann **Fn** (die Taste mit der Weltkugel) halten und **F1** drücken. Oder in den Systemeinstellungen, unter Tastatur -> Tastaturkurzbefehle -> Funktionstasten, die F-Tasten als Standard-Funktionstasten einschalten.

## Das Handbuch durchsuchen
Zum Suchen einfach tippen. Der Text erscheint im Feld **Handbuch durchsuchen**, und die Stellen werden während der Eingabe aufgelistet, Überschriften zuerst. Groß- und Kleinschreibung und Akzente spielen keine Rolle.

- **Mehrere Wörter**: zuerst die Stellen, an denen sie zusammen stehen, dann die Seiten, auf denen alle vorkommen.
- **Ein Begriff aus dem Glossar von Gramps**: Seine Erklärung steht oben in der Liste.
- **Eine Wortfolge in Anführungszeichen**: nur genau diese Wortfolge. `"neue Person"` findet auch „neue Personen“. Mit einem Leerzeichen am Ende, `"neue Person "`, nicht.
- **Auf eine Stelle klicken**, um dorthin zu gehen. Die Schaltfläche **Ergebnisliste** zeigt die Liste wieder an.
- **Tab** geht zum nächsten Treffer, **Umschalt+Tab** zum vorherigen. **Esc** beendet die Suche.
- **Die Adresse einer Handbuchseite im Wiki**: einfügen und die Eingabetaste drücken. Die Seite wird im Handbuch geöffnet.

## Das Handbuch im Gramps-Fenster behalten
Das Gramplet **Offline-Hilfe** zu einer Seitenleiste, einer unteren Leiste oder der Übersicht hinzufügen. Es hat dieselben Bedienelemente wie das Handbuch-Fenster, ohne Titelleiste und **Schließen**.

## Neuere Handbücher
Eine Aktualisierung dieser Erweiterung kann eine Liste mit neueren Handbüchern enthalten. Es wird nichts heruntergeladen, bevor eine Schaltfläche gedrückt wird. Eine Datei, die nicht genau der Datei in der Liste entspricht, wird abgelehnt.

Diese Datei wurde von Claude (Anthropic) geschrieben. Die Übersetzung ist ein Entwurf. Verbesserungen sind willkommen.
