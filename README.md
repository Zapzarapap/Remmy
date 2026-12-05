# Remmy

Kleine Lern-App für Windows: **Karteikarten und Multiple Choice** aus einer einzigen Datei,
mit **Leitner-System**, Prüfungsmodus und Statistik. Alles bleibt lokal auf deinem Rechner.

![Bibliothek](docs/bibliothek.png)

| Multiple Choice | Karteikarte (dunkel) |
| --- | --- |
| ![Multiple Choice](docs/multiple-choice.png) | ![Karteikarte](docs/karteikarte-dunkel.png) |

## Web-App (Handy & PC)

Im Ordner [docs/](docs/) liegt eine schlanke Browser-Version: Karteikarten, Multiple Choice und Leitner-System,
Import per Text oder Datei (auch `.remmy`-Sicherungen aus der Windows-App). Die Daten bleiben im Browser.

Online stellen: *Settings → Pages → Deploy from a branch* → `main` / `/docs`.
Auf dem iPhone in Safari öffnen und *Teilen → Zum Home-Bildschirm* wählen.

## Download

Unter **[Releases](../../releases/latest)** gibt es zwei Varianten:

- **Remmy-Setup-x.y.z.exe** (empfohlen): installiert Remmy für deinen Benutzer, ohne Administratorrechte,
  mit Startmenü-Eintrag und Deinstallation über die Windows-Einstellungen.
- **Remmy-x.y.z-portable.zip**: ohne Installation – entpacken und `Remmy.exe` im Ordner starten.

Dein Lernstand liegt getrennt vom Programm und bleibt bei Updates und beim Deinstallieren erhalten.
Für ein Update einfach das neue Setup ausführen.

Die Dateien sind nicht signiert. Windows zeigt deshalb evtl. *„Der Computer wurde durch Windows geschützt“*:
*Weitere Informationen → Trotzdem ausführen*.

Jeder Push auf `main` baut Setup und ZIP automatisch neu (Tab **Actions**): Tests, Build, Installieren/Starten/
Deinstallieren als Selbsttest, Virenscan mit Windows Defender, danach wird das Release aktualisiert.

## In einer Minute zum ersten Lernset

1. In Remmy **KI-Prompt** öffnen (Strg+P), Thema eintragen, **Prompt kopieren**.
2. Prompt in ChatGPT, Claude, Gemini o. Ä. einfügen – gern mit deinem Skript im Anhang.
3. Antwort kopieren, in Remmy **Einfügen** (Strg+Umschalt+V). Fertig.

Die Vorlage steht auch als Text in [PROMPT.md](PROMPT.md). Alternativ: Datei importieren (Strg+O),
per Drag & Drop ins Fenster ziehen oder Sets direkt in der App schreiben (**Neues Set**).

## Funktionen

- **Karteikarten**: Antwort aufdecken, selbst bewerten – 1 nicht gewusst · 2 teilweise · 3 gewusst.
- **Multiple Choice**: eine oder mehrere richtige Antworten, automatisch bewertet, Optionen jedes Mal neu gemischt.
- **Gemischt**: zufällig Karteikarte oder Multiple Choice.
- **Leitner-System** mit 5 Boxen: gewusst → eine Box weiter, teilweise → bleibt, nicht gewusst → zurück in Box 1.
  Wiederholung: Box 1 sofort · Box 2 nach 1 Tag · Box 3 nach 3 · Box 4 nach 7 · Box 5 nach 21 Tagen.
- **Erklärung** zu jeder Karte nach dem Antworten.
- **Prüfungsmodus**: zufällige Fragen, optionales Zeitlimit, Punkte, Note, Auflösung aller Fragen.
- **Karten pro Durchlauf**: 10 · 20 · 30 · 50 · 100. Du bekommst genau so viele Karten – zuerst die fälligen
  (schwächste zuerst), dann neue, dann vorgezogene. Weniger nur, wenn das Set nicht mehr hergibt.
- **Später zeigen** (Taste S): Karte überspringen, sie kommt erst in der nächsten Sitzung wieder.
  Box und Statistik bleiben unverändert.
- **Kapitel & Tags** zum gezielten Üben, außerdem „nur schwache Karten“ und „nur neue Karten“.
- **Bibliothek** mit beliebig vielen Sets, je eigenem Fortschritt; unterbrochene Sitzungen lassen sich fortsetzen.
- **Statistik**: Boxen, Trefferquote, Aktivität der letzten 30 Tage, Kapitel-Fortschritt, schwierigste Karten.
- **Editor**: Sets in der App erstellen, bearbeiten, exportieren.
- **Pet Mode** (Einstellungen, standardmäßig aus): ein Pixel-Haustier, das unten am Fensterrand lebt – siehe unten.
- **Hell/Dunkel** (Strg+D) und komplette **Tastatursteuerung** (F1 zeigt alle Kürzel).

## Pet Mode

![Pet Mode](docs/pet-mode.png)

In den Einstellungen einschalten, Tier wählen (Hund, Katze, Vogel, Schildkröte, Otter) und benennen.
Für jede gelernte Karte gibt es 1 Token, +5 für jeden Durchlauf ab 5 Karten, einen Bonus für Lernserien
und für Prüfungen. Zum Start gibt es 150 Tokens. Tokens werden auch gesammelt, während der Modus aus ist.

Im Shop (Strg+T oder Klick auf das Gehege): 7 Lebensräume (Otter und Schildkröte leben am Wasser),
je 3 Rückzugsorte pro Tier, Spielzeug, Snacks und Deko. Das Tier lebt, schläft, spielt, schwimmt und frisst
von selbst; im Dunkelmodus ist es Nacht. Während des Lernens sitzt es nur klein in der Ecke.
Es muss nicht versorgt werden – Snacks machen ihm einfach Freude.

In Bibliothek und Set-Ansicht läuft das Tier ohne Rahmen in einem eigenen Streifen am unteren Rand
(überdeckt nichts), wahlweise links oder rechts. Der **ruhige Modus** (Standard) lässt es dort meist
dösen; die große Haustier-Seite bleibt lebendig.

## Dateiformat

Eine Lerndatei ist JSON (UTF-8, Endung `.json`). Minimal genügen `question` und `answer`:

```json
{
  "remmy": 1,
  "title": "Lagerlogistik – Grundlagen",
  "description": "Lagerprinzipien und Kennzahlen",
  "cards": [
    {
      "question": "Welches Entnahmeprinzip eignet sich für verderbliche Ware?",
      "answer": "FIFO (First In – First Out): Die zuerst eingelagerte Ware wird zuerst entnommen.",
      "correct": ["FIFO"],
      "wrong": ["LIFO", "HIFO", "Festplatzlagerung"],
      "explanation": "Ältere Ware verlässt das Lager zuerst, dadurch läuft nichts ab.",
      "chapter": "Lagerprinzipien",
      "tags": ["Grundlagen"]
    }
  ]
}
```

| Feld | Pflicht | Bedeutung |
| --- | --- | --- |
| `title` | empfohlen | Name des Sets (sonst der Dateiname) |
| `description` | nein | Kurzbeschreibung |
| `cards[].question` | **ja** | Frage |
| `cards[].answer` | **ja** | Antwort auf der Karteikarte |
| `cards[].wrong` | nein | Falsche Optionen. Sobald vorhanden, kann die Karte als Multiple Choice abgefragt werden |
| `cards[].correct` | nein | Richtige MC-Option(en). Leer = `answer` ist die richtige Option. Mehrere Einträge = mehrere richtige Antworten |
| `cards[].explanation` | nein | Kurze Erklärung, erscheint nach dem Antworten |
| `cards[].chapter` | nein | Kapitel zum Filtern |
| `cards[].tags` | nein | Schlagworte zum Filtern |

Höchstens 8 Optionen pro Karte. Der Import verzeiht typische KI-Eigenheiten (Text um das JSON,
Codeblöcke, Kommas am Ende, deutsche Feldnamen wie `frage`/`antwort`) und nennt bei echten Fehlern
die Karte und das Feld. Ein vollständiges Beispiel liegt in [examples/beispiel.json](examples/beispiel.json).

Wird ein Set mit gleichem Titel erneut importiert, fragt Remmy: **Ergänzen**, **Ersetzen** oder
**Als neues Set**. Der Lernfortschritt gleicher Fragen bleibt dabei erhalten.

## Wo liegen meine Daten? Sicherung & Umzug

Unter `%APPDATA%\Remmy`, getrennt vom Programm. **Updates und Neuinstallationen behalten alles** –
auch beim Deinstallieren bleiben die Daten liegen.

Für einen neuen Rechner oder als Absicherung: **Einstellungen → Daten sichern**

- **Sicherung exportieren …** speichert alles in eine Datei (`Remmy-Sicherung_JJJJ-MM-TT.remmy`):
  Lernsets, Fortschritt, Prüfungen, Haustier, Tokens, Gekauftes und Einstellungen.
- **Sicherung importieren …** zeigt vorher, was drin ist, und ersetzt dann den aktuellen Stand.
  Der bisherige Stand wird davor automatisch im Datenordner unter `Sicherungen` abgelegt.

Neuere Remmy-Versionen lesen auch ältere Sicherungen.

## Selbst bauen / entwickeln

```
pip install -r requirements-dev.txt
python run_remmy.py                 # starten
python -m pytest -q tests           # Tests
python -m PyInstaller Remmy.spec    # dist/Remmy/Remmy.exe
iscc /DAppVersion=1.3.0 installer\remmy.iss   # dist/Remmy-Setup.exe (Inno Setup 6)
```

Python 3.13, PySide6 (Qt 6). Schrift: [Inter](https://rsms.me/inter/) (SIL Open Font License).
