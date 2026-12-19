from typing import Any

from prettyfmt import abbrev_obj


def test_circular_dict():
    d: dict[str, Any] = {"key": "value"}
    d["self"] = d
    result = abbrev_obj(d)
    assert "<circular reference>" in result
    assert "key=value" in result


def test_circular_list():
    lst: list[Any] = ["item1", "item2"]
    lst.append(lst)
    result = abbrev_obj(lst)
    assert "<circular reference>" in result
    assert "item1" in result
    assert "item2" in result


def test_mutual_reference():
    d1: dict[str, Any] = {"name": "dict1"}
    d2: dict[str, Any] = {"name": "dict2"}
    d1["other"] = d2
    d2["other"] = d1
    result = abbrev_obj(d1)
    assert "<circular reference>" in result
    assert "name=dict1" in result
    assert "name=dict2" in result


def test_nested_circular():
    d1: dict[str, Any] = {"level": 1}
    d2: dict[str, Any] = {"level": 2, "parent": d1}
    d3: dict[str, Any] = {"level": 3, "parent": d2}
    d1["child"] = d2
    d2["child"] = d3
    d3["root"] = d1
    result = abbrev_obj(d1)
    assert "<circular reference>" in result
    assert "level=1" in result


def test_list_with_circular_dict():
    d1: dict[str, Any] = {"id": 1}
    d2: dict[str, Any] = {"id": 2}
    d1["ref"] = d2
    d2["ref"] = d1
    lst = [d1, d2]
    result = abbrev_obj(lst)
    assert "<circular reference>" in result
    assert "id=1" in result
    assert "id=2" in result


def test_deep_nesting_without_circular():
    d1: dict[str, Any] = {"level": 1}
    d2: dict[str, Any] = {"level": 2, "parent": d1}
    d3: dict[str, Any] = {"level": 3, "parent": d2}
    d4: dict[str, Any] = {"level": 4, "parent": d3}
    result = abbrev_obj(d4)
    assert "<circular reference>" not in result
    assert "level=4" in result
    assert "level=3" in result
    assert "level=2" in result
    assert "level=1" in result


def test_self_referencing_in_nested_structure():
    inner: dict[str, Any] = {"name": "inner"}
    outer: dict[str, Any] = {"name": "outer", "nested": inner}
    inner["parent"] = outer
    result = abbrev_obj(outer)
    assert "<circular reference>" in result
    assert "name=outer" in result
    assert "name=inner" in result


def test_list_containing_self():
    lst = [1, 2, 3]
    container: dict[str, Any] = {"items": lst, "self_list": None}
    container["self_list"] = container
    result = abbrev_obj(container)
    assert "<circular reference>" in result
    assert "[1, 2, 3]" in result


def test_multiple_circular_references():
    d1: dict[str, Any] = {"id": "d1"}
    d2: dict[str, Any] = {"id": "d2"}
    d3: dict[str, Any] = {"id": "d3"}

    d1["refs"] = [d2, d3]
    d2["refs"] = [d1, d3]
    d3["refs"] = [d1, d2]

    result = abbrev_obj(d1)
    assert "<circular reference>" in result
    assert "id=d1" in result
