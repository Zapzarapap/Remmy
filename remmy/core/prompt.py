"""KI-Prompt zum Erzeugen von Remmy-Lernsets."""

from __future__ import annotations

DIFFICULTIES = {
    "basic": "Einsteiger – Grundbegriffe und Definitionen",
    "medium": "Mittel – Verständnis und Zusammenhänge",
    "advanced": "Fortgeschritten – Anwendung, Transfer und Details",
    "exam": "Prüfungsniveau – so, wie es in einer Klausur gefragt würde",
}
MC_SHARES = {
    "all": "Gib JEDER Karte Multiple-Choice-Optionen (\"wrong\").",
    "most": "Gib etwa drei Vierteln der Karten Multiple-Choice-Optionen (\"wrong\"); "
            "reine Wissens- oder Erklärfragen dürfen ohne bleiben.",
    "none": "Erstelle reine Karteikarten OHNE \"wrong\" und OHNE \"correct\".",
}
LANGUAGES = {"de": "Deutsch", "en": "Englisch"}

EXAMPLE = """{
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
}"""

FORMAT_RULES = """FORMAT – halte dich exakt daran:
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
• Keine doppelten Fragen, kein Markdown innerhalb der Texte, Zeilenumbrüche nur als \\n."""


def build_prompt(topic: str, count: int = 30, difficulty: str = "medium",
                 mc_share: str = "all", language: str = "de", extra: str = "",
                 with_material: bool = False) -> str:
    topic = topic.strip() or "[THEMA HIER EINTRAGEN]"
    lang = LANGUAGES.get(language, "Deutsch")
    parts = [
        f"Erstelle ein Lernset mit {count} Lernkarten zum Thema: {topic}",
        "",
        f"Schwierigkeit: {DIFFICULTIES.get(difficulty, DIFFICULTIES['medium'])}.",
        f"Sprache aller Inhalte: {lang}.",
        MC_SHARES.get(mc_share, MC_SHARES["all"]),
        "Decke das Thema möglichst vollständig ab, von Grundlagen bis zu den wichtigsten Details, "
        "und formuliere jede Karte so, dass sie für sich allein verständlich ist.",
    ]
    if with_material:
        parts.append("Nutze AUSSCHLIESSLICH das angehängte Material (Skript/Notizen) als Quelle "
                     "und halte dich an dessen Begriffe und Definitionen.")
    if extra.strip():
        parts.append(f"Zusätzliche Wünsche: {extra.strip()}")
    parts += [
        "",
        FORMAT_RULES,
        "",
        "Falls du nicht alle Karten in einer Antwort schaffst: Gib so viele vollständige Karten wie "
        "möglich als gültiges JSON aus und schreibe danach nichts weiter – ich frage dann nach "
        "dem Rest (gleicher Titel, nur neue Karten).",
        "",
        "BEISPIEL für das Format (Inhalt nur zur Veranschaulichung):",
        "```json",
        EXAMPLE,
        "```",
    ]
    return "\n".join(parts)
