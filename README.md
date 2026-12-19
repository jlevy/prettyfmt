# prettyfmt

`prettyfmt` is a tiny Python 3.11+ library to make your outputs, logs, and `__str__()`
representations more readable.

It provides simple, general functions for formatting and abbreviating objects and
dataclasses, dicts, words and phrases, filenames, titles, long strings, timestamps,
ages, and sizes, along with Unicode-friendly multilingual slugify functions.

It won’t bloat your project: the library is under 800 lines of code with minimal
dependencies: [`humanize`](https://github.com/python-humanize/humanize),
[`text-unidecode`](https://github.com/kmike/text-unidecode),
[`pluralizer-py`](https://github.com/weixu365/pluralizer-py), and
[`strif`](https://github.com/jlevy/strif).

English pluralization uses a lazy import of `pluralizer`, keeping startup fast compared
to larger libraries like [`inflect`](https://github.com/jaraco/inflect).
The two slugification functions are lightweight near-equivalents of
[`python-slugify`](https://github.com/un33k/python-slugify).

## Installation

Requires Python 3.11+. Add [`prettyfmt`](https://pypi.org/project/prettyfmt/) to your
environment with `uv add prettyfmt` (or `pip install prettyfmt`).

## Usage

See [src/prettyfmt/prettyfmt.py](src/prettyfmt/prettyfmt.py) and
[src/prettyfmt/plurals.py](src/prettyfmt/plurals.py) for docstrings on all exported
functions.

```python
from dataclasses import dataclass
from pathlib import Path

from prettyfmt import (
    abbrev_obj,
    abbrev_on_words,
    abbrev_phrase_in_middle,
    abbrev_str,
    fmt_age,
    fmt_count_items,
    fmt_paras,
    fmt_size_dual,
    fmt_size_human,
    fmt_timedelta,
    fmt_words,
    plural,
    sanitize_title,
    slugify_kebab,
    slugify_snake,
)

# Simple abbreviations of objects:
abbrev_obj({"a": "very " * 100 + "long", "b": 23})
# -> "{a='very very very very very very very very very very very very ver…', b=23}"

abbrev_obj(["word " * i for i in range(10)], field_max_len=10, list_max_len=4)
# -> "['', 'word ', 'word word ', 'word word…', …]"

# Abbreviate by character length:
abbrev_str("very " * 100 + "long", 32)
# -> 'very very very very very very v…'

# Abbreviate by character length without breaking words:
abbrev_on_words("very " * 100 + "long", 30)
# -> 'very very very very very very…'

# Abbreviate in the middle without breaking words, keeping the end intact:
abbrev_phrase_in_middle("very " * 100 + "long", 40)
# -> 'very very very very … very very very long'

# Clean up and abbreviate document titles:
ugly_title = "A  Very\tVery Very Needlessly Long  {Strange} Document Title [final edited draft23]"
sanitize_title(ugly_title)
# -> 'A Very Very Very Needlessly Long Strange Document Title final edited draft23'

abbrev_phrase_in_middle(sanitize_title(ugly_title))
# -> 'A Very Very Very Needlessly Long Strange … final edited draft23'

# Underscore and dash slugify (Unicode-preserving or ASCII):
slugify_snake("Crème Brûlée Recipe & Notes")
# -> 'crème_brûlée_recipe_notes'

slugify_snake("Crème Brûlée Recipe & Notes", ascii=True)
# -> 'creme_brulee_recipe_notes'

slugify_kebab("你好世界 Hello World")
# -> '你好世界-hello-world'

slugify_kebab("你好世界 Hello World", ascii=True)
# -> 'ni-hao-shi-jie-hello-world'

# Formatting durations (handy for logging runtimes):
fmt_timedelta(3.33333)
# -> '3s'
fmt_timedelta(0.33333)
# -> '333ms'
fmt_timedelta(0.033333)
# -> '33.33ms'
fmt_timedelta(0.0033333)
# -> '3.33ms'
fmt_timedelta(0.00033333)
# -> '333µs'
fmt_timedelta(0.000033333)
# -> '33µs'
fmt_timedelta(3333333)
# -> '39d'

# Ages use a single numeral for brevity and legibility (e.g. "33 days ago"
# rather than "1 month and 3 days ago"):
fmt_age(60 * 60 * 24 * 33)
# -> '33 days ago'

fmt_age(60 * 60 * 24 * 33, brief=True)
# -> '33d ago'

# Lazy-imported English pluralization:
plural("banana", 2)
# -> 'bananas'

fmt_count_items(23, "banana")
# -> '23 bananas'

fmt_count_items(1, "banana")
# -> '1 banana'

# Human-readable and dual file sizes:
fmt_size_human(12000000)
# -> '11.4M'

fmt_size_dual(12000000)
# -> '11.4M (12000000 bytes)'

# Joining words and paragraphs while skipping None/empty entries:
fmt_words("Hello", None, "", "world!")
# -> 'Hello world!'

fmt_paras(fmt_words("Hello", "world!"), "", "Goodbye.")
# -> 'Hello world!\n\nGoodbye.'


# Customize dataclass __str__() with field ordering, filtering, and truncation:
@dataclass
class MyThing:
    file_path: Path
    title: str
    url: str
    body: str

    def __str__(self) -> str:
        return abbrev_obj(
            self,
            # Put an abbreviated title first, then the file path, then the url.
            # The `body` field is omitted.
            key_filter={
                "title": 64,
                "file_path": 0,
                "url": 128,
            },
        )


str(
    MyThing(
        file_path=Path("/tmp/file.txt"),
        title="Something " + "blah " * 50,
        url="https://www.example.com",
        body="...",
    )
)
# -> "MyThing(title='Something blah blah blah blah blah blah blah blah blah blah bla…', file_path=/tmp/file.txt, url=https://www.example.com)"
```

## Development and Publishing

- See [docs/development.md](docs/development.md) for local setup, linting, testing, and
  supply-chain hardening workflows.
- See [docs/publishing.md](docs/publishing.md) for PyPI release instructions.

* * *

*This project was built from
[simple-modern-uv](https://github.com/jlevy/simple-modern-uv).*

<!-- This document follows common-doc-guidelines.md.
See github.com/jlevy/practical-prose and review guidelines before editing.
-->
