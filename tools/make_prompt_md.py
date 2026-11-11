"""Schreibt PROMPT.md aus der Prompt-Vorlage der App (damit beides identisch bleibt)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remmy.core.prompt import build_prompt  # noqa: E402

HEAD = """# Prompt-Vorlage für Remmy-Lernsets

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
"""

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "..", "PROMPT.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEAD + build_prompt("", 30) + "\n````\n")
    print("ok")
