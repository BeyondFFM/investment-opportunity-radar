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

## Alternativen ab Januar 2027

- Für Adidas, BMW, Mercedes-Benz Group, MTU Aero Engines, Rheinmetall, RWE und Zalando liest extra.py zusätzliche Unternehmensseiten, Datumsfelder oder Sitemaps. Bei Sitemaps zählt das Datum im Meldungslink, nicht der technische Änderungszeitpunkt. Für Mastercard dient zusätzlich der Pressekanal von Mastercard Deutschland als regionale Quelle.
- Für 34 US-Unternehmen verknüpft ciks.json LEI und SEC-Kennung. edgar.py prüft die Veröffentlichungen nach 8-K über [ZipLime/sec-8k-events](https://huggingface.co/datasets/ZipLime/sec-8k-events) (Apache-2.0). Aus den Einreichungsmetadaten werden Firma, Datum, Kennung und Meldekategorie ausgewählt. Die Links führen zu SEC EDGAR. Dieselbe Meldung zählt nur einmal, Abschnitt 2.02 hat Vorrang. Einreichungsdatum und Ereignisdatum können abweichen. Bei unveränderter Archivversion werden die zuvor ausgewählten Metadaten wiederverwendet. Keine Volltext- oder Zahlenextraktion.
- Für Allianz, Bayer, Commerzbank, Merck KGaA, Qiagen und RWE erkennt feeds.py Ergebnis- und Unternehmensmeldungen aus den [RSS-Kanälen von FinanzNachrichten.de](https://www.finanznachrichten.de/service/rss.htm). Der Filter prüft ISIN, Emittent, Datierung und Ereignismuster. Es werden keine fremden Überschriften oder Meldungstexte gespeichert. Links öffnen separat. Der Feed ist eine Sekundärquelle für die Suche, kein selbstständiger Beleg für eine Signalkarte. Gruppenlinks bleiben Hinweise. Nur passende Einzelverweise werden als Fund geführt. Zwischen zwei Prüfungen können Meldungen aus dem kurzen Feed fallen.
- Der Monitor unterscheidet den automatischen Fund vom festen Beleg. Für die zusätzlichen Meldekanäle gilt ein Fenster von 185 Tagen. Nur neue qualifizierte Meldungen der letzten sieben Kalendertage können Signalkarten erzeugen. Bei HTTP-Fehlern die Angaben der jeweiligen Quelle prüfen.

## Quartalsberichte für den DAX 40

- dax40.csv ordnet den 40 Unternehmen der Beobachtungsliste jeweils ISIN und Suchnamen zu. Änderungen der Indexzusammensetzung erfordern einen Abgleich mit sources.csv.
- archive.py durchsucht über die ISIN bzw. die Downloadseiten der Commerzbank das öffentliche Handelsblatt-IR-Center. Jeder der drei geplanten Läufe prüft bis zu 14 Unternehmen, ein manueller Prüflauf zwei. Im Zeitplan älteste Versuche zuerst, höchstens einmal am Berliner Kalendertag. Manuelle Läufe priorisieren offene Fälle für erneute Tests. Fresenius wird direkt über das offizielle Berichtsverzeichnis geprüft. Zwischen Archivabrufen liegen mindestens 61 Sekunden. Ein Abruffehler bleibt sichtbar.
- Deutsch und Englisch, bei gleichem Stichtag bevorzugt Deutsch. Q bezeichnet das einzelne Geschäftsquartal, M kumulierte Monate. Geschäftsjahresende ist bei Infineon und den drei Siemens-Werten September. Der Stichtag ist kein Publikationsdatum.
- Für 16 Unternehmen nutzt dax.py zusätzlich neue PDF-Links der Emittenten auf den in report_hosts.json hinterlegten Domains. tables.py prüft Unternehmensnamen, Einheiten, Berichtszeitraum und Reihenfolge der Vergleichsspalten oder eindeutige Textmuster. Kennzahlen und Währungen können sich unterscheiden. Es entsteht keine automatische Anlageempfehlung.
- Gespeichert werden Fundstellen, Prüfstatus und extrahierte Fakten. Die ersten 16 Seiten werden flüchtig verarbeitet, ZIP nur mit einer einzelnen PDF bis 35 MB. Bei fehlender eindeutiger Zuordnung bleibt der letzte bestätigte Wert mit Zeitraum erhalten. Ein neuer Archivfund ohne geprüfte Kennzahl wird gesondert angezeigt.
- Investegate liefert verlinkte EQS-Kapitalmarktmitteilungen für RWE und Bayer. Der expertenReport-Feed liefert zusätzliche Allianz-Hinweise. Nur datierte Links mit passendem Emittenten werden übernommen. Hinweise und Pflichtmeldungen sind keine automatisch bestätigten Investitionsthesen.

### Ergänzungen für die 17 zuvor offenen Unternehmen

- quarter_sources.json enthält 16 öffentliche Unternehmensverzeichnisse. Für SAP gilt die nominale Umsatzveränderung gegenüber dem Vorjahresquartal laut SAP News Center. Für E.ON wertet quarterly.py die Finanzkennzahlen des deutschen Originalberichts im Handelsblatt-IR-Center aus. Der Direktabruf bei E.ON war gesperrt.
- Der erste Tageslauf prüft die zusätzlichen Verzeichnisse. Eine unveränderte Dokumentadresse löst keinen erneuten Download aus. Korrekturen unter derselben Adresse können dadurch unentdeckt bleiben. Die ISIN-Suche läuft zusätzlich nach ihrem eigenen Zeitplan.
- Berichte und Ergebnisveröffentlichungen werden anhand von Firma, Berichtszeitraum, Tabellenstruktur bzw. Textmuster und Einheit geprüft. Bei Continental gilt der Umsatz fortgeführter Aktivitäten, bei Hochtief der operative Konzerngewinn, bei Hannover Rück der Bruttorückversicherungsumsatz und bei Qiagen der Nettoumsatz in USD. Q4 bei Infineon endet im September.
- Ein Link zur Kennzahl führt zum Originalbeleg, der Link zur Zusatzquelle zur Übersicht. Reine Ergebnismeldungen ersetzen keine vollständige Prüfung des Abschlusses. Unbekannte Formate führen zu einem Prüfhinweis. Keine Übernahme von Meldungstexten oder PDF-Dateien ins Repository.

## Internationale Berichtsüberwachung

- Die übrigen 160 Unternehmen nutzen je nach Emittent SEC-Daten, bestehende Unternehmensfeeds und zusätzliche Finanzverzeichnisse. Eine aktivierte Suche garantiert keinen Fund. Der Quellenmonitor unterscheidet verlinkte Berichte, ausgelesene Werte und offene Fälle. Bei mehr als 185 Tagen seit Berichtsende erscheint ein Altershinweis.
- financials.py prüft täglich die Revision des [SEC Company Facts-Spiegels](https://huggingface.co/datasets/japan-opendata/us-sec-edgar-company-facts-xbrl) von Japan Open Data Lab (CC0, wöchentliche Aktualisierung). 73 US- und zehn europäische Firmen sind über xbrl.json zugeordnet. Neue Versionen werden dateiweise temporär eingelesen. Datumsgrenzen, Währung, Form, Laufzeit und SEC-Kennung werden geprüft. Die Links führen zum SEC-Einreichungsverzeichnis. 12M bezeichnet das Geschäftsjahr, kein errechnetes Einzelquartal.
- interims.py prüft Ergebnisankündigungen auf einen abgeschlossenen Zeitraum und Beträge mit Einheit. Terminankündigungen werden ausgeschlossen. europe.py prüft öffentliche Emittentenverzeichnisse und deutsche IR-Berichte ergänzend. Ein älterer Wert ersetzt nie eine neuere Kennzahl. Veränderte Layouts und unklare Spalten bleiben offen.
- Der Filter für verfügbare Kennzahlen umfasst auch ältere Werte. Der Filter für offene Kennzahlen schließt neue Berichte mit noch ungeprüften Zahlen ein. Ein Unternehmen kann daher in beiden Filtern stehen.
- releases.py liest für 17 Emittenten mit verkürztem RSS-Text zusätzlich den verlinkten Originalbeitrag. Bei ausgewählten Unternehmen erscheinen operative Größen, verwaltetes Vermögen, Margen oder Wachstumsraten. Die Kennzahlen sind daher nicht direkt vergleichbar. Sectras zweites Geschäftsquartal endet im Oktober. Unbestätigte Perioden werden nicht hochgerechnet.
- periodic.py ergänzt den SEC-Spiegel und die Feeds durch öffentliche Ergebnisberichte von Sanofi, Catena und Vestas sowie die über Investegate veröffentlichten Finanzberichte von BP, Shell, Vodafone und Unilever. Verwendet werden die Zahlen aus den Tabellen der Unternehmen. Bei Vodafone endet das erste Geschäftshalbjahr im September des vorangehenden Kalenderjahres.

## Signalerkennung ab 2. Januar 2027

Alle 200 Unternehmen nutzen für datierte eigene Meldungen die gleichen Regeln in radar.classify und events.py. Abdeckung je nach verfügbarem RSS- oder IR-Kanal, Sprache und eindeutigem Wortlaut. Keine Umdeutung von Registerpflege, Sekundärtreffern oder Metadaten in Zahlen. Das Siebentagefenster, Linkprüfung, Dublettenprüfung und bisherige Karten bleiben bestehen.

- Deutsch und Englisch. Prognoseänderungen, Gewinnwarnungen, Aufträge, strategische Kooperationen, Übernahmevereinbarungen und Vollzug, Beteiligungen, Dividendenänderungen und Rückkaufprogramme. Programmstart bedeutet keine Ausführung. Ein einzelner Beleg reicht nur für mittlere Belegstärke. Ein Anstieg allein ist kein Kaufsignal.
- Explizite Prozentänderungen von Umsatz und Gewinn mit Vorjahresbezug aus Meldungen. Keine Hochrechnung aus einem einzelnen Wert. Ab 20 Prozent absoluter Änderung nach Rundung auf eine Dezimalstelle Kennzeichnung als auffällig. Das ist eine Prüfschwelle, keine statistische Signifikanz.
- Für die 83 SEC-Zuordnungen zusätzlich Quartalspaare im selben XBRL-Bericht und Datenpaket mit identischer Kennzahl und Währung, 80 bis 101 Tagen und maximal sieben Tagen Längendifferenz. Nur eindeutiger positiver Vorjahreswert. Berechnung 100 × (aktuell − Vorjahr) / Vorjahr. Die stärkere Änderung bestimmt die Kurzfassung. Einreichungsdatum zählt, weder Abrufzeit noch Quartalsende. Verzögerungen des Datenlieferanten können das Zeitfenster überschreiten.
- Nur Fakten, eigene Einordnung, Gegenargument, offene Frage und Quellenlink speichern. Kein Nachrichtentext. Automatische Muster können Meldungen übersehen oder falsch zuordnen. Tests mit synthetischen Beispielen bleiben vom Dashboard getrennt.

## Berichtsabruf ab 2. Januar 2027

Für 34 DAX-Unternehmen bleibt die bisherige Archivsuche aktiv. Für sechs weitere ersetzt die Prüfung des Emittentenarchivs die ISIN-Suche. Infineon, Scout24 und Hannover Rück verwenden die Verzeichnisse in quarter_sources.json. Brenntag, Fresenius Medical Care und Mercedes-Benz Group nutzen die Berichtssuche aus ir.csv und die Domainprüfung aus report_hosts.json. Ein Bericht muss sich mit Stichtag und Kennzahl auslesen lassen. Am selben Tag bereits geprüfte unveränderte Treffer werden wiederverwendet.

Hochtief nutzt das IR-Center mit dem deutschen Originalbericht anstelle des nicht zuverlässig erreichbaren zusätzlichen Verzeichnisses. Valiant nutzt den Presseportal-Kanal 100004287 der Bank und den datierten Einzelbeleg für die Veränderung des Konzerngewinns. Bei einem Fehler bleiben letzte bestätigte Kennzahlen und Stichtage erhalten. Ausfälle werden getrennt von der Erreichbarkeit des Nachrichtenkanals angezeigt.

## Vorjahresquartale außerhalb der SEC

comparison.py verarbeitet die übrigen 117 Unternehmen nach dem Zusammenführen der Quellen. Die Zahl der verfügbaren Paare steht getrennt von der Unternehmenszahl im Quellenmonitor. Fehlende Vergleichsdaten sind kein Ausfall des Nachrichtenkanals.

- Einzelquartale aus nebeneinanderstehenden Jahreswerten im Bericht, datierten Unternehmensmeldungen mit Vorjahresbezug oder einer Historie von bis zu neun Einzelquartalen pro Unternehmen. In der Historie stehen ausschließlich Zahlen, Kennzahl, Perioden, Datum soweit belegt und Quellenlink. Kein Volltext. Beim ersten Durchlauf wurden erkannte Tabellenpaare aus bereits verlinkten Berichten übernommen.
- Identische Kennzahl, Quartal, Einheit und Währung. Der Vergleich nutzt einen positiven Vorjahreswert. Keine Mischung mit Halbjahres-, Neunmonats- oder Ganzjahressummen, Stichtagszahlen, Margen und bereits berechneten Prozentänderungen. Bei abweichendem Geschäftsjahr gelten die Geschäftsquartale des Emittenten. Neu ausgewiesene Vergleichswerte im aktuellen Bericht haben Vorrang.
- Veränderung in Prozent gleich 100 mal Differenz geteilt durch Vorjahreswert, auf eine Nachkommastelle gerundet. Ab 20 Prozent in beide Richtungen auffällig. Keine Karte bei gerundet null. Nur datierte Veröffentlichungen innerhalb von sieben Berliner Kalendertagen und höchstens 130 Tage nach Quartalsende. Weder Abruf noch Berichtsende gelten als Veröffentlichung. Historische Vergleiche bleiben im Monitor. Die Dublettenprüfung gilt weiterhin.
- Bei zwei Dokumenten werden beide verlinkt. Das sind keine unabhängigen Bestätigungen. Automatische Auswertung kann etwa Änderungen im Konsolidierungskreis oder bei der Bilanzierung übersehen. Einzelberichte mit ungeeignetem Format oder fehlender Historie liefern erst bei ausreichender Datenlage einen Vergleich.

Bei fehlender Historie nutzt der Radar für Cision-Unternehmenskanäle die öffentliche Datumssuche für die ersten 91 Tage nach dem Vorjahresquartal. Ein Abruf pro fehlender Periode bei erfolgreicher Anfrage. Technische Fehler werden erneut versucht, bei HTTP 403 oder 429 pausiert der Archivzugriff. Die Suche übernimmt nur eindeutig zugeordnete Einzelquartale mit gleicher Kennzahl, Währung und Einheit. Ein abweichender Kontrollwert in Klammern sperrt den automatischen Vergleich. Eine Veränderung in Geldbeträgen vor dem gemeldeten Gesamtwert wird nicht als Gesamtwert verwendet.
