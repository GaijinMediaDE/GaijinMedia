# Beiträge für gaijinmedia.de

Jeder Ordner hier ist ein Website-Eintrag zu einer Story mit „Mehr in der Bio“.
Die Mac-App **Alpha Social Studio** legt die Ordner automatisch an – bitte nicht von Hand bearbeiten.

```
content/beitraege/<id>/
  beitrag.json     Angaben zum Beitrag (Format 1)
  bild-1.jpg …     Fotos (bild-1 = Titelbild), längste Seite 1600 px, ohne Metadaten
  vorschau-1.jpg   kleines Titelbild für die Karten (600 px)
```

Beim Veröffentlichen baut `tools/beitraege_build.py` daraus:
- gaijinmedia.de/neu – neueste Themen, sortiert nach „zuletzt_gezeigt“
- gaijinmedia.de/archiv – alle Beiträge mit Filter und Suche
- gaijinmedia.de/b/<id> – Detailseite
- „Neu“-Bereiche auf der Startseite und den Markenseiten

`"sichtbar": false` blendet einen Beitrag aus (die Dateien werden dann auch nicht veröffentlicht).
