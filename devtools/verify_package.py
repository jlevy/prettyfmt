"""
Verify built wheel and sdist artifacts before publishing.

Checks sdist hygiene (no agent/tooling files or repo-only verifier tests), unpacked-sdist
pytest execution, wheel contents (`py.typed` and package files), optional tag-to-version
agreement, and a clean-environment import + formatting smoke test run outside the source
checkout.
"""

import argparse
import os
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile
from email.parser import Parser
from pathlib import Path

from packaging.version import Version

FORBIDDEN_SDIST_ENTRIES = (
    ".agents",
    ".claude",
    ".codex",
    ".tbd",
    ".github",
    ".copier-answers.yml",
    ".kmd",
    ".poetry",
    ".vscode",
    "AGENTS.md",
    "CLAUDE.md",
    "Makefile",
    "devtools",
    "attic",
)

FORBIDDEN_SDIST_RELPATHS = (
    "tests/test_verify_package.py",
    "tests/test_docs_and_workflows.py",
)


def _find_single_artifact(dist_dir: Path, suffix: str) -> Path:
    matches = sorted(dist_dir.glob(f"*{suffix}"))
    if len(matches) != 1:
        names = [p.name for p in matches]
        raise ValueError(
            f"Expected exactly 1 *{suffix} in {dist_dir}, found {len(matches)}: {names}"
        )
    return matches[0]


def verify_sdist(sdist_path: Path) -> None:
    with tarfile.open(sdist_path, "r:gz") as tf:
        members = tf.getnames()
    if not members:
        raise ValueError(f"Source distribution is empty: {sdist_path}")

    leaked: list[str] = []
    for member in members:
        # Tar entries are rooted under `<name>-<version>/...`.
        parts = Path(member).parts
        rel_parts = parts[1:] if len(parts) > 1 else parts
        rel_posix = "/".join(rel_parts)
        if rel_parts and (
            rel_parts[0] in FORBIDDEN_SDIST_ENTRIES or rel_posix in FORBIDDEN_SDIST_RELPATHS
        ):
            leaked.append(member)
    if leaked:
        raise ValueError(f"Forbidden tooling files found in {sdist_path.name}: {leaked[:10]}")


def verify_sdist_pytest(sdist_path: Path) -> None:
    """Unpack the sdist in an isolated directory and run pytest against its shipped tests."""
    with tempfile.TemporaryDirectory(prefix="prettyfmt-sdist-pytest-") as tmp_str:
        tmp_dir = Path(tmp_str)
        with tarfile.open(sdist_path, "r:gz") as tf:
            tf.extractall(tmp_dir, filter="data")
        roots = [p for p in tmp_dir.iterdir() if p.is_dir()]
        if len(roots) != 1:
            raise ValueError(f"Expected 1 root directory in {sdist_path.name}, found {roots}")
        sdist_root = roots[0]
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONPATH"] = str(sdist_root / "src")
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=sdist_root,
            env=env,
            check=True,
        )


def verify_wheel(wheel_path: Path, expect_tag: str | None = None) -> str:
    with zipfile.ZipFile(wheel_path, "r") as zf:
        names = set(zf.namelist())
        for required in ("prettyfmt/__init__.py", "prettyfmt/py.typed"):
            if required not in names:
                raise ValueError(f"Wheel {wheel_path.name} is missing {required}")

        metadata_names = [n for n in names if n.endswith(".dist-info/METADATA")]
        if len(metadata_names) != 1:
            raise ValueError(
                f"Expected 1 METADATA file in {wheel_path.name}, found {metadata_names}"
            )
        metadata_text = zf.read(metadata_names[0]).decode("utf-8")

    parsed = Parser().parsestr(metadata_text)
    wheel_version = parsed.get("Version")
    if not wheel_version:
        raise ValueError(f"Wheel {wheel_path.name} METADATA is missing Version")

    if expect_tag:
        expected_version = str(Version(expect_tag.removeprefix("v")))
        actual_version = str(Version(wheel_version))
        if actual_version != expected_version:
            raise ValueError(
                f"Tag {expect_tag!r} expects version {expected_version!r}, "
                f"but wheel metadata has {wheel_version!r}"
            )

    return wheel_version


def _resolved_uv_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base_env is None else base_env)
    cfg = env.get("UV_CONFIG_FILE")
    if cfg:
        env["UV_CONFIG_FILE"] = str(Path(cfg).resolve())
    return env


def smoke_test_wheel(wheel_path: Path, expected_version: str) -> None:
    wheel_abs = wheel_path.resolve()
    install_env = _resolved_uv_env()
    with tempfile.TemporaryDirectory(prefix="prettyfmt-pkg-smoke-") as tmp_str:
        tmp_dir = Path(tmp_str)
        venv_dir = tmp_dir / "venv"
        venv.create(venv_dir, with_pip=False, clear=True, symlinks=(os.name != "nt"))
        venv_python = (
            venv_dir / "Scripts" / "python.exe" if os.name == "nt" else venv_dir / "bin" / "python"
        )

        # Install the built wheel and its runtime dependencies into the isolated venv.
        subprocess.run(
            ["uv", "pip", "install", "--python", str(venv_python), str(wheel_abs)],
            cwd=tmp_dir,
            env=install_env,
            check=True,
        )

        smoke_code = (
            "from importlib.metadata import version\n"
            "from pathlib import Path\n"
            "import prettyfmt\n"
            f"expected = {expected_version!r}\n"
            f"venv_root = Path({str(venv_dir.resolve())!r})\n"
            "installed = Path(prettyfmt.__file__).resolve()\n"
            "assert installed.is_relative_to(venv_root), f'Imported from outside venv: {installed}'\n"
            "actual_version = version('prettyfmt')\n"
            "assert actual_version == expected, f'{actual_version!r} != {expected!r}'\n"
            "assert prettyfmt.abbrev_obj({'k': 'value'}) == '{k=value}'\n"
            "assert prettyfmt.plural('banana', 2) == 'bananas'\n"
            "assert prettyfmt.slugify_kebab('Crème Brûlée', ascii=True) == 'creme-brulee'\n"
            "assert prettyfmt.abbrev_str('hello world', 8) == 'hello w…'\n"
        )
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        subprocess.run(
            [str(venv_python), "-I", "-c", smoke_code],
            cwd=tmp_dir,
            env=env,
            check=True,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate built prettyfmt wheel and sdist.")
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    parser.add_argument(
        "--expect-tag",
        default=None,
        help="Optional release tag (e.g. v0.5.0) that must match wheel metadata Version.",
    )
    args = parser.parse_args()

    sdist = _find_single_artifact(args.dist_dir, ".tar.gz")
    wheel = _find_single_artifact(args.dist_dir, ".whl")

    verify_sdist(sdist)
    verify_sdist_pytest(sdist)
    wheel_version = verify_wheel(wheel, expect_tag=args.expect_tag)
    smoke_test_wheel(wheel, wheel_version)

    print(f"Verified {sdist.name} and {wheel.name} (prettyfmt=={wheel_version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
