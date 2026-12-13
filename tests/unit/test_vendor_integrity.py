"""Vendored and copied files match their manifests byte for byte (SPEC 10.1).

Third-party files list their SHA-256 in ``vendor.json``; the copy of Nogat's GUI
kit in ``web/nogat/`` is checked against the kit's own ``nogat-kit.json``, and the
design tokens, the marks and the social preview image beside it against
``nogat.json`` (Nogat DEV-15.3, DEV-15.6, DEV-15.18, A-ADR-054, A-ADR-068).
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
VENDORED_DIRS = {
    PACKAGE_DIR / "web" / "vendor": frozenset({MANIFEST_NAME}),
    PACKAGE_DIR / "api" / "swagger": frozenset({MANIFEST_NAME, "archiwista-docs.js"}),
}
KIT_DIR = PACKAGE_DIR / "web" / "nogat"
KIT_MANIFEST = "nogat-kit.json"
KIT_RECORD = "nogat.json"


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
    ids=["web-vendor", "api-swagger"],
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
    root = tmp_path / "swagger"
    shutil.copytree(PACKAGE_DIR / "api" / "swagger", root)
    license_file = root / "LICENSE"
    data = bytearray(license_file.read_bytes())
    data[0] ^= 0x01
    license_file.write_bytes(bytes(data))

    # Act
    problems = vendor_problems(root, VENDORED_DIRS[PACKAGE_DIR / "api" / "swagger"])

    # Assert
    assert problems == ["changed: LICENSE"]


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


def test_nogat_kit_copy_is_the_kit_its_manifest_names() -> None:
    """Every kit file is byte for byte Nogat's; beside them only the recorded copies.

    ``nogat.json`` records the design tokens ``tokens.css`` (DEV-15.3), the marks and
    the social preview image ``og-image.png`` (DEV-15.18) with their SHA-256, the
    tokens and the image with the Nogat commit each came from.
    """
    # Arrange
    manifest = json.loads((KIT_DIR / KIT_MANIFEST).read_text("utf-8"))
    record = json.loads((KIT_DIR / KIT_RECORD).read_text("utf-8"))
    present = {
        path.relative_to(KIT_DIR).as_posix()
        for path in KIT_DIR.rglob("*")
        if path.is_file()
    }
    expected = {
        **manifest["files"],
        **{name: entry["sha256"] for name, entry in record["files"].items()},
    }

    # Act
    changed = [
        name
        for name, sha256 in expected.items()
        if name not in present
        or hashlib.sha256((KIT_DIR / name).read_bytes()).hexdigest() != sha256
    ]

    # Assert
    assert changed == []
    assert present == {KIT_MANIFEST, KIT_RECORD, *expected}
    assert record["kit"]["version"] == manifest["version"]
    kit_sha256 = hashlib.sha256((KIT_DIR / KIT_MANIFEST).read_bytes()).hexdigest()
    assert record["kit"]["sha256"] == kit_sha256
    assert {name for name in record["files"] if "/" not in name} == {
        "og-image.png",
        "tokens.css",
    }
    image = record["files"]["og-image.png"]
    assert image["from"] == "design/social/archiwista/og-image.png"
    assert re.fullmatch(r"[0-9a-f]{40}", image["commit"])
    tokens = record["files"]["tokens.css"]
    assert tokens["from"] == "design/tokens.css"
    assert re.fullmatch(r"[0-9a-f]{40}", tokens["commit"])
    marks = {
        name: entry["from"] for name, entry in record["files"].items() if "/" in name
    }
    assert marks == {name: f"design/{name}" for name in marks}
    assert all(re.fullmatch(r"marks/[a-z]+\.svg", name) for name in marks)
