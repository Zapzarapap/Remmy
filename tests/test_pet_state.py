from datetime import date

import pytest

from remmy.pet.catalog import BY_ID, ITEMS, START_HABITAT
from remmy.pet.state import (MAX_GROUND_DECO, WELCOME_GIFT, PetError, PetState, fits_habitat,
                             streak_days)


def test_tokens_accumulate_without_pet(tmp_path):
    p = PetState(str(tmp_path))
    assert p.earn(3) == 3 and p.earn(-1) == -1 and p.earn(-10) == -2
    assert p.tokens == 0 and p.earned_total == 3
    p.earn(7)
    assert PetState(str(tmp_path)).tokens == 7


def test_choose_animal_gift_once_and_switch(tmp_path):
    p = PetState(str(tmp_path))
    assert p.choose_animal("dog") is True and p.tokens == WELCOME_GIFT
    assert p.setup.habitat == "meadow" and "meadow" in p.owned and p.name == "Bello"
    assert p.choose_animal("otter") is False and p.tokens == WELCOME_GIFT
    assert p.setup.habitat == "pond"
    p.set_name("  Flitzi   der  Otter mit sehr langem Namen ")
    assert p.name == "Flitzi der Otter"[:16]
    p.choose_animal("dog")
    assert p.name == "Bello"
    p.choose_animal("otter")
    assert p.name.startswith("Flitzi")
    with pytest.raises(PetError):
        p.choose_animal("drache")


def test_buy_place_and_rules(tmp_path):
    p = PetState(str(tmp_path))
    p.choose_animal("cat")
    p.earn(1000)
    with pytest.raises(PetError):
        p.buy("kennel")                      # Hundesache
    p.buy("cat_box")
    assert p.setup.home == "cat_box" and p.tokens == WELCOME_GIFT + 1000 - 40
    with pytest.raises(PetError):
        p.buy("cat_box")                     # doppelt
    p.buy("cat_tree")
    assert p.setup.home == "cat_tree" and "cat_box" in p.owned
    p.buy("picture")                         # nur im Zimmer -> gekauft, aber nicht aufgestellt
    assert "picture" in p.owned and "picture" not in p.setup.deco
    with pytest.raises(PetError):
        p.place("picture")
    p.buy("room")
    assert p.setup.habitat == "room"
    p.place("picture")
    p.buy("rug")
    for d in ("plant", "flowers", "gnome"):
        p.buy(d)
    assert len([d for d in p.setup.deco if BY_ID[d].slot in ("", "ground")]) == MAX_GROUND_DECO
    p.buy("stones")                          # Boden voll -> nur gekauft
    assert "stones" in p.owned and "stones" not in p.setup.deco
    with pytest.raises(PetError):
        p.place("stones")
    p.remove("plant")
    p.place("stones")
    # zurück auf die Wiese: Bild und Teppich fliegen raus, Rest bleibt
    p.place("meadow")
    assert "picture" not in p.setup.deco and "rug" not in p.setup.deco and "stones" in p.setup.deco
    p2 = PetState(str(tmp_path))
    assert p2.setup.to_dict() == p.setup.to_dict() and p2.tokens == p.tokens


def test_not_enough_tokens_and_snacks(tmp_path):
    p = PetState(str(tmp_path))
    p.choose_animal("turtle")
    with pytest.raises(PetError, match="fehlen"):
        p.buy("beach")
    p.buy("salad"); p.buy("salad"); p.buy("strawberry")
    assert p.snacks == {"salad": 2, "strawberry": 1}
    assert [(i.id, n) for i, n in p.snacks_for_pet()] == [("salad", 2), ("strawberry", 1)]
    p.feed("salad"); p.feed("salad")
    assert "salad" not in p.snacks and p.fed_total == 2
    with pytest.raises(PetError):
        p.feed("salad")
    p.choose_animal("dog")
    assert p.snacks_for_pet() == []          # Erdbeere ist nichts für den Hund
    with pytest.raises(PetError):
        p.feed("strawberry")


def test_water_animals_only_water_habitats(tmp_path):
    p = PetState(str(tmp_path))
    p.choose_animal("otter")
    p.earn(5000)
    with pytest.raises(PetError):
        p.buy("meadow")
    p.buy("otter_raft")
    assert p.setup.home == "otter_raft"
    p.buy("creek")
    assert p.setup.habitat == "creek" and p.setup.home == "otter_raft"
    p.buy("lilies")
    assert "lilies" in p.setup.deco
    for it in ITEMS:
        if it.kind == "habitat":
            assert ("otter" in it.animals) == (it.id in ("pond", "creek", "beach"))
    assert fits_habitat(BY_ID["lilies"], "meadow") and not fits_habitat(BY_ID["lilies"], "pond")


def test_rewards_and_streak(tmp_path):
    p = PetState(str(tmp_path))
    d = date(2026, 3, 3)
    assert p.session_reward(3, 4, d) == {"session": 0, "streak": 0}
    assert p.session_reward(10, 4, d) == {"session": 5, "streak": 8}
    assert p.session_reward(10, 4, d) == {"session": 5, "streak": 0}      # Serienbonus 1× pro Tag
    assert p.session_reward(10, 30, date(2026, 3, 4))["streak"] == 14
    assert p.exam_reward(10, True) == 10 and p.exam_reward(3, False) == 1
    assert streak_days({"2026-03-02": 1, "2026-03-03": 2}, d) == 2


def test_every_item_has_valid_art():
    from remmy.pet.sprites import validate
    for it in ITEMS:
        if it.kind != "habitat":
            validate(it.art())
    for a, h in START_HABITAT.items():
        assert a in BY_ID[h].animals


def test_start_habitat_is_free(tmp_path):
    p = PetState(str(tmp_path))
    p.choose_animal("bird")
    assert "forest" in p.owned and p.setup.habitat == "forest" and p.tokens == WELCOME_GIFT


def test_corrupt_file(tmp_path):
    (tmp_path / "pet.json").write_text("{kaputt", encoding="utf-8")
    p = PetState(str(tmp_path))
    assert p.tokens == 0 and not p.has_pet
    (tmp_path / "pet.json").write_text('{"tokens": "x", "animal": "dino", "owned": ["kennel", "nix"],'
                                       '"setups": {"dog": {"habitat": "pond", "home": "cat_tree"}}}',
                                       encoding="utf-8")
    p = PetState(str(tmp_path))
    assert p.tokens == 0 and p.animal == "" and p.owned == {"kennel"}
    assert p.setups["dog"].habitat == "pond" and p.setups["dog"].home == ""
