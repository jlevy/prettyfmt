"""Repo-only unit tests for devtools/verify_package.py (excluded from sdist)."""

from __future__ import annotations

import importlib.util
import io
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_package() -> Any:
    script_path = REPO_ROOT / "devtools" / "verify_package.py"
    spec = importlib.util.spec_from_file_location("verify_package", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify_package = _load_verify_package()


def _write_sdist(path: Path, files: dict[str, bytes]) -> Path:
    with tarfile.open(path, "w:gz") as tf:
        for name, data in files.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return path


def _write_wheel(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return path


def test_find_single_artifact(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Expected exactly 1"):
        verify_package._find_single_artifact(tmp_path, ".whl")

    w1 = tmp_path / "prettyfmt-0.5.0-py3-none-any.whl"
    w1.write_bytes(b"")
    assert verify_package._find_single_artifact(tmp_path, ".whl") == w1

    (tmp_path / "prettyfmt-0.5.1-py3-none-any.whl").write_bytes(b"")
    with pytest.raises(ValueError, match="found 2"):
        verify_package._find_single_artifact(tmp_path, ".whl")


def test_verify_sdist_hygiene(tmp_path: Path) -> None:
    empty = _write_sdist(tmp_path / "empty.tar.gz", {})
    with pytest.raises(ValueError, match="empty"):
        verify_package.verify_sdist(empty)

    good = _write_sdist(
        tmp_path / "prettyfmt-0.5.0.tar.gz",
        {
            "prettyfmt-0.5.0/pyproject.toml": b"[project]\nname = 'prettyfmt'\n",
            "prettyfmt-0.5.0/src/prettyfmt/__init__.py": b"",
            "prettyfmt-0.5.0/tests/test_prettyfmt.py": b"",
        },
    )
    verify_package.verify_sdist(good)

    leaked_tooling = _write_sdist(
        tmp_path / "leaked-tooling.tar.gz",
        {
            "prettyfmt-0.5.0/src/prettyfmt/__init__.py": b"",
            "prettyfmt-0.5.0/.github/workflows/ci.yml": b"",
        },
    )
    with pytest.raises(ValueError, match="Forbidden tooling files"):
        verify_package.verify_sdist(leaked_tooling)

    leaked_repo_test = _write_sdist(
        tmp_path / "leaked-test.tar.gz",
        {
            "prettyfmt-0.5.0/src/prettyfmt/__init__.py": b"",
            "prettyfmt-0.5.0/tests/test_docs_and_workflows.py": b"",
        },
    )
    with pytest.raises(ValueError, match="Forbidden tooling files"):
        verify_package.verify_sdist(leaked_repo_test)


def test_verify_sdist_pytest(tmp_path: Path) -> None:
    sdist = _write_sdist(
        tmp_path / "prettyfmt-0.5.0.tar.gz",
        {
            "prettyfmt-0.5.0/src/prettyfmt_dummy.py": b"VALUE = 42\n",
            "prettyfmt-0.5.0/tests/test_dummy.py": (
                b"import prettyfmt_dummy\ndef test_ok():\n    assert prettyfmt_dummy.VALUE == 42\n"
            ),
        },
    )
    verify_package.verify_sdist_pytest(sdist)


def test_verify_wheel_contents_and_tag(tmp_path: Path) -> None:
    metadata = b"Metadata-Version: 2.3\nName: prettyfmt\nVersion: 0.5.0\n"
    good = _write_wheel(
        tmp_path / "prettyfmt-0.5.0-py3-none-any.whl",
        {
            "prettyfmt/__init__.py": b"",
            "prettyfmt/py.typed": b"",
            "prettyfmt-0.5.0.dist-info/METADATA": metadata,
        },
    )
    assert verify_package.verify_wheel(good, expect_tag="v0.5.0") == "0.5.0"

    with pytest.raises(ValueError, match="expects version"):
        verify_package.verify_wheel(good, expect_tag="v0.6.0")

    missing_typed = _write_wheel(
        tmp_path / "missing-typed.whl",
        {
            "prettyfmt/__init__.py": b"",
            "prettyfmt-0.5.0.dist-info/METADATA": metadata,
        },
    )
    with pytest.raises(ValueError, match="py.typed"):
        verify_package.verify_wheel(missing_typed)


def test_resolved_uv_env(tmp_path: Path) -> None:
    cfg = tmp_path / "uv.toml"
    cfg.write_text("", encoding="utf-8")
    env = verify_package._resolved_uv_env({"UV_CONFIG_FILE": str(cfg)})
    assert env["UV_CONFIG_FILE"] == str(cfg.resolve())
