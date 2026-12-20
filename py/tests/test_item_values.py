"""An object's values by name (dbat/item_values.py): each item type's fields, the values by name and back unchanged
whatever they are, the files' old list form read as names, and what isn't a type's value refused."""

from __future__ import annotations

import random

import pytest
from jsonschema import Draft7Validator

from dbat.consts import NUM_OBJ_VAL_POSITIONS, ContainerFlag, ItemType
from dbat.harness import th
from dbat.item_values import ITEM_VALUES, ValueKind, WrongValues, named_values, positional_values
from dbat.net.admin_schema import model_schema
from dbat.storage.content_json import ObjectPrototypeFile, object_document


def test_each_type_names_each_place_once() -> None:
    for item, fields in ITEM_VALUES.items():
        assert len({f.at for f in fields}) == len(fields), item
        assert len({f.name for f in fields}) == len(fields), item
        assert all(0 <= f.at < NUM_OBJ_VAL_POSITIONS for f in fields)
        assert {"health", "max_health", "material"} <= {f.name for f in fields}


def test_any_values_by_name_and_back() -> None:
    rng = random.Random(5)
    picks = (0, 0, 0, -1, 1, 2, 3, 7, 15, 16, 20, 99, 300, 4000, 18802, 60000, -32000, 2**31 - 1)
    for item in ItemType:
        for _ in range(200):
            value = [rng.choice(picks) for _ in range(NUM_OBJ_VAL_POSITIONS)]
            named, unnamed = named_values(item, value)
            assert positional_values(item, named, unnamed) == value, (item, value, named)


def test_names_for_what_values_mean() -> None:
    value = [0] * NUM_OBJ_VAL_POSITIONS
    value[0:4] = [20, 13, 1, 0]
    value[7] = 9
    named, unnamed = named_values(ItemType.DRINK_CONTAINER, value)
    assert named == {"capacity": 20, "amount": 13, "liquid": "beer", "material": "steel"} and unnamed == {}
    value[0:4] = [3935, 15, -1, 1]
    value[8] = value[9] = 20
    value[12] = 4
    named, unnamed = named_values(ItemType.VEHICLE, value)
    assert named == {
        "interior": 3935, "flags": ["closeable", "pickproof", "closed", "locked"], "key": None, "appearance": 1,
        "material": "steel", "lock_dc": 20, "hide_dc": 20,
    }  # fmt: skip
    assert unnamed == {12: 4}
    named, _ = named_values(ItemType.CONTAINER, [100, (ContainerFlag.CLOSEABLE | ContainerFlag.CLOSED).value, 2328])
    assert named == {"capacity": 100, "flags": ["closeable", "closed"], "key": 2328}
    named, _ = named_values(ItemType.SCROLL, [12, 56, -1, 0])
    assert named == {"level": 12, "spell1": "identify", "spell2": None}
    assert named_values(ItemType.WEAPON, [0, 0, 0, 0, 0, 0, 2])[0] == {"crit_type": "x4"}


def test_a_number_that_names_nothing_stays_a_number() -> None:
    named, _ = named_values(ItemType.DRINK_CONTAINER, [0, 0, 999, 0, 0, 0, 0, -3])
    assert named == {"liquid": 999, "material": -3}
    assert named_values(ItemType.CONTAINER, [0, 1 << 9])[0] == {"flags": 1 << 9}


def test_the_files_old_list_read_by_name() -> None:
    f = ObjectPrototypeFile.model_validate(
        {
            "number": 5,
            "keywords": "pod",
            "short_description": "a pod",
            "long_description": "",
            "type": "vehicle",
            "values": [3935, 0, -1, 0, 100, 100, 0, 9, 0, 0, 0, 0, 7],
        }
    )
    assert f.values == {"interior": 3935, "key": None, "health": 100, "max_health": 100, "material": "steel"}
    assert f.unnamed_values == {"12": 7}


@pytest.mark.parametrize(
    ("item", "named", "unnamed", "told"),
    [
        (ItemType.WEAPON, {"capacity": 5}, {}, "weapon has no value 'capacity'"),
        (ItemType.DRINK_CONTAINER, {"liquid": "lava"}, {}, "drink_container's liquid can't be 'lava'"),
        (ItemType.CONTAINER, {"flags": ["sticky"]}, {}, "container's flags can't be ['sticky']"),
        (ItemType.CONTAINER, {"capacity": "big"}, {}, "container's capacity can't be 'big'"),
        (ItemType.CONTAINER, {"capacity": True}, {}, "container's capacity can't be True"),
        (ItemType.CONTAINER, {"capacity": None}, {}, "container's capacity can't be None"),
        (ItemType.CONTAINER, {}, {0: 5}, "container's value at 0 has a name"),
        (ItemType.CONTAINER, {}, {16: 5}, "an object has 16 values, not one at 16"),
    ],
)
def test_what_a_type_has_not_refused(
    item: ItemType, named: dict[str, object], unnamed: dict[int, int], told: str
) -> None:
    with pytest.raises(WrongValues, match=None) as e:
        positional_values(item, named, unnamed)  # pyright: ignore[reportArgumentType]
    assert told in str(e.value)


def test_every_choice_has_names() -> None:
    for fields in ITEM_VALUES.values():
        for f in fields:
            if f.kind in (ValueKind.CHOICE, ValueKind.TABLE, ValueKind.ATTACK, ValueKind.FLAGS):
                assert f.names() and len(f.names()) == len(f.titles()), f


def test_the_panels_form_for_each_type_takes_each_objects_values() -> None:
    g = th.th_boot_at(1_800_000_000)
    try:
        values = model_schema(g, ObjectPrototypeFile)["properties"]["values"]
        Draft7Validator.check_schema(values)
        assert values["x-by"] == "type" and set(values["x-by-type"]) == {t.name.lower() for t in ItemType}
        weapon = values["x-by-type"]["weapon"]["properties"]
        assert "mace" in weapon["weapon_type"]["enum"] and weapon["crit_range"]["maximum"] == 19
        assert values["x-by-type"]["scroll"]["properties"]["spell1"]["enum"][0] is None
        objects = [object_document(o) for o in g.object_prototypes.all()]
        assert objects
        for doc in objects:
            form = values["x-by-type"][doc.type]
            Draft7Validator.check_schema(form)
            problems = [e.message for e in Draft7Validator(form).iter_errors(doc.values)]  # pyright: ignore
            assert not problems, (doc.number, problems)
    finally:
        th.th_shutdown(g)
