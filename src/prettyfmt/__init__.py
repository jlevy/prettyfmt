from importlib.metadata import PackageNotFoundError, version

from strif import abbrev_list, abbrev_str, quote_if_needed, single_line

from .plurals import fmt_count_items, plural
from .prettyfmt import (
    DEFAULT_PUNCTUATION,
    KeyFilter,
    abbrev_obj,
    abbrev_on_words,
    abbrev_phrase_in_middle,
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
    sanitize_str,
    sanitize_title,
    slugify_kebab,
    slugify_snake,
    unicode_to_ascii,
    year,
)

try:
    __version__ = version("prettyfmt")
except PackageNotFoundError:
    __version__ = "0.0.0"

__all__ = (
    "__version__",
    "plural",
    "fmt_count_items",
    "DEFAULT_PUNCTUATION",
    "KeyFilter",
    "is_not_none",
    "custom_key_sort",
    "minute",
    "hour",
    "day",
    "month",
    "year",
    "abbrev_obj",
    "abbrev_on_words",
    "abbrev_phrase_in_middle",
    "abbrev_time_units",
    "fmt_age",
    "fmt_time",
    "fmt_timedelta",
    "fmt_size_human",
    "fmt_size_dual",
    "fmt_words",
    "fmt_paras",
    "fmt_lines",
    "fmt_path",
    "sanitize_title",
    "sanitize_str",
    "slugify_snake",
    "slugify_kebab",
    "unicode_to_ascii",
    # Re-export strif functions just for convenience:
    "abbrev_str",
    "abbrev_list",
    "single_line",
    "quote_if_needed",
)
