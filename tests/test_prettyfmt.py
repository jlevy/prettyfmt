from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from enum import Enum
from pathlib import Path, PurePath, PurePosixPath
from typing import Any

import pytest

import prettyfmt
from prettyfmt import (
    DEFAULT_PUNCTUATION,
    abbrev_list,
    abbrev_obj,
    abbrev_on_words,
    abbrev_phrase_in_middle,
    abbrev_str,
    abbrev_time_units,
    custom_key_sort,
    day,
    fmt_age,
    fmt_lines,
    fmt_paras,
    fmt_path,
    fmt_size_dual,
    fmt_size_human,
    fmt_time,
    fmt_timedelta,
    fmt_words,
    hour,
    is_not_none,
    minute,
    month,
    plurals,
    quote_if_needed,
    sanitize_str,
    sanitize_title,
    single_line,
    slugify_kebab,
    slugify_snake,
    unicode_to_ascii,
    year,
)
from prettyfmt import prettyfmt as prettyfmt_mod


def test_public_exports_and_strif_reexports() -> None:
    assert isinstance(prettyfmt.__version__, str) and prettyfmt.__version__

    strif_exports = {"abbrev_str", "abbrev_list", "single_line", "quote_if_needed"}
    expected = {"__version__", *plurals.__all__, *prettyfmt_mod.__all__, *strif_exports}
    assert set(prettyfmt.__all__) == expected
    assert len(prettyfmt.__all__) == len(set(prettyfmt.__all__))

    for name in prettyfmt.__all__:
        assert hasattr(prettyfmt, name)

    # Verify strif>=3.2.0 convenience re-exports work from prettyfmt.
    assert abbrev_str("hello world", 8) == "hello w…"
    assert abbrev_list(["a", "b", "c"], max_items=2) == "a, b, …"
    assert single_line("a\n  b") == "a b"
    assert quote_if_needed("a b") == "'a b'"


def test_is_not_none_and_custom_key_sort() -> None:
    assert is_not_none(0) is True
    assert is_not_none("") is True
    assert is_not_none(None) is False

    keys = ["z", "b", "a", "title"]
    assert sorted(keys, key=custom_key_sort(["title", "a"])) == ["title", "a", "b", "z"]


def test_abbrev_obj_containers_dag_and_lists() -> None:
    # Repeated scalars and shared DAG references must not trigger false circular references.
    assert abbrev_obj([1, 1]) == "[1, 1]"
    assert abbrev_obj({"a": 1, "b": 1}) == "{a=1, b=1}"
    shared = {"x": 1}
    assert abbrev_obj({"a": shared, "b": shared}) == "{a={x=1}, b={x=1}}"

    # List truncation uses unquoted ellipsis and respects list_max_len=0 and ValueError on <0.
    assert (
        abbrev_obj(["word " * i for i in range(10)], field_max_len=10, list_max_len=4)
        == "['', 'word ', 'word word ', 'word word…', …]"
    )
    assert abbrev_obj([1, 2], list_max_len=0) == "[…]"
    assert abbrev_obj([], list_max_len=0) == "[]"
    with pytest.raises(ValueError, match="list_max_len"):
        abbrev_obj([1], list_max_len=-1)

    # _format_kvs forwards list_max_len and does not mutate field_max_len across keys.
    assert abbrev_obj({"items": [1, 2, 3, 4]}, list_max_len=2) == "{items=[1, 2, …]}"
    assert (
        abbrev_obj(
            {"short": "abcdefghij", "full": "abcdefghij", "skip": "ignored"},
            key_filter=lambda k: 5 if k == "short" else (0 if k == "full" else None),
        )
        == "{short='abcd…', full=abcdefghij}"
    )

    # Value filtering, Enum formatting, and dataclass types vs instances.
    class Color(Enum):
        RED = 1

    assert abbrev_obj({"a": None, "b": Color.RED}) == "{b=RED}"
    assert abbrev_obj({"a": None, "b": 2}, value_filter=None) == "{a=None, b=2}"

    @dataclass
    class Node:
        name: str
        child: Any = None

    node = Node("root")
    node.child = node
    assert abbrev_obj(node) == "Node(name=root, child=<circular reference>)"
    assert abbrev_obj(Node, field_max_len=0) == repr(str(Node))


def test_abbreviate_on_words() -> None:
    assert abbrev_on_words("Hello, World!", 5) == "Hell…"
    assert abbrev_on_words("Hello World!", 5) == "Hell…"
    assert abbrev_on_words("Hello! World", 5) == "Hell…"
    assert abbrev_on_words("Hello, World!", 6) == "Hello…"
    assert abbrev_on_words("Hello, World!", 13) == "Hello, World!"
    assert abbrev_on_words("Hello, World!", 12) == "Hello…"
    assert abbrev_on_words("", 2) == ""
    assert abbrev_on_words("Hello, World!", 0) == "…"
    assert abbrev_on_words("   ", 1) == "…"
    assert abbrev_on_words("", 5) == ""
    assert (
        abbrev_on_words("Supercalifragilisticexpialidocious is a long word", 20)
        == "Supercalifragilisti…"
    )
    with pytest.raises(ValueError, match="max_len"):
        abbrev_on_words("Hello", -1)


def test_abbreviate_phrase_in_middle() -> None:
    assert abbrev_phrase_in_middle("Hello, World! This is a test.", 16) == "Hello, … a test."
    assert (
        abbrev_phrase_in_middle("Hello, World! This is a test.", 23) == "Hello, … This is a test."
    )
    assert (
        abbrev_phrase_in_middle("Hello, World! This is a test.", 27) == "Hello, … This is a test."
    )
    assert (
        abbrev_phrase_in_middle("Hello, World! This is a test.", 40)
        == "Hello, World! This is a test."
    )
    assert abbrev_phrase_in_middle("Hello, World! This is a test.", 10) == "Hello, …"
    assert abbrev_phrase_in_middle("Hello, World!", 1) == "…"
    assert abbrev_phrase_in_middle("Supercalifragilisticexpialidocious", 10) == "Supercali…"
    assert (
        abbrev_phrase_in_middle("Supercalifragilisticexpialidocious is a long word", 24)
        == "Supercalifragilisticexp… …"
    )
    assert (
        abbrev_phrase_in_middle("one two three four five six seven eight", 25, max_trailing_len=10)
        == "one two three … eight"
    )
    assert (
        abbrev_phrase_in_middle(
            "Your Mindset Matters (transcription) (clean text) (in paragraphs) (with timestamps) (add_description)",
            64,
        )
        == "Your Mindset Matters (transcription) (clean … (add_description)"
    )


def test_fmt_words() -> None:
    # Basic cases.
    assert fmt_words("Hello", "world!") == "Hello world!"
    assert fmt_words("Hello ", "world!") == "Hello world!"
    assert fmt_words("Hello", " world!") == "Hello world!"
    assert fmt_words("Hello", None, "world!") == "Hello world!"
    assert fmt_words("Hello", "", "world!") == "Hello world!"
    # More complex cases.
    assert fmt_words("\nHello\n", "world!\n") == "\nHello\n world!\n"
    assert fmt_words("Hello", " ", "world!") == "Hello world!"
    assert fmt_words("Hello", " John and", "world!") == "Hello John and world!"
    assert fmt_words("Hello", " ", "world!", sep="|") == "Hello| |world!"
    assert fmt_words("Hello", "John", "world!", sep=", ") == "Hello, John, world!"
    # Edge cases.
    assert fmt_words() == ""
    assert fmt_words(None, "x", "   ") == "x"
    assert fmt_words("   ") == "   "
    assert fmt_words("Hello\t", "World", sep=" ") == "Hello\t World"
    assert fmt_words("Hello", "\nWorld", sep=" ") == "Hello \nWorld"
    assert fmt_words("Hello", "   ", "World", sep="---") == "Hello---   ---World"
    assert fmt_words("Hello", "World", sep=" | ") == "Hello | World"
    assert fmt_words(" Hello ", " ", " World ") == " Hello World "


def test_fmt_paras_and_fmt_lines() -> None:
    assert fmt_paras("Hello world!", "", None, "  ", "Goodbye.") == "Hello world!\n\nGoodbye."
    assert fmt_paras("  first  ", "  second  ", sep="\n") == "first\nsecond"
    assert fmt_paras(None, "", "   ") == ""

    assert fmt_lines(["a", "b", "c"]) == "    a\n    b\n    c"
    assert fmt_lines(["a", "b", "c"], prefix="- ", max=2) == "- a\n- b\n- … (1 more items)"
    assert fmt_lines([], prefix="  ") == ""


def test_abbrev_time_units() -> None:
    assert abbrev_time_units("2.05 milliseconds") == "2.05ms"
    assert abbrev_time_units("2.00 milliseconds") == "2ms"
    assert abbrev_time_units("2.0 seconds") == "2s"
    assert abbrev_time_units("10.0") == "10"
    assert abbrev_time_units("a minute") == "1m"
    assert abbrev_time_units("an hour ago") == "1h ago"
    assert abbrev_time_units("1 microsecond") == "1µs"
    assert abbrev_time_units("2 weeks") == "2w"
    assert abbrev_time_units("3 months") == "3mo"
    assert abbrev_time_units("4 years") == "4y"
    assert abbrev_time_units("a moment") == "a moment"
    assert abbrev_time_units("a moment ago") == "a moment ago"
    assert abbrev_time_units("a second and a half") == "1s and a half"


def test_fmt_timedelta() -> None:
    assert fmt_timedelta(0.0005) == "500µs"
    assert fmt_timedelta(0.001, brief=False) == "1 millisecond"
    assert fmt_timedelta(0.01, brief=False) == "10 milliseconds"
    assert fmt_timedelta(0.1, brief=False) == "100 milliseconds"
    assert fmt_timedelta(0.002, brief=False) == "2 milliseconds"
    assert fmt_timedelta(0.00205) == "2.05ms"
    assert fmt_timedelta(0.0021111) == "2.11ms"
    assert fmt_timedelta(0.0021111, sub_seconds=False) == "0s"
    assert fmt_timedelta(0.0456) == "45.60ms"
    assert fmt_timedelta(0.12345) == "123ms"
    assert fmt_timedelta(55.55555) == "56s"
    assert fmt_timedelta(55.55555, sub_seconds=False) == "56s"
    assert fmt_timedelta(3333333) == "39d"
    assert fmt_timedelta(timedelta(minutes=5)) == "5m"
    # Negative durations use abs_seconds in the threshold ladder.
    assert fmt_timedelta(-0.0005) == "500µs"
    assert fmt_timedelta(-0.05) == "50ms"
    assert fmt_timedelta(-5000) == "83m"
    assert fmt_timedelta(timedelta(seconds=-100000000)) == "3y"
    with pytest.raises(ValueError, match="Expected float or timedelta"):
        fmt_timedelta("bad")  # pyright: ignore[reportArgumentType]


def test_fmt_age() -> None:
    assert fmt_age(1) == "1 second ago"
    assert fmt_age(10) == "10 seconds ago"
    assert fmt_age(100) == "2 minutes ago"
    assert fmt_age(1000) == "17 minutes ago"
    assert fmt_age(10000) == "3 hours ago"
    assert fmt_age(100000) == "28 hours ago"
    assert fmt_age(1000000) == "12 days ago"
    assert fmt_age(10000000) == "4 months ago"
    assert fmt_age(100000000) == "3 years ago"
    assert fmt_age(1000000000) == "32 years ago"

    assert fmt_age(1, brief=True) == "1s ago"
    assert fmt_age(10, brief=True) == "10s ago"
    assert fmt_age(100, brief=True) == "2m ago"
    assert fmt_age(1000, brief=True) == "17m ago"
    assert fmt_age(10000, brief=True) == "3h ago"
    assert fmt_age(100000, brief=True) == "28h ago"
    assert fmt_age(1000000, brief=True) == "12d ago"
    assert fmt_age(10000000, brief=True) == "4mo ago"
    assert fmt_age(100000000, brief=True) == "3y ago"
    assert fmt_age(1000000000, brief=True) == "32y ago"

    assert fmt_age(1 * minute, brief=True) == "60s ago"
    assert fmt_age(2 * minute, brief=True) == "2m ago"
    assert fmt_age(1 * hour, brief=True) == "60m ago"
    assert fmt_age(90 * minute, brief=True) == "90m ago"
    assert fmt_age(26 * hour, brief=True) == "26h ago"
    assert fmt_age(2 * day, brief=True) == "2d ago"
    assert fmt_age(45 * day, brief=True) == "45d ago"
    assert fmt_age(2 * month, brief=True) == "2mo ago"
    assert fmt_age(2 * year, brief=True) == "2y ago"


def test_fmt_time() -> None:
    dt_utc = datetime(2024, 3, 15, 17, 23, 45, 123456, tzinfo=UTC)
    dt_est = datetime(2024, 3, 15, 12, 23, 45, 999999, tzinfo=timezone(timedelta(hours=-5), "EST"))
    dt_naive = datetime(2024, 3, 15, 17, 23, 45, 500000)

    assert fmt_time(dt_utc) == "2024-03-15T17:23:45Z"
    assert fmt_time(dt_est) == "2024-03-15T17:23:45Z"
    assert fmt_time(dt_naive) == "2024-03-15T17:23:45Z"

    assert fmt_time(dt_utc, friendly=True) == "March 15, 2024 17:23 UTC"
    assert fmt_time(dt_est, friendly=True) == "March 15, 2024 12:23 EST"
    assert fmt_time(dt_naive, friendly=True) == "March 15, 2024 17:23 UTC"

    now = dt_utc + timedelta(days=2)
    assert fmt_time(dt_utc, iso_time=False, now=now) == "2 days ago"
    assert fmt_time(dt_utc, iso_time=False, brief=True, now=now) == "2d ago"
    # Naive datetimes are treated as UTC consistently regardless of host timezone.
    assert (
        fmt_time(dt_naive, iso_time=False, now=dt_naive.replace(tzinfo=UTC) + timedelta(seconds=60))
        == "60 seconds ago"
    )
    assert (
        fmt_time(dt_utc, iso_time=False, now=dt_utc.replace(tzinfo=None) + timedelta(seconds=60))
        == "60 seconds ago"
    )
    assert fmt_time(datetime.now(UTC) - timedelta(seconds=5), iso_time=False, brief=True).endswith(
        "s ago"
    )


def test_fmt_size() -> None:
    assert fmt_size_human(0) == "0B"
    assert fmt_size_human(12000000) == "11.4M"

    assert fmt_size_dual(512) == "512 bytes"
    assert fmt_size_dual(9999) == "9999 bytes"
    assert fmt_size_dual(10000) == "9.8K (10000 bytes)"
    assert fmt_size_dual(12000000) == "11.4M (12000000 bytes)"
    assert fmt_size_dual(2048, human_min=1024) == "2.0K (2048 bytes)"


def test_sanitize_title() -> None:
    assert len(set(DEFAULT_PUNCTUATION)) == len(DEFAULT_PUNCTUATION)
    assert sanitize_title("Hello, World!") == "Hello, World!"
    assert sanitize_title("Hej, Världen!") == "Hej, Världen!"
    assert sanitize_title("你好 世界") == "你好 世界"
    assert sanitize_title("こんにちは、世界") == "こんにちは 世界"
    assert sanitize_title(" *Hello,*  \n\tWorld!  --123@:': ") == "Hello, World! --123@:':"
    assert sanitize_title("<script foo='blah'><p>") == "script foo 'blah' p"
    assert sanitize_title("keep_under_scores", allowed_chars="_") == "keep_under_scores"


def test_dataclass() -> None:
    @dataclass
    class MyThing:
        file_path: PurePath
        title: str
        url: str
        body: str

        def __str__(self) -> str:
            return abbrev_obj(
                self,
                # Put an abbreviated title first, then the file path, then the url.
                key_filter={
                    "title": 64,
                    "file_path": 10,
                    "url": 128,
                },
            )

    s = str(
        MyThing(
            PurePosixPath("~/1234567890/abc"),
            "Hello, World!",
            "https://example.com",
            "This should be skipped.",
        )
    )
    expected = "MyThing(title='Hello, World!', file_path='~/1234567…', url=https://example.com)"
    assert s == expected


def test_fmt_path() -> None:
    assert fmt_path("path.txt", resolve=False) == "path.txt"
    assert fmt_path("my long path.txt", resolve=False) == "'my long path.txt'"
    assert fmt_path("/some/path/file.txt", resolve=False) == "/some/path/file.txt"
    assert fmt_path("/tmp/my test file.txt", resolve=False) == "'/tmp/my test file.txt'"

    abs_path_with_spaces = Path("/tmp/my test file.txt")
    assert fmt_path(abs_path_with_spaces, resolve=False) == quote_if_needed(
        str(abs_path_with_spaces)
    )

    cwd = Path.cwd()
    home = Path.home()
    rel_file = "test_file.txt"
    abs_file = cwd / rel_file

    assert fmt_path(abs_file, rel_to_cwd=True, use_tilde=False) == rel_file
    assert fmt_path(abs_file, rel_to_cwd=False, use_tilde=False) == quote_if_needed(
        str(abs_file.resolve())
    )

    home_rel_path = Path("Documents") / "test_file.txt"
    home_abs_path = home / home_rel_path
    assert fmt_path(home_abs_path, use_tilde=True, rel_to_cwd=False) == quote_if_needed(
        str(Path("~") / home_rel_path)
    )
    home_path_str = fmt_path(home_abs_path, use_tilde=False, rel_to_cwd=False)
    assert home_path_str == quote_if_needed(str(home_abs_path.resolve()))
    assert not home_path_str.startswith("~")

    home_path_spaces_rel = Path("Documents") / "my test file.txt"
    home_path_spaces = home / home_path_spaces_rel
    assert fmt_path(home_path_spaces, use_tilde=True, rel_to_cwd=False) == quote_if_needed(
        str(Path("~") / home_path_spaces_rel)
    )

    # rel_to_cwd takes precedence over use_tilde.
    test_in_cwd = cwd / "priority_test_cwd.txt"
    assert fmt_path(test_in_cwd, rel_to_cwd=True, use_tilde=True) == "priority_test_cwd.txt"

    if cwd.resolve().is_relative_to(home.resolve()):
        test_in_home = cwd / "priority_test_home.txt"
        expected_tilde = Path("~") / test_in_home.resolve().relative_to(home.resolve())
        assert fmt_path(test_in_home, rel_to_cwd=False, use_tilde=True) == quote_if_needed(
            str(expected_tilde)
        )
        abs_path = fmt_path(test_in_home, rel_to_cwd=False, use_tilde=False)
        assert abs_path == quote_if_needed(str(test_in_home.resolve()))
        assert not abs_path.startswith("~")


def test_sanitize_str() -> None:
    assert sanitize_str("Hello, World!") == "Hello World"
    assert sanitize_str("test@example.com") == "test example com"
    assert sanitize_str("  spaces  ") == "spaces"
    assert sanitize_str("über café") == "über café"
    assert sanitize_str("你好世界") == "你好世界"
    assert sanitize_str("$#@!%^&*()") == ""
    assert sanitize_str("mixed_-symbols&&chars") == "mixed symbols chars"
    assert sanitize_str("mixed___symbols---chars--") == "mixed symbols chars"
    assert sanitize_str("under_score_names") == "under score names"
    assert sanitize_str("under_score_names", space_replacement="-") == "under-score-names"
    assert sanitize_str("under_score_names", space_replacement="") == "underscorenames"
    assert sanitize_str("under_score_names", allowed_chars="_") == "under_score_names"


def test_unicode_to_ascii() -> None:
    assert unicode_to_ascii("Héllø") == "Hello"
    assert unicode_to_ascii("你好世界") == "Ni Hao Shi Jie "
    assert unicode_to_ascii("Σὲ γνωρίζω") == "Se gnorizo"
    assert unicode_to_ascii("über café") == "uber cafe"
    assert unicode_to_ascii("Crème Brûlée") == "Creme Brulee"
    assert unicode_to_ascii("Erdős-Rényi") == "Erdos-Renyi"
    assert unicode_to_ascii("ąćęłńóśźż ĄĆĘŁŃÓŚŹŻ") == "acelnoszz ACELNOSZZ"


def test_slugify_snake() -> None:
    assert slugify_snake("Hello World!") == "hello_world"
    assert slugify_snake("Test-Case") == "test_case"
    assert slugify_snake("  Multiple   Spaces  ") == "multiple_spaces"
    assert slugify_snake("über café") == "über_café"
    assert slugify_snake("你好世界") == "你好世界"
    assert slugify_snake("email@domain.com") == "email_domain_com"
    assert slugify_snake("$price = 99.99") == "price_99_99"
    assert (
        slugify_snake("Topics in I//O and  Audio Streams: A Technical Overview   (with examples)")
        == "topics_in_i_o_and_audio_streams_a_technical_overview_with_examples"
    )
    assert (
        slugify_snake("~/Downloads/Post-Quantum Cryptography_ In-Depth Overview_.docx")
        == "downloads_post_quantum_cryptography_in_depth_overview_docx"
    )

    assert slugify_snake("über café", ascii=True) == "uber_cafe"
    assert slugify_snake("你好世界", ascii=True) == "ni_hao_shi_jie"
    assert slugify_snake("Crème Brûlée", ascii=True) == "creme_brulee"
    assert slugify_snake("Hello World!", ascii=True) == "hello_world"
    assert slugify_snake("Test-Case", ascii=True) == "test_case"


def test_slugify_kebab() -> None:
    assert slugify_kebab("Hello World!") == "hello-world"
    assert slugify_kebab("Test_Case") == "test-case"
    assert slugify_kebab("  Multiple   Spaces  ") == "multiple-spaces"
    assert slugify_kebab("über café") == "über-café"
    assert slugify_kebab("你好世界") == "你好世界"
    assert slugify_kebab("email@domain.com") == "email-domain-com"
    assert slugify_kebab("$price = 99.99") == "price-99-99"

    assert slugify_kebab("über café", ascii=True) == "uber-cafe"
    assert slugify_kebab("你好世界", ascii=True) == "ni-hao-shi-jie"
    assert slugify_kebab("Crème Brûlée", ascii=True) == "creme-brulee"
    assert slugify_kebab("Hello World!", ascii=True) == "hello-world"
    assert slugify_kebab("Test_Case", ascii=True) == "test-case"
