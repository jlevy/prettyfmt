"""Repo-only verification tests for README examples, uv.toml, pyproject.toml, and workflows."""

from __future__ import annotations

import ast
import os
import re
import tomllib
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SHA_PIN_RE = re.compile(r"uses:\s+[^@\s]+@([0-9a-f]{40})\b")
ANY_USES_RE = re.compile(r"^\s*-?\s*uses:\s+(\S+)", re.MULTILINE)
NEEDS_OUTPUT_RE = re.compile(r"needs\.([a-zA-Z0-9_-]+)\.outputs\.")


def _parse_job_blocks(workflow_text: str) -> dict[str, str]:
    """Split top-level `jobs:` entries by 2-space YAML job keys without external YAML deps."""
    lines = workflow_text.splitlines()
    jobs_start = next(i for i, line in enumerate(lines) if line.strip() == "jobs:")
    blocks: dict[str, list[str]] = {}
    current_job: str | None = None
    for line in lines[jobs_start + 1 :]:
        if line and not line.startswith(" "):
            break
        match = re.match(r"^  ([a-zA-Z0-9_-]+):\s*$", line)
        if match:
            job_name = match.group(1)
            current_job = job_name
            blocks[job_name] = []
        elif current_job is not None:
            blocks[current_job].append(line)
    return {name: "\n".join(body) for name, body in blocks.items()}


def _job_needs(job_body: str) -> set[str]:
    lines = job_body.splitlines()
    for idx, line in enumerate(lines):
        match = re.match(r"^(\s+)needs:\s*(.*)$", line)
        if not match:
            continue
        key_indent = len(match.group(1))
        raw = match.group(2).split("#", 1)[0].strip()
        if raw:
            if raw.startswith("[") and raw.endswith("]"):
                return {item.strip().strip("'\"") for item in raw[1:-1].split(",") if item.strip()}
            return {raw.strip("'\"")}
        items: set[str] = set()
        for next_line in lines[idx + 1 :]:
            stripped = next_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            item_match = re.match(r"^(\s*)-\s+(\S+)", next_line)
            if item_match and len(item_match.group(1)) >= key_indent:
                items.add(item_match.group(2).split("#", 1)[0].strip().strip("'\""))
                continue
            break
        return items
    return set()


def test_job_needs_parsing() -> None:
    assert _job_needs("    runs-on: ubuntu-latest\n") == set()
    assert _job_needs("    needs: build\n    runs-on: ubuntu-latest\n") == {"build"}
    assert _job_needs("    needs: [build, 'test']\n") == {"build", "test"}
    assert _job_needs(
        "    needs:\n      - build-and-verify\n      - publish-pypi\n    runs-on: ubuntu-latest\n"
    ) == {"build-and-verify", "publish-pypi"}
    assert _job_needs("    needs:\n    - a\n    - b\n    runs-on: ubuntu-latest\n") == {"a", "b"}


def test_uv_toml_and_pyproject_policy() -> None:
    uv_cfg = tomllib.loads((REPO_ROOT / "uv.toml").read_text(encoding="utf-8"))
    assert uv_cfg["required-version"].startswith(">=0.13.10")
    assert uv_cfg["exclude-newer"] == "14 days"
    assert uv_cfg["exclude-newer-package"] == {"strif": False}

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["requires-python"] == ">=3.11,<4.0"
    assert any(dep.startswith("strif>=3.2.0") for dep in pyproject["project"]["dependencies"])

    sdist = pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]
    assert "/tests/test_verify_package.py" in sdist["exclude"]
    assert "/tests/test_docs_and_workflows.py" in sdist["exclude"]


def test_ci_workflow_hardening() -> None:
    ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    all_uses = [m.group(1) for m in ANY_USES_RE.finditer(ci_text)]
    assert all_uses
    for target in all_uses:
        assert SHA_PIN_RE.search(f"uses: {target}"), f"Action not SHA-pinned: {target}"

    assert "require-checksums: true" in ci_text
    assert "UV_CONFIG_FILE: ${{ github.workspace }}/uv.toml" in ci_text
    assert "UV_EXCLUDE_NEWER" not in ci_text
    assert "github.event_name == 'push' && github.ref == format('refs/heads/{0}'" in ci_text


def test_publish_workflow_hardening() -> None:
    pub_text = (REPO_ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    all_uses = [m.group(1) for m in ANY_USES_RE.finditer(pub_text)]
    assert all_uses
    for target in all_uses:
        assert SHA_PIN_RE.search(f"uses: {target}"), f"Action not SHA-pinned: {target}"

    assert "cache-mode: none" in pub_text
    assert "require-checksums: true" in pub_text
    assert 'UV_NO_CONFIG: "1"' in pub_text
    assert "git fetch --no-tags origin main" in pub_text
    assert 'git merge-base --is-ancestor "$GITHUB_SHA" FETCH_HEAD' in pub_text

    jobs = _parse_job_blocks(pub_text)
    assert set(jobs) == {"build-and-verify", "publish-pypi", "github-release"}

    # Every needs.<dep>.outputs.* reference must be declared directly in that job's needs:.
    for job_name, body in jobs.items():
        direct_needs = _job_needs(body)
        referenced_output_jobs = set(NEEDS_OUTPUT_RE.findall(body))
        assert referenced_output_jobs <= direct_needs, (
            f"Job {job_name!r} references outputs from {referenced_output_jobs} "
            f"but directly needs {direct_needs}"
        )

    # Both privileged downstream jobs must be tag-push guarded and fail closed on artifacts.
    for job_name in ("publish-pypi", "github-release"):
        body = jobs[job_name]
        assert "github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')" in body
        assert 'test -n "$ARTIFACT_ID"' in body
        assert "find dist -maxdepth 1 -type f -name '*.whl'" in body
        assert "find dist -maxdepth 1 -type f -name '*.tar.gz'" in body


def test_readme_python_blocks_execute_and_match_outputs() -> None:
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", readme_text, flags=re.DOTALL)
    assert blocks, "Expected at least one ```python block in README.md"
    total_arrow_comments = sum(
        1 for block in blocks for line in block.splitlines() if line.strip().startswith("# ->")
    )
    checked = 0

    for block in blocks:
        # Execute the complete block first to ensure imports and statements run cleanly.
        ns: dict[str, Any] = {}
        exec(compile(block, "README.md", "exec"), ns)

        # Also verify every `# -> <literal>` comment matches the preceding statement's value.
        lines = block.splitlines()
        check_ns: dict[str, Any] = {}
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                i += 1
                continue

            # Collect full logical statement (multi-line calls, class/def blocks).
            stmt_lines = [line]
            while True:
                candidate = "\n".join(stmt_lines)
                try:
                    tree = ast.parse(candidate)
                    # Keep collecting indented body lines for class/def blocks.
                    if i + 1 < len(lines) and (
                        lines[i + 1].startswith((" ", "\t")) or lines[i + 1].strip() == ""
                    ):
                        if any(
                            isinstance(node, (ast.ClassDef, ast.FunctionDef)) for node in tree.body
                        ):
                            next_nonempty = next(
                                (k for k in range(i + 1, len(lines)) if lines[k].strip()), None
                            )
                            if next_nonempty is not None and lines[next_nonempty].startswith(
                                (" ", "\t")
                            ):
                                i += 1
                                stmt_lines.append(lines[i])
                                continue
                    break
                except SyntaxError:
                    i += 1
                    assert i < len(lines), f"Unparsable README snippet:\n{candidate}"
                    stmt_lines.append(lines[i])

            stmt_src = "\n".join(stmt_lines)
            node = ast.parse(stmt_src).body[0]

            # Look ahead to an immediate `# -> <literal>` assertion comment.
            expected_literal: str | None = None
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("# -> "):
                expected_literal = lines[i + 1].strip().removeprefix("# -> ")

            if expected_literal is not None:
                assert isinstance(node, ast.Expr), (
                    f"`# -> ` comment must follow an expression, "
                    f"got {type(node).__name__}: {stmt_src}"
                )
                actual = eval(compile(ast.Expression(node.value), "README.md", "eval"), check_ns)
                expected = ast.literal_eval(expected_literal)
                if os.name == "nt" and isinstance(actual, str) and isinstance(expected, str):
                    # Normalize Windows path separators/quoting for Path('/tmp/file.txt') example.
                    if "file_path=" in expected:
                        actual = actual.replace(
                            "file_path='\\\\tmp\\\\file.txt'", "file_path=/tmp/file.txt"
                        )
                assert actual == expected, (
                    f"README mismatch for `{stmt_src}`: {actual!r} != {expected!r}"
                )
                checked += 1
            else:
                exec(compile(stmt_src, "README.md", "exec"), check_ns)

            i += 1

    assert checked == total_arrow_comments > 0, (
        f"Verified {checked} of {total_arrow_comments} `# ->` README comments"
    )
