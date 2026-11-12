import json
import random
from datetime import date, timedelta

import pytest

from remmy.core.cardformat import FormatError, parse_text, make_card_id, CardSet
from remmy.core.leitner import CardProgress, apply_rating, INTERVALS
from remmy.core.prompt import build_prompt, EXAMPLE
from remmy.core.session import (StudySession, Exam, select_cards, selection_breakdown, mc_rating, grade_for,
                                build_options, eligible_exam_cards)
from remmy.core.storage import Storage, SetProgress, streak

SAMPLE = {
    "title": "Test",
    "cards": [
        {"question": "Q1", "answer": "A1", "wrong": ["W1", "W2"], "chapter": "K1", "tags": ["t1"]},
        {"question": "Q2", "answer": "A2 lang", "correct": ["X", "Y"], "wrong": ["Z"], "chapter": "K2"},
        {"question": "Q3", "answer": "A3", "chapter": "K1", "tags": "t1, t2"},
    ],
}


# ------------------------------------------------------------------ Format

def test_parse_basic():
    cs, warns = parse_text(json.dumps(SAMPLE))
    assert cs.title == "Test" and len(cs.cards) == 3 and not warns
    c1, c2, c3 = cs.cards
    assert c1.has_mc and c1.mc_correct == ["A1"] and not c1.is_multi
    assert c2.has_mc and c2.is_multi and c2.flash_answer == "A2 lang"
    assert not c3.has_mc and c3.tags == ["t1", "t2"]
    assert cs.chapters == ["K1", "K2"] and cs.tags == ["t1", "t2"] and cs.mc_count == 2


def test_example_in_prompt_is_valid():
    cs, warns = parse_text(EXAMPLE)
    assert len(cs.cards) == 3 and not warns
    assert cs.cards[1].is_multi


def test_ai_output_tolerance():
    text = ("Hier ist dein Set:\n```json\n" + json.dumps(SAMPLE, indent=2)[:-1]
            + ",\n}\n```\nViel Erfolg!")
    text = text.replace('"W2"]', '"W2",]')
    cs, _ = parse_text(text)
    assert len(cs.cards) == 3


def test_german_keys_and_list_root():
    data = [{"Frage": "F", "Antwort": "A", "Falsch": ["B"], "Kapitel": "K", "Erklärung": "E"}]
    cs, warns = parse_text(json.dumps(data), fallback_title="Datei")
    assert cs.title == "Datei" and cs.cards[0].wrong == ["B"] and cs.cards[0].explanation == "E"
    assert any("Titel" in w for w in warns)


def test_options_with_index():
    data = {"title": "T", "cards": [{"question": "F", "options": ["a", "b", "c"], "correct": 1}]}
    cs, _ = parse_text(json.dumps(data))
    c = cs.cards[0]
    assert c.mc_correct == ["b"] and c.wrong == ["a", "c"] and c.flash_answer == "b"


@pytest.mark.parametrize("bad,needle", [
    ("", "leer"),
    ("{\"title\": \"x\"}", "cards"),
    ("{\"title\": \"x\", \"cards\": []}", "leer"),
    ("{\"cards\": [{\"answer\": \"a\"}]}", "Karte 1: \"question\""),
    ("{\"cards\": [{\"question\": \"q\", \"answer\": \"a\", \"wrong\": [\"A\"]}]}", "gleichzeitig"),
    ('{"cards": [{"question": "Was ist "FIFO"?", "answer": "a"}]}', "Anführungszeichen"),
    ('{"cards": [{"question": "q", "answer": "abgeschn', "abgeschnitten"),
])
def test_errors(bad, needle):
    with pytest.raises(FormatError) as ei:
        parse_text(bad)
    assert needle in str(ei.value)


def test_ids_stable_and_unique():
    data = {"title": "T", "cards": [{"question": "Gleich", "answer": "1"},
                                     {"question": "gleich ", "answer": "2"}]}
    cs, warns = parse_text(json.dumps(data))
    assert cs.cards[0].id == make_card_id("Gleich")
    assert cs.cards[1].id == cs.cards[0].id + "-2"
    assert warns  # Duplikat-Warnung
    # Roundtrip behält IDs
    cs2, _ = parse_text(cs.to_json())
    assert [c.id for c in cs2.cards] == [c.id for c in cs.cards]


def test_too_many_options_truncated():
    data = {"title": "T", "cards": [{"question": "q", "answer": "a",
                                     "wrong": [f"w{i}" for i in range(10)]}]}
    cs, warns = parse_text(json.dumps(data))
    assert len(cs.cards[0].wrong) == 7 and warns


# ----------------------------------------------------------------- Leitner

def test_leitner_flow():
    d = date(2026, 1, 1)
    p = CardProgress()
    assert p.is_new and not p.is_due(d)
    p = apply_rating(p, 3, d)
    assert p.box == 2 and p.due == (d + timedelta(days=INTERVALS[2])).isoformat()
    p = apply_rating(p, 2, d)
    assert p.box == 2
    for _ in range(5):
        p = apply_rating(p, 3, d)
    assert p.box == 5
    p = apply_rating(p, 1, d)
    assert p.box == 1 and p.is_due(d) and p.r1 == 1 and p.reviews == 8
    q = apply_rating(CardProgress(), 2, d)
    assert q.box == 1


# ----------------------------------------------------------------- Session

def make_cs():
    return parse_text(json.dumps(SAMPLE))[0]


def test_select_and_session_with_requeue_and_undo():
    cs = make_cs()
    prog = SetProgress()
    d = date(2026, 1, 1)
    cards = select_cards(cs, prog, "due", shuffle=False, on=d)
    assert [c.question for c in cards] == ["Q1", "Q2", "Q3"]
    s = StudySession.create(cards, "mixed", "due", requeue=True, rng=random.Random(1))
    assert s.items[2]["kind"] == "flash"  # Q3 hat keine MC-Optionen
    s.rate(1, prog, d)
    assert len(s.items) == 4 and s.items[-1]["id"] == cards[0].id
    s.rate(3, prog, d)
    assert s.can_undo and s.undo(prog)
    assert s.pos == 1 and cards[1].id not in prog.cards and prog.days[d.isoformat()] == 1
    s.rate(3, prog, d)
    s.rate(2, prog, d)
    s.rate(3, prog, d)          # erneute Abfrage von Q1 ändert Leitner nicht
    assert s.done and prog.cards[cards[0].id].box == 1
    assert s.counts() == {1: 1, 2: 1, 3: 1} and s.mistakes() == [cards[0].id]
    # Danach sind Q1 und Q3 (beide Box 1, heute fällig) fällig, Q2 (Box 2) erst morgen
    due = select_cards(cs, prog, "due", shuffle=False, on=d)
    assert [c.question for c in due][:2] in (["Q1", "Q3"], ["Q3", "Q1"])
    assert [c.question for c in due][2] == "Q2"          # aufgefüllt, weil noch Platz ist
    assert [c.question for c in select_cards(cs, prog, "due", count=2, shuffle=False, on=d)] \
        in (["Q1", "Q3"], ["Q3", "Q1"])
    assert [c.question for c in select_cards(cs, prog, "due", shuffle=False,
                                             on=d + timedelta(days=1))] != []
    weak = select_cards(cs, prog, "weak", shuffle=False, on=d)
    assert {c.question for c in weak} == {"Q1", "Q2", "Q3"}


def test_filters_and_counts():
    cs = make_cs()
    prog = SetProgress()
    assert len(select_cards(cs, prog, "all", chapters=["K1"], shuffle=False)) == 2
    assert len(select_cards(cs, prog, "all", tags=["t2"], shuffle=False)) == 1
    assert len(select_cards(cs, prog, "due", count=1, shuffle=False)) == 1
    assert len(select_cards(cs, prog, "all", count=2)) == 2
    assert len(select_cards(cs, prog, "due", count=20)) == 3   # mehr hat das Set nicht


def _big_set(n=60):
    return parse_text(json.dumps({"title": "Groß", "cards": [
        {"question": f"F{i}", "answer": f"A{i}"} for i in range(n)]}))[0]


def test_fill_to_count_priority():
    cs = _big_set(60)
    prog = SetProgress()
    d = date(2026, 3, 10)
    ids = [c.id for c in cs.cards]
    # 5 fällig (Box 1 heute), 10 gelernt & nicht fällig, Rest neu
    for i in range(5):
        prog.cards[ids[i]] = CardProgress(box=1, due=d.isoformat(), reviews=1)
    for i in range(5, 15):
        prog.cards[ids[i]] = CardProgress(box=3, due=(d + timedelta(days=i)).isoformat(), reviews=2)
    sel = select_cards(cs, prog, "due", count=20, shuffle=False, on=d)
    assert len(sel) == 20
    got = [c.id for c in sel]
    assert got[:5] == ids[:5]                    # fällige zuerst
    assert got[5:] == ids[15:30]                 # dann neue
    # ohne neue Karten: auffüllen mit vorgezogenen, früheste Fälligkeit zuerst
    for i in range(15, 60):
        prog.cards[ids[i]] = CardProgress(box=4, due=(d + timedelta(days=30 + i)).isoformat(), reviews=3)
    sel = select_cards(cs, prog, "due", count=10, shuffle=False, on=d)
    assert [c.id for c in sel] == ids[:10]
    b = selection_breakdown(sel, prog, d)
    assert b == {"due": 5, "new": 0, "early": 5}
    # 100 bei 60 Karten -> 60; gemischt bleibt es dieselbe Menge
    assert len(select_cards(cs, prog, "due", count=100, on=d)) == 60
    assert {c.id for c in select_cards(cs, prog, "due", count=20, on=d)} == \
        {c.id for c in select_cards(cs, prog, "due", count=20, shuffle=False, on=d)}
    # „zufällig aus allen“ liefert genau count verschiedene Karten
    r = select_cards(cs, prog, "all", count=30, rng=random.Random(4))
    assert len({c.id for c in r}) == 30


def test_skip_removes_card_and_undo():
    cs = make_cs()
    prog = SetProgress()
    d = date(2026, 1, 1)
    s = StudySession.create(cs.cards, "flash", "due", requeue=True, rng=random.Random(1))
    first = s.current["id"]
    s.rate(1, prog, d)                           # wird wiedervorgelegt
    assert sum(1 for it in s.items if it["id"] == first) == 2
    second = s.current["id"]
    assert s.skip() == second
    assert all(it["id"] != second for it in s.items[s.pos:]) and second not in prog.cards
    assert s.skipped == [second] and s.can_undo
    assert s.undo(prog)                          # Überspringen rückgängig
    assert s.current["id"] == second and s.skipped == [] and first in prog.cards
    s.skip()
    s.rate(3, prog, d)                           # dritte Karte
    assert s.current["id"] == first              # Wiedervorlage
    s.skip()                                     # auch Wiedervorlage überspringbar
    assert s.done and s.skipped == [second, first]
    assert prog.cards[first].box == 1            # Leitner bleibt wie bewertet
    assert second not in prog.cards and sum(prog.days.values()) == 2
    # gespeichert/fortgesetzt bleibt die Liste erhalten
    s2 = StudySession.create(cs.cards, "flash", "due", requeue=False, rng=random.Random(1))
    s2.skip()
    r = StudySession.from_dict(json.loads(json.dumps(s2.to_dict())), cs)
    assert r.skipped == s2.skipped and len(r.items) == 2
    # nächste Sitzung: übersprungene Karte ist wieder dabei
    assert second in {c.id for c in select_cards(cs, prog, "due", count=20, on=d)}


def test_session_roundtrip_and_resume_after_card_deleted():
    cs = make_cs()
    prog = SetProgress()
    s = StudySession.create(cs.cards, "mc", "all", True, random.Random(0))
    s.rate(3, prog)
    d = json.loads(json.dumps(s.to_dict()))
    cs.cards.pop(0)  # erste Karte gelöscht
    s2 = StudySession.from_dict(d, cs)
    assert s2 is not None and s2.pos == 0 and len(s2.items) == 2
    assert s2.items[1]["kind"] == "flash"


def test_mc_rating_and_options():
    assert mc_rating({1}, {1}) == 3 and mc_rating({1}, {2}) == 1 and mc_rating({1}, set()) == 1
    assert mc_rating({0, 1}, {0}) == 2 and mc_rating({0, 1}, {0, 2}) == 1
    assert mc_rating({0, 1, 2}, {0, 1, 3}) == 2
    cs = make_cs()
    opts, corr = build_options(cs.cards[1], random.Random(3))
    assert sorted(opts) == ["X", "Y", "Z"] and {opts[i] for i in corr} == {"X", "Y"}


def test_exam():
    cs = make_cs()
    assert len(eligible_exam_cards(cs, "mc")) == 2
    ex = Exam.create(cs, 10, "mixed", rng=random.Random(2))
    assert ex.total == 3
    for q in list(ex.questions):
        if q.kind == "mc":
            ex.answer(selected=set(q.correct))
        else:
            ex.answer(rating=2)
    assert ex.done and ex.points == 2.5 and round(ex.percent) == 83
    assert grade_for(ex.percent) == 2.0 and grade_for(49.9) == 5.0 and grade_for(100) == 1.0
    rec = ex.record()
    assert rec["total"] == 3 and len(ex.wrong_ids()) == 1


# ----------------------------------------------------------------- Storage

def test_storage_roundtrip(tmp_path):
    st = Storage(str(tmp_path))
    cs = make_cs()
    sid = st.add_set(cs)
    assert st.find_by_title("test") == sid
    prog = st.load_progress(sid)
    prog.get(cs.cards[0].id).box = 3
    prog.days["2026-01-01"] = 5
    st.save_progress(sid, prog)
    assert st.load_progress(sid).cards[cs.cards[0].id].box == 3
    # Ersetzen behält Fortschritt passender Karten
    cs2 = CardSet(title="Test", cards=cs.cards[:1])
    st.replace_set(sid, cs2)
    assert list(st.load_progress(sid).cards) == [cs.cards[0].id]
    added, updated = st.merge_into(sid, cs)
    assert (added, updated) == (2, 1) and len(st.load_set(sid).cards) == 3
    assert st.activity() == {"2026-01-01": 5}
    st.settings["theme"] = "dark"
    st.save_settings()
    assert Storage(str(tmp_path)).settings["theme"] == "dark"
    st.delete_set(sid)
    assert st.list_sets() == []


def test_storage_corruption(tmp_path):
    st = Storage(str(tmp_path))
    sid = st.add_set(make_cs())
    with open(st._progress_path(sid), "w") as f:
        f.write("{kaputt")
    assert st.load_progress(sid).cards == {}
    assert st.problems
    with open(tmp_path / "settings.json", "w") as f:
        f.write("[")
    st2 = Storage(str(tmp_path))
    assert st2.settings["theme"] == "system" and st2.problems


def test_streak():
    d = date(2026, 1, 10)
    days = {"2026-01-09": 3, "2026-01-08": 1, "2026-01-06": 2}
    assert streak(days, d) == 2
    days["2026-01-10"] = 1
    assert streak(days, d) == 3
    assert streak({}, d) == 0


def test_prompt():
    p = build_prompt("Thermodynamik", 25, "exam", "most", "de", "Fokus Hauptsätze", True)
    assert "Thermodynamik" in p and "25" in p and "Fokus Hauptsätze" in p and "```json" in p


def test_prompt_md_in_sync():
    import os
    root = os.path.join(os.path.dirname(__file__), "..")
    text = open(os.path.join(root, "PROMPT.md"), encoding="utf-8").read()
    assert build_prompt("", 30) in text, "PROMPT.md veraltet – tools/make_prompt_md.py ausführen"
    a = open(os.path.join(root, "examples", "beispiel.json"), encoding="utf-8").read()
    b = open(os.path.join(root, "remmy", "assets", "beispiel.json"), encoding="utf-8").read()
    assert a == b
