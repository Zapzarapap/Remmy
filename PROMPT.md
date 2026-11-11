# Prompt-Vorlage für Remmy-Lernsets

Kopiere den Block unten in ChatGPT, Claude, Gemini o. Ä. und ersetze **`[THEMA HIER EINTRAGEN]`**
(und bei Bedarf die Kartenzahl). Die Antwort der KI kopierst du komplett und fügst sie in Remmy
über **Einfügen** (Strg+Umschalt+V) ein – oder du speicherst sie als `.json`-Datei und importierst sie.

In der App erzeugt dir **KI-Prompt** (Strg+P) denselben Prompt mit Thema, Anzahl,
Schwierigkeit und Sprache zum Anklicken.

Tipps:

- Hänge dein Skript oder deine Notizen an und schreibe dazu: *„Nutze ausschließlich das angehängte Material."*
- Bricht die KI bei vielen Karten ab, schreibe *„Mach weiter mit neuen Karten, gleicher Titel"* und füge
  auch diese Antwort ein. Remmy bietet dann **Ergänzen** an.

````text
Erstelle ein Lernset mit 30 Lernkarten zum Thema: [THEMA HIER EINTRAGEN]

Schwierigkeit: Mittel – Verständnis und Zusammenhänge.
Sprache aller Inhalte: Deutsch.
Gib JEDER Karte Multiple-Choice-Optionen ("wrong").
Decke das Thema möglichst vollständig ab, von Grundlagen bis zu den wichtigsten Details, und formuliere jede Karte so, dass sie für sich allein verständlich ist.

FORMAT – halte dich exakt daran:
• Gib NUR gültiges JSON in EINEM Codeblock aus (```json … ```), ohne Text davor oder danach.
• Oberste Ebene: "remmy": 1, "title", "description" (1 Satz), "cards" (Liste).
• Jede Karte hat:
  – "question": die Frage (eindeutig, ohne Antwort-Hinweis).
  – "answer": die Antwort für die Karteikarte (knapp, max. 2 Sätze).
  – "explanation": 1–2 Sätze, WARUM die Antwort stimmt (Merkhilfe, Zusammenhang).
  – "chapter": Kapitel/Unterthema, damit man gezielt üben kann (3–8 Kapitel insgesamt).
  – "tags": 1–3 kurze Schlagworte (optional).
  – "wrong": 3 falsche, aber plausible Multiple-Choice-Optionen (siehe unten).
  – "correct": die richtige(n) MC-Option(en) als kurze Liste – nötig, wenn "answer" für eine
    MC-Option zu lang ist oder wenn mehrere Optionen richtig sind (max. 7 Optionen gesamt).
• Multiple-Choice-Regeln:
  – Falsche Optionen sind plausibel, fachlich eindeutig falsch und ähnlich lang wie die richtige.
  – Keine Optionen wie „Alle genannten“, „Keine der Antworten“ oder offensichtliche Witzantworten.
  – Eine falsche Option darf nie wörtlich einer richtigen entsprechen.
  – Bei ca. 15 % der Karten mehrere richtige Optionen (in "correct" auflisten).
• Verwende INNERHALB der Texte keine geraden Anführungszeichen ("), sondern „…“ oder '…' –
  sonst wird das JSON ungültig.
• Keine doppelten Fragen, kein Markdown innerhalb der Texte, Zeilenumbrüche nur als \n.

Falls du nicht alle Karten in einer Antwort schaffst: Gib so viele vollständige Karten wie möglich als gültiges JSON aus und schreibe danach nichts weiter – ich frage dann nach dem Rest (gleicher Titel, nur neue Karten).

BEISPIEL für das Format (Inhalt nur zur Veranschaulichung):
```json
{
  "remmy": 1,
  "title": "Lagerlogistik – Grundlagen",
  "description": "Lagerprinzipien, Kennzahlen und Kommissionierung",
  "cards": [
    {
      "chapter": "Lagerprinzipien",
      "tags": ["Grundlagen"],
      "question": "Welches Entnahmeprinzip eignet sich für verderbliche Ware?",
      "answer": "FIFO (First In – First Out): Die zuerst eingelagerte Ware wird zuerst entnommen.",
      "correct": ["FIFO"],
      "wrong": ["LIFO", "HIFO", "Festplatzlagerung"],
      "explanation": "Ältere Ware verlässt das Lager zuerst, dadurch läuft nichts ab."
    },
    {
      "chapter": "Kennzahlen",
      "tags": ["Kennzahlen", "Formel"],
      "question": "Welche Größen gehen in die Lagerumschlagshäufigkeit ein?",
      "answer": "Verbrauch (bzw. Wareneinsatz) einer Periode geteilt durch den durchschnittlichen Lagerbestand.",
      "correct": ["Verbrauch pro Periode", "Durchschnittlicher Lagerbestand"],
      "wrong": ["Lieferzeit", "Sicherheitsbestand", "Meldebestand"],
      "explanation": "Umschlagshäufigkeit = Verbrauch / Ø Lagerbestand – je höher, desto kürzer liegt Ware."
    },
    {
      "chapter": "Kommissionierung",
      "question": "Was versteht man unter dem Prinzip „Ware zum Mann“?",
      "answer": "Die Ware wird automatisch zum feststehenden Kommissionierer gebracht, statt dass er zum Lagerplatz läuft.",
      "explanation": "Spart Wegezeiten, typisch in automatisierten Kleinteilelagern (AKL)."
    }
  ]
}
```
````
