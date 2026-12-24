"""End-to-end ``archiwista doctor`` with the installed plugin registry."""

import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest

from archiwista.config import AppSettings, ConfigStore, TeamSettings
from archiwista.doctor import _tls_checks
from tests.fixtures.isolation import Canary
from tests.fixtures.team_server import team_tls


def _archiwista(
    tmp_path: Path, *argv: str, stdin: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``archiwista ARGV`` as a fresh installation would, under ``tmp_path``."""
    env = {
        **os.environ,
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
    }
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "from archiwista.cli import main; raise SystemExit(main())",
            *argv,
        ],
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _doctor(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    """Run ``archiwista doctor`` as a fresh installation would, under ``tmp_path``."""
    return _archiwista(tmp_path, "doctor")


def test_doctor_cli_reports_installed_kartograf_plugin(tmp_path: Path) -> None:
    """A fresh installation finds both entry points and passes, installed or not."""
    result = _doctor(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert f"[OK] Wtyczka kartograf: wersja {version('kartograf')}" in result.stdout
    assert "] Wtyczka obserwator: " in result.stdout
    assert not (tmp_path / "config").exists()


def test_doctor_cli_names_the_default_store_root_of_kartograf(
    tmp_path: Path, producer_canary: Canary
) -> None:
    """The root Kartograf would use, and the variable that gave it, are printed."""
    result = _doctor(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        "[OK] Wtyczka kartograf: domyślny katalog główny magazynu"
        f" {producer_canary.kartograf_root} (zmienna KARTOGRAF_ROOT; nie istnieje)"
    ) in result.stdout
    assert producer_canary.appeared() == []


def test_doctor_cli_names_the_default_raw_and_data_roots_of_obserwator(
    tmp_path: Path, producer_canary: Canary
) -> None:
    """The roots Obserwator would use, and the variables that gave them, are printed.

    The raw root is its store root; the line of its data root follows.
    """
    pytest.importorskip("obserwator")
    raw, data = producer_canary.obserwator_raw_root, producer_canary.obserwator_root

    result = _doctor(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"[OK] Wtyczka obserwator: domyślny katalog główny magazynu {raw}"
        " (zmienna OBSERWATOR_RAW_ROOT; nie istnieje)\n"
        f"[OK] Wtyczka obserwator: domyślny katalog danych {data}"
        " (zmienna OBSERWATOR_ROOT; nie istnieje)\n"
    ) in result.stdout
    assert producer_canary.appeared() == []


def _configure(tmp_path: Path, team: TeamSettings) -> None:
    """Write the settings file ``_doctor`` reads, with the table ``[team]``."""
    config = ConfigStore(tmp_path / "config" / "archiwista" / "config.toml")
    config.save(AppSettings(team=team))


def test_doctor_cli_reports_team_mode(tmp_path: Path) -> None:
    """The origin, the TLS pair, a key others may read, and the trusted proxies."""
    tls = team_tls(tmp_path / "tls")
    tls.key.chmod(0o644)
    team = TeamSettings(
        enabled=True,
        origin="https://archiwista.example.org",
        tls_cert=tls.cert,
        tls_key=tls.key,
        trusted_proxies=("127.0.0.1", "192.0.2.0/24"),
    )
    _configure(tmp_path, team)
    for argv, stdin in [
        (("users", "add", "--id", "anna", "--role", "admin"), None),
        (("users", "password", "--id", "anna", "--stdin"), "kajak-po-Rabie-o-swicie\n"),
    ]:
        made = _archiwista(tmp_path, *argv, stdin=stdin)
        assert made.returncode == 0, made.stderr

    result = _doctor(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert "[OK] Tryb zespołu: ludzie otwierają https://archiwista.example.org" in lines
    assert (
        f"[OK] Tryb zespołu: TLS w serwerze, certyfikat {tls.cert} i klucz {tls.key}"
        " wczytują się jako para"
    ) in lines
    assert (
        f"[UWAGA] Klucz TLS {tls.key} jest dostępny dla innych kont tego komputera"
        " (uprawnienia 0644)"
    ) in lines
    assert (
        f"    Naprawa: chmod 600 {tls.key} (do odczytu tylko przez konto serwera)"
        in (lines)
    )
    assert (
        "[OK] Tryb zespołu: zaufane serwery pośredniczące 127.0.0.1, 192.0.2.0/24"
        in lines
    )
    assert (
        "[OK] Tryb zespołu: administratorzy, którzy mogą się zalogować: anna" in lines
    )


def test_doctor_accepts_the_mode_of_a_key_from_systemds_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A key below ``$CREDENTIALS_DIRECTORY``, itself or by a link, may be 0440."""
    tls = team_tls(tmp_path / "credentials")
    tls.key.chmod(0o440)
    link = tmp_path / "server.key"
    link.symlink_to(tls.key)

    def levels(key: Path) -> list[str]:
        return [check.level for check in _tls_checks(tls.cert, key)]

    monkeypatch.delenv("CREDENTIALS_DIRECTORY", raising=False)
    assert levels(tls.key) == levels(link) == ["ok", "warning"]
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tls.key.parent))
    assert levels(tls.key) == levels(link) == ["ok"]
    # Another directory's credentials say nothing of this key
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path / "other"))
    assert levels(tls.key) == ["ok", "warning"]


def test_doctor_cli_reports_team_mode_without_tls_as_an_error(tmp_path: Path) -> None:
    """Neither TLS files nor a trusted proxy: the error serve would refuse with."""
    _configure(
        tmp_path, TeamSettings(enabled=True, origin="https://archiwista.example.org")
    )

    result = _doctor(tmp_path)

    assert result.returncode == 10, result.stdout + result.stderr
    assert "[BŁĄD] Tryb zespołu wymaga TLS" in result.stdout
    assert "Tryb zespołu: zaufane serwery" not in result.stdout
    assert "[BŁĄD] Tryb zespołu wymaga włączonego administratora" in result.stdout
    assert "Naprawa: Na tym komputerze: archiwista users add --id ID --role admin" in (
        result.stdout
    )
    assert not (tmp_path / "data").exists()


def test_doctor_cli_keeps_the_data_where_nogat_toml_puts_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``data_dir`` of the shared file in the user configuration directory wins."""
    # Arrange
    shared = tmp_path / "nogat-data"
    settings = tmp_path / "config" / "nogat" / "nogat.toml"
    settings.parent.mkdir(parents=True)
    settings.write_text(f'[nogat]\ndata_dir = "{shared}"\n', encoding="utf-8")
    monkeypatch.delenv("NOGAT_CONFIG")

    # Act
    doctor = _doctor(tmp_path)
    token = _archiwista(tmp_path, "token", "create", "--port", "8090")

    # Assert
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    assert (
        f"[OK] Ustawienia narzędzi Nogat: {settings}"
        " (katalog konfiguracji użytkownika; odczytany)"
    ) in doctor.stdout
    assert (
        f"[OK] Folder danych (baza stanu, obszary): {shared / 'archiwista'}"
        " ([nogat] data_dir w pliku nogat.toml)"
    ) in doctor.stdout
    assert token.returncode == 0, token.stdout + token.stderr
    assert (tmp_path / "state" / "nogat" / "archiwista" / "index.sqlite").is_file()
    assert not (shared / "archiwista" / "index.sqlite").exists()
    assert not (tmp_path / "data").exists()
