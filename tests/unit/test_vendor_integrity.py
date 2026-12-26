"""Vendored and copied files match their manifests byte for byte (SPEC 10.1).

Third-party files list their SHA-256 in ``vendor.json``, and the copies of Nogat
(the schemas, the reference modules, the API page, the tokens, the marks and the
social preview image) in ``schemas/nogat/README.md``, which Nogat's ``sync``
writes (DEV-15.6). The components of Nogat's former GUI kit in ``web/nogat/`` are
Archiwista's own code and no copy (A-ADR-069).
"""

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

import archiwista

PACKAGE_DIR = Path(archiwista.__file__).resolve().parent
MANIFEST_NAME = "vendor.json"
# Vendored directory -> Archiwista's own files in it (exempt from the manifest).
VENDORED_DIRS = {PACKAGE_DIR / "web" / "vendor": frozenset({MANIFEST_NAME})}
ROOT = Path(__file__).resolve().parents[2]
COPIES = ROOT / "schemas" / "nogat" / "README.md"
# A row of the list: the copy, its source in Nogat, its SHA-256.
COPY_ROW = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \| `([0-9a-f]{64})` \|$", re.M)


def vendor_problems(root: Path, own_files: frozenset[str]) -> list[str]:
    """List the differences between a vendored directory and its manifest.

    Parameters
    ----------
    root : Path
        Directory holding the vendored files and ``vendor.json``.
    own_files : frozenset of str
        Paths relative to ``root`` of Archiwista's own files, exempt from
        the manifest.

    Returns
    -------
    list of str
        One entry per unlisted, missing or changed file and per license file
        without a sha256; empty when the directory matches the manifest.
    """
    manifest = json.loads((root / MANIFEST_NAME).read_text("utf-8"))
    expected: dict[str, str] = {}
    problems: list[str] = []
    for library in manifest["libraries"]:
        for name, entry in library["files"].items():
            expected[name] = entry["sha256"]
        if library["license_file"] not in library["files"]:
            problems.append(f"license without sha256: {library['license_file']}")
    present = {
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    }
    problems += [
        f"unlisted: {name}" for name in sorted(present - own_files - expected.keys())
    ]
    for name, sha256 in sorted(expected.items()):
        path = root / name
        if not path.is_file():
            problems.append(f"missing: {name}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            problems.append(f"changed: {name}")
    return problems


@pytest.mark.parametrize(
    ("root", "own_files"),
    list(VENDORED_DIRS.items()),
    ids=["web-vendor"],
)
def test_vendor_manifest_files_match_recorded_sha256(
    root: Path, own_files: frozenset[str]
) -> None:
    """Every vendored file is listed with its license and matches its sha256."""
    # Act
    problems = vendor_problems(root, own_files)

    # Assert
    assert problems == []


def test_vendor_manifest_flipped_byte_reported(tmp_path: Path) -> None:
    """One changed byte of a vendored file is reported as changed."""
    # Arrange
    root = tmp_path / "vendor"
    shutil.copytree(PACKAGE_DIR / "web" / "vendor", root)
    license_file = root / "htm" / "LICENSE"
    data = bytearray(license_file.read_bytes())
    data[0] ^= 0x01
    license_file.write_bytes(bytes(data))

    # Act
    problems = vendor_problems(root, VENDORED_DIRS[PACKAGE_DIR / "web" / "vendor"])

    # Assert
    assert problems == ["changed: htm/LICENSE"]


def test_vendor_manifest_unlisted_file_reported(tmp_path: Path) -> None:
    """A file added next to the vendored ones without a manifest entry is reported."""
    # Arrange
    root = tmp_path / "vendor"
    shutil.copytree(PACKAGE_DIR / "web" / "vendor", root)
    (root / "htm" / "extra.mjs").write_text("export {};\n", "utf-8")

    # Act
    problems = vendor_problems(root, VENDORED_DIRS[PACKAGE_DIR / "web" / "vendor"])

    # Assert
    assert problems == ["unlisted: htm/extra.mjs"]


def test_nogat_copies_are_those_their_list_names() -> None:
    """Every copy is there and unedited; the identity's files are among them."""
    # Arrange
    listed = {
        path: (source, sha256)
        for path, source, sha256 in COPY_ROW.findall(COPIES.read_text("utf-8"))
    }

    # Act
    changed = [
        path
        for path, (_, sha256) in listed.items()
        if not (ROOT / path).is_file()
        or hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != sha256
    ]

    # Assert
    assert changed == []
    identity = "src/archiwista/web/nogat"
    assert {
        path.removeprefix(f"{identity}/"): source
        for path, (source, _) in listed.items()
        if path.startswith(identity)
    } == {
        "tokens.css": "design/tokens.css",
        "og-image.png": "design/social/archiwista/og-image.png",
        **{
            f"marks/{name}.svg": f"design/marks/{name}.svg"
            for name in (
                "archiwista",
                "hydrograf",
                "hydrolog",
                "kartograf",
                "obserwator",
            )
        },
    }
