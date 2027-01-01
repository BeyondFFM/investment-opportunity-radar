# Quellenmonitor

Die Liste in sources.csv ordnet jedem Unternehmen einen öffentlichen RSS-Kanal zu. Die Region bezeichnet den Konzernsitz. Bei regionalen Pressestellen steht der Absender unter dem Unternehmensnamen. Die Abdeckung ist auf die jeweilige Meldungsauswahl und das Zeitfenster des Feeds beschränkt.

- Die drei Läufe verwenden Europe/Berlin. Sie lesen nur veröffentlichte RSS-Kanäle. Kanäle desselben Hosts werden nacheinander abgerufen. Bei Sperre oder Ratenbegrenzung entfallen die weiteren Abrufe dieses Hosts im Lauf.
- Erreichbar bedeutet, dass mindestens ein datierter Eintrag mit einem passenden Link verarbeitet werden konnte. Eine mehr als 90 Tage alte jüngste Meldung wird zusätzlich gekennzeichnet. Bei Ausfall bleiben die letzten erfolgreichen Zeitangaben sichtbar.
- Geprüft zählt auswertbare Meldungen der letzten sieben Berliner Kalendertage, auch bei erneutem Abruf. Die Auswertung nutzt Muster für ausgewählte deutsch- und englischsprachige Meldungen. Bei Neuaufnahmen muss die Meldung zu einem überwachten Kanal passen. Kein Volltextarchiv, keine automatische Vollständigkeits- oder Rechtegarantie.
- Dubletten sind Signalkandidaten mit bekannter URL oder identischem Unternehmen, Datum, Typ und Kurzfassung. Verschiedene Auftragswerte am selben Tag bleiben unterscheidbar. Semantische Ähnlichkeit wird nicht geprüft.
- Neue Signale sind nur die erstmals veröffentlichten Treffer des letzten Laufs. Alle bisherigen Signale bleiben in index.html erhalten. Die Berichte des Laufs stehen unter Berichte. Die Kartenfilter verändern die Kennzahlen des Quellenmonitors nicht.
- Keine API-Schlüssel, externen KI-Dienste oder kostenpflichtigen Runner. Bei Fehlern den Actions-Lauf und seinen Zeitstempel prüfen. Ein gescheiterter Deployment-Lauf kann die vorherige Ansicht online lassen.

Vor Anpassungen python3 -m unittest ausführen. Quellen-IDs mit ci- nutzen öffentliche Cision-Newsrooms, de- und ch- die Newsrooms auf Presseportal, andere IDs die direkten Unternehmensdomains.
