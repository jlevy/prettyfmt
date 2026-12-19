---
type: is
id: is-01ma7h47f9jk3adh8m2fnadgte
title: "PR #6 A1: Normalize naive dt and now to UTC in fmt_time(iso_time=False)"
kind: bug
status: closed
priority: 1
version: 3
delegate: antigravity-7e12dcc3@192.168.2.128
labels: []
dependencies: []
parent_id: is-01ma7h3qqnsfv9nvdg3rxxkhws
hold: null
hold_until: null
review: null
created_at: 2026-12-19T16:10:58.919Z
updated_at: 2026-12-19T16:23:34.414Z
started_at: 2026-12-19T16:11:02.056Z
closed_at: 2026-12-19T16:23:34.414Z
close_reason: Fixed in d34d213 (fmt_time naive-as-UTC for dt/now and unit-scoped abbrev_time_units lookahead); verified under multi-TZ probes, Layer 4 tests (14b0348), and CI run 50509681332
resolution: null
duplicate_of: null
---
Severity: High | File: src/prettyfmt/prettyfmt.py:459-465 | PR #6 | Review A: https://github.com/jlevy/prettyfmt/pull/6#pullrequestreview-6424758485
