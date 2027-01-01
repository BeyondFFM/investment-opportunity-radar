# Quellenmonitor

Die Liste in sources.csv ordnet jedem Unternehmen eine öffentliche Quelle zu. Die Region bezeichnet den Unternehmenssitz (bei Airbus und Qiagen der niederländische Rechtssitz). Bei regionalen Pressestellen steht der Absender unter dem Unternehmensnamen. Die Abdeckung ist auf die jeweilige Meldungsauswahl und das Zeitfenster des Feeds beschränkt.

- Die drei Läufe verwenden Europe/Berlin. Sie lesen öffentliche RSS-Kanäle und Registerdaten. Kanäle desselben Hosts werden nacheinander abgerufen. Bei Sperre oder Ratenbegrenzung entfallen die weiteren Abrufe dieses Hosts im Lauf.
- Erreichbar bedeutet, dass mindestens ein datierter Eintrag mit einem passenden Link verarbeitet werden konnte. Eine mehr als 90 Tage alte jüngste Meldung wird zusätzlich gekennzeichnet. Bei Ausfall bleiben die letzten erfolgreichen Zeitangaben sichtbar.
- Geprüft zählt auswertbare Meldungen der letzten sieben Berliner Kalendertage, auch bei erneutem Abruf. Die Auswertung nutzt Muster für ausgewählte deutsch- und englischsprachige Meldungen. Bei Neuaufnahmen muss die Meldung zu einem überwachten Kanal passen. Kein Volltextarchiv, keine automatische Vollständigkeits- oder Rechtegarantie.
- Dubletten sind Signalkandidaten mit bekannter URL oder identischem Unternehmen, Datum, Typ und Kurzfassung. Verschiedene Auftragswerte am selben Tag bleiben unterscheidbar. Semantische Ähnlichkeit wird nicht geprüft.
- Neue Signale sind nur die erstmals veröffentlichten Treffer des letzten Laufs. Alle bisherigen Signale bleiben in index.html erhalten. Die Berichte des Laufs stehen unter Berichte. Die Kartenfilter verändern die Kennzahlen des Quellenmonitors nicht.
- Keine API-Schlüssel, externen KI-Dienste oder kostenpflichtigen Runner. Bei Fehlern den Actions-Lauf und seinen Zeitstempel prüfen. Ein gescheiterter Deployment-Lauf kann die vorherige Ansicht online lassen.

Vor Anpassungen python3 -m unittest ausführen. Quellen-IDs mit ci- nutzen öffentliche Cision-Newsrooms, de- und ch- die Newsrooms auf Presseportal, lei- das unten beschriebene Register, die übrigen IDs direkte Unternehmensdomains.

## Erweiterung vom 1. Januar 2027

200 Unternehmen, davon 47 in Deutschland, 73 in den USA und 80 im übrigen Europa. Die 40 DAX-Werte bilden eine überlappende Auswahl. Die Zuordnung in sources.csv ist statisch und bei Indexwechseln anhand der STOXX-Mitteilungen zu aktualisieren. Letzte Überprüfung siehe [STOXX](https://stoxx.com/stoxx-gibt-neuzusammensetzung-der-dax-blue-chip-indizes-bekannt-3-dez-2026/).

- 115 bisherige RSS-Quellen einschließlich acht DAX-Werten bleiben erhalten.
- Zwölf zusätzliche RSS- und Atom-Kanäle von SAP und elf US-Unternehmen. Alphabet wird über Google beobachtet. Apple liefert das Aktualisierungsdatum im Atom-Feed. Die direkte SEC-Abfrage wurde wegen einer Zugriffssperre deaktiviert.
- 31 weitere DAX-Werte und 42 US-Unternehmen über [GLEIF](https://www.gleif.org/en/lei-data/gleif-api). Letzter Eintrag meint die letzte Registeraktualisierung und kann eine reine Datenpflege sein. Nur abgeschlossene Rechtsereignisse mit Wirksamkeitsdatum im Siebentagefenster können Signale erzeugen. Das Register enthält keine laufenden Auftrags- oder Ergebnismeldungen. Registerereignisse desselben Unternehmens werden anhand von LEI, Typ und Datum unterschieden.

## Zusätzliche Unternehmensquellen ab Januar 2027

Für 31 DAX-Werte und 42 US-Unternehmen bleibt GLEIF die Hauptquelle für Rechtsereignisse. ir.csv enthält pro LEI die Übersichten für Finanzberichte und Nachrichten sowie einen separat recherchierten, festen Link zu einer Ergebnisveröffentlichung aus 2026. Dieser Verweis ist ein Einstieg in die Finanzinformationen, kein laufend aktualisierter Datenpunkt. Bei einem neuen Berichtszeitraum die festen Verweise und die Zuordnung zum Emittenten prüfen.

- Der Lauf liest beide öffentlichen Übersichten, bei Bedarf auch per installiertem Chrome für dynamische Inhalte. Bei HTTP 403 oder 429 pausiert der Host für den Rest dieser Zusatzprüfung. Kein Umgehen von Zugangssperren, keine kostenpflichtige Schnittstelle.
- Die Zähler „mit Fund“ erfassen Verweise mit erkennbarer Jahres- oder Datumsangabe und passenden Merkmalen, keine Validierung des Zieldokuments. Eine Jahreszahl kann sich auf das Geschäftsjahr beziehen. Die Verweise enthalten keine kopierten Artikel oder Berichte. PDF-Inhalte und Kennzahlen werden nicht automatisch extrahiert.
- Nur zeitlich zuordenbare Meldungen im Siebentagefenster gelangen in die bestehenden Ereignisregeln und die Dublettenprüfung. Ein fest hinterlegter Beleg, eine Jahreszahl allein oder das Datum eines PDF-Dateinamens erzeugt kein neues Signal.
- „Direktlink“ bedeutet, dass die Seite abrufbar war, aber kein geeigneter datierter Verweis erkannt wurde. HTTP-Fehler, pausierte Hosts und nicht lesbare Seiten sind getrennt ausgewiesen. Für diese Fälle ist eine manuelle Prüfung nötig. Unter „Zusatzquellen“ sind beide Links je Unternehmen sichtbar. Ein erfolgreicher GLEIF-Abruf sagt nichts über die Zusatzquellen aus.
