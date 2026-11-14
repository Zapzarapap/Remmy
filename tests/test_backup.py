import json
import os
import zipfile

import pytest

from remmy.core.backup import (BackupError, export_backup, import_backup, read_backup, SAFETY_DIR)
from remmy.core.cardformat import parse_text
from remmy.core.storage import Storage
from remmy.pet.state import PetState


def make_state(root):
    st = Storage(root)
    cs, _ = parse_text(json.dumps({"title": "Set A", "cards": [{"question": "Q1", "answer": "A1"},
                                                                {"question": "Q2", "answer": "A2"}]}))
    sid = st.add_set(cs)
    prog = st.load_progress(sid)
    prog.get(cs.cards[0].id).box = 4
    prog.days["2026-11-01"] = 7
    st.save_progress(sid, prog)
    st.settings["theme"] = "dark"
    st.settings["session_size"] = 50
    st.settings["geometry"] = "ALT"
    st.save_settings()
    p = PetState(root)
    p.choose_animal("otter")
    p.set_name("Flitzi")
    p.earn(500)
    p.buy("otter_raft")
    return st, sid


def test_roundtrip_to_fresh_install(tmp_path):
    a, b = str(tmp_path / "alt"), str(tmp_path / "neu")
    st, sid = make_state(a)
    dest = str(tmp_path / "x.remmy")
    info = export_backup(a, dest)
    assert (info.sets, info.cards, info.animal, info.pet_name) == (1, 2, "otter", "Flitzi")
    assert info.tokens == 150 + 500 - 140
    info2 = read_backup(dest)
    assert info2.tokens == info.tokens and info2.created_text()
    # frische Installation mit anderen Daten
    nb = Storage(b)
    nb.settings["geometry"] = "NEU"
    nb.save_settings()
    cs, _ = parse_text(json.dumps({"title": "Weg", "cards": [{"question": "x", "answer": "y"}]}))
    nb.add_set(cs)
    before = import_backup(b, dest)
    assert os.path.exists(before) and os.path.dirname(before).endswith(SAFETY_DIR)
    nb2 = Storage(b)
    assert [i.title for i in nb2.list_sets()] == ["Set A"]
    prog = nb2.load_progress(sid)
    assert max(p.box for p in prog.cards.values()) == 4 and prog.days == {"2026-11-01": 7}
    assert nb2.settings["theme"] == "dark" and nb2.settings["session_size"] == 50
    assert nb2.settings["geometry"] == "NEU"                 # Fenstergröße bleibt vom Rechner
    p = PetState(b)
    assert p.animal == "otter" and p.name == "Flitzi" and p.tokens == info.tokens
    assert p.setup.home == "otter_raft"
    # die Vorab-Sicherung enthält den alten Stand
    assert read_backup(before).sets == 1 and read_backup(before).animal == ""


def test_invalid_files(tmp_path):
    root = str(tmp_path / "d")
    Storage(root)
    with pytest.raises(BackupError, match="keine gültige"):
        p = tmp_path / "kaputt.remmy"
        p.write_bytes(b"nix")
        read_backup(str(p))
    z = tmp_path / "fremd.remmy"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("hallo.txt", "x")
    with pytest.raises(BackupError, match="keine Remmy"):
        read_backup(str(z))
    z2 = tmp_path / "boese.remmy"
    with zipfile.ZipFile(z2, "w") as f:
        f.writestr("manifest.json", json.dumps({"format": "remmy-backup", "version": 1}))
        f.writestr("../../evil.json", "{}")
    with pytest.raises(BackupError, match="Unerwartete"):
        read_backup(str(z2))
    z3 = tmp_path / "neu.remmy"
    with zipfile.ZipFile(z3, "w") as f:
        f.writestr("manifest.json", json.dumps({"format": "remmy-backup", "version": 99}))
    with pytest.raises(BackupError, match="neueren"):
        read_backup(str(z3))
    z4 = tmp_path / "defekt.remmy"
    with zipfile.ZipFile(z4, "w") as f:
        f.writestr("manifest.json", json.dumps({"format": "remmy-backup", "version": 1}))
        f.writestr("sets/a.json", "{kaputt")
    st = Storage(root)
    cs, _ = parse_text(json.dumps({"title": "Bleibt", "cards": [{"question": "x", "answer": "y"}]}))
    st.add_set(cs)
    with pytest.raises(BackupError, match="beschädigt"):
        import_backup(root, str(z4))
    assert [i.title for i in Storage(root).list_sets()] == ["Bleibt"]   # nichts verändert


def test_empty_backup_restores_empty_state(tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    Storage(a)
    dest = str(tmp_path / "leer.remmy")
    info = export_backup(a, dest)
    assert info.sets == 0 and info.animal == ""
    make_state(b)
    import_backup(b, dest)
    assert Storage(b).list_sets() == [] and not PetState(b).has_pet
