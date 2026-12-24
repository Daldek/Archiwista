"""Consumer-facing checks for the initial command-line entry point."""

import json
import logging
import os
import stat
from pathlib import Path

import pytest

from archiwista.cli import main
from archiwista.logs import ENV_LOG_LEVEL
from archiwista.messages import Lang, message
from archiwista.sources import SourceState
from tests.fixtures.cli_errors import refusal
from tests.fixtures.local_server import NoSources, local_paths

# ``--lang`` before or after the command (A-ADR-053 erratum 2), each language
# against the other one in ``nogat.toml``, which the option beats.
LANG_CASES = [
    pytest.param(lang, where, id=f"{lang}-{where}")
    for lang in ("en", "pl")
    for where in ("before", "after")
]
OTHER: dict[Lang, Lang] = {"en": "pl", "pl": "en"}


def test_cli_help_exits_successfully_in_polish(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Help is usable before any later command implementations are added."""
    status = main(["--help"])

    assert status == 0
    assert "przeglądarka lokalnego magazynu" in capsys.readouterr().out


@pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
def test_cli_local_data_closed_to_other_accounts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """What a command writes locally only its user reads, whatever the umask was."""
    os.umask(0o022)
    paths = local_paths(tmp_path)

    status = main(["token", "create", "--port", "8090"], paths=paths)

    capsys.readouterr()
    written = [paths.data_dir, *paths.data_dir.rglob("*")]
    assert status == 0
    assert paths.index_file in written
    assert stat.S_IMODE(paths.data_dir.stat().st_mode) == 0o700
    assert {
        str(path.relative_to(tmp_path)): stat.S_IMODE(path.stat().st_mode) & 0o077
        for path in written
    } == {str(path.relative_to(tmp_path)): 0 for path in written}


def _logged_by_a_command(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    *,
    before: tuple[str, ...] = (),
    after: tuple[str, ...] = (),
) -> tuple[int, str, str]:
    """Run ``source list --json`` with options around it, then log at every level.

    The four log calls come after the command, as the logs of a long run do.

    Returns
    -------
    tuple[int, str, str]
        The exit status, what the command wrote to standard output and what
        reached standard error during the whole run.
    """
    status = main(
        [*before, "source", "list", "--json", *after],
        registry=NoSources(),
        paths=local_paths(tmp_path),
    )
    logger = logging.getLogger("archiwista.cli_test")
    logger.debug("a-debug")
    logger.info("a-info")
    logger.warning("a-warning")
    logger.error("an-error")
    captured = capsys.readouterr()
    return status, captured.out, captured.err


def test_cli_logs_warnings_and_errors_to_stderr_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without options the logs are quiet, and standard output stays JSON."""
    status, out, err = _logged_by_a_command(tmp_path, capsys)

    assert status == 0
    assert json.loads(out) == {"items": []}
    assert err.splitlines() == [
        "WARNING archiwista.cli_test: a-warning",
        "ERROR archiwista.cli_test: an-error",
    ]


@pytest.mark.parametrize("where", ["before", "after"])
def test_cli_verbose_logs_debug_before_or_after_the_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], where: str
) -> None:
    """``--verbose`` is valid on either side of the command name."""
    before, after = (("--verbose",), ()) if where == "before" else ((), ("--verbose",))

    status, out, err = _logged_by_a_command(
        tmp_path, capsys, before=before, after=after
    )

    assert status == 0
    assert json.loads(out) == {"items": []}
    assert err.splitlines() == [
        "DEBUG archiwista.cli_test: a-debug",
        "INFO archiwista.cli_test: a-info",
        "WARNING archiwista.cli_test: a-warning",
        "ERROR archiwista.cli_test: an-error",
    ]


def test_cli_quiet_logs_errors_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--quiet`` leaves the errors of the log."""
    _, _, err = _logged_by_a_command(tmp_path, capsys, after=("--quiet",))

    assert err.splitlines() == ["ERROR archiwista.cli_test: an-error"]


def test_cli_log_level_variable_sets_the_level_and_an_option_beats_it(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``ARCHIWISTA_LOG_LEVEL`` applies unless the command line says otherwise."""
    monkeypatch.setenv(ENV_LOG_LEVEL, "info")

    _, _, from_variable = _logged_by_a_command(tmp_path, capsys)
    _, _, from_option = _logged_by_a_command(tmp_path, capsys, before=("--quiet",))

    assert from_variable.splitlines() == [
        "INFO archiwista.cli_test: a-info",
        "WARNING archiwista.cli_test: a-warning",
        "ERROR archiwista.cli_test: an-error",
    ]
    assert from_option.splitlines() == ["ERROR archiwista.cli_test: an-error"]


def test_cli_refuses_a_log_level_variable_that_names_no_level(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A mistyped level is a ``validation_error`` that names the variable."""
    monkeypatch.setenv(ENV_LOG_LEVEL, "loud")

    status = main(["source", "list"], registry=NoSources(), paths=local_paths(tmp_path))

    captured = capsys.readouterr()
    document = refusal(captured.out, captured.err, status)
    assert document["code"] == "validation_error"
    assert document["details"] == {
        "reason": "invalid_log_level",
        "option": ENV_LOG_LEVEL,
        "value": "loud",
        "allowed": ["debug", "info", "warning", "error"],
    }


def test_cli_refuses_verbose_and_quiet_together_in_any_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The options exclude each other, also when one stands before the command."""
    status = main(
        ["--verbose", "source", "list", "--quiet"],
        registry=NoSources(),
        paths=local_paths(tmp_path),
    )

    captured = capsys.readouterr()
    assert status == 2
    document = refusal(captured.out, captured.err, 2)
    assert document["code"] == "validation_error"
    assert document["details"] == {
        "reason": "exclusive_options",
        "options": ["--verbose", "--quiet"],
    }


def test_cli_refuses_an_unusable_nogat_toml_that_only_doctor_reports(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A broken shared file must not start Archiwista on another data directory."""
    # Arrange
    settings = tmp_path / "nogat.toml"
    settings.write_text("[nogat\n", encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    paths = local_paths(tmp_path)

    # Act
    status = main(["source", "list"], registry=NoSources(), paths=paths)
    refused = capsys.readouterr()
    doctor = main(["doctor"], registry=NoSources(), paths=paths)
    report = capsys.readouterr().out

    # Assert
    document = refusal(refused.out, refused.err, status)
    assert document["code"] == "validation_error"
    assert document["details"] == {
        "reason": "shared_settings",
        "path": str(settings),
        "option": "NOGAT_CONFIG",
    }
    assert refused.err.startswith(f"Plik ustawień narzędzi Nogat {settings} nie jest")
    assert doctor == 10
    assert f"[BŁĄD] Plik ustawień narzędzi Nogat {settings} nie jest" in report
    assert "do tego czasu każde polecenie poza archiwista doctor odmawia" in report
    assert not paths.data_dir.exists()


def test_cli_speaks_to_a_person_in_the_language_of_nogat_toml(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``lang = "en"`` turns the help and the line of a refusal into English."""
    # Arrange
    settings = tmp_path / "nogat.toml"
    settings.write_text('[nogat]\nlang = "en"\n', encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    monkeypatch.setenv(ENV_LOG_LEVEL, "loud")

    # Act
    main(["--help"])
    helped = capsys.readouterr().out
    status = main(["source", "list"], registry=NoSources(), paths=local_paths(tmp_path))
    refused = capsys.readouterr()

    # Assert
    assert "Archiwista — a browser for a local data store." in helped
    refusal(refused.out, refused.err, status)
    assert refused.err.startswith(
        f'The variable {ENV_LOG_LEVEL} has the value "loud", which is not a log level'
    )


class _MissingObserwator(NoSources):
    """A registry whose one producer, Obserwator, is not installed."""

    def producers(self) -> tuple[str, ...]:
        """Return Obserwator alone."""
        return ("obserwator",)

    def states(self) -> tuple[SourceState, ...]:
        """Return Obserwator's state, not installed."""
        return (self.state("obserwator"),)


def _nogat_toml_in(lang: Lang, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write a ``nogat.toml`` whose ``[nogat] lang`` is ``lang`` and use it."""
    settings = tmp_path / "nogat.toml"
    settings.write_text(f'[nogat]\nlang = "{lang}"\n', encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))


def _around(lang: Lang, where: str, *argv: str) -> list[str]:
    """Return ``argv`` with ``--lang lang`` before or after the command."""
    option = ["--lang", lang]
    return [*option, *argv] if where == "before" else [*argv, *option]


@pytest.mark.parametrize(("lang", "where"), LANG_CASES)
def test_cli_lang_renders_the_help_in_its_language_over_nogat_toml(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    lang: Lang,
    where: str,
) -> None:
    """The help of a command speaks the option's language, not ``nogat.toml``'s."""
    # Arrange
    _nogat_toml_in(OTHER[lang], tmp_path, monkeypatch)

    # Act
    status = main(_around(lang, where, "doctor", "--help"))
    out = capsys.readouterr().out

    # Assert
    assert status == 0
    assert message("cli.doctor_help", lang) in out
    assert message("cli.doctor_help", OTHER[lang]) not in out


@pytest.mark.parametrize(("lang", "where"), LANG_CASES)
def test_cli_lang_writes_a_usage_error_for_a_person_and_the_document_in_english(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    lang: Lang,
    where: str,
) -> None:
    """The line before the document is the option's; the document is English."""
    # Arrange
    _nogat_toml_in(OTHER[lang], tmp_path, monkeypatch)

    # Act
    status = main(
        _around(lang, where, "token", "create", "--port", "0"),
        paths=local_paths(tmp_path),
    )
    captured = capsys.readouterr()

    # Assert
    document = refusal(captured.out, captured.err, 2)
    assert status == 2
    assert document["details"] == {
        "reason": "out_of_range",
        "option": "port",
        "flag": "--port",
        "value": "0",
    }
    english = message("cli.port_invalid", "en", minimum=1)
    assert document["message"] == f"Option --port: {english}"
    line, hint = captured.err.splitlines()[:2]
    assert line.endswith(message("cli.port_invalid", lang, minimum=1))
    assert "archiwista token create --help" in hint


@pytest.mark.parametrize(("lang", "where"), LANG_CASES)
def test_cli_lang_writes_the_line_of_a_refusal_and_keeps_the_document_english(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    lang: Lang,
    where: str,
) -> None:
    """A command's refusal: the person's line in the option's language."""
    # Arrange
    _nogat_toml_in(OTHER[lang], tmp_path, monkeypatch)
    monkeypatch.setenv(ENV_LOG_LEVEL, "loud")
    values = {"variable": ENV_LOG_LEVEL, "value": "loud"}
    allowed = "debug, info, warning, error"

    # Act
    status = main(
        _around(lang, where, "source", "list"),
        registry=NoSources(),
        paths=local_paths(tmp_path),
    )
    captured = capsys.readouterr()

    # Assert
    document = refusal(captured.out, captured.err, status)
    assert document["message"] == message(
        "cli.log_level_invalid", "en", allowed=allowed, **values
    )
    assert captured.err.splitlines()[-2] == message(
        "cli.log_level_invalid", lang, allowed=allowed, **values
    )


@pytest.mark.parametrize("lang", ["en", "pl"])
def test_cli_lang_leaves_json_output_english(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    lang: Lang,
) -> None:
    """``--json`` output is the same English document under either language."""
    # Arrange
    _nogat_toml_in(OTHER[lang], tmp_path, monkeypatch)
    english = message("source.status_not_installed", "en")

    # Act
    before = main(
        ["--lang", lang, "source", "list", "--json"],
        registry=_MissingObserwator(),
        paths=local_paths(tmp_path),
    )
    first = capsys.readouterr().out
    after = main(
        ["source", "list", "--json", "--lang", lang],
        registry=_MissingObserwator(),
        paths=local_paths(tmp_path),
    )
    second = capsys.readouterr().out

    # Assert
    assert (before, after) == (0, 0)
    assert first == second
    [item] = json.loads(first)["items"]
    assert item["message"].endswith(english)
    assert message("source.status_not_installed", "pl") not in first


@pytest.mark.parametrize(("lang", "where"), LANG_CASES)
def test_cli_lang_turns_the_doctor_into_its_language_and_names_the_option(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    lang: Lang,
    where: str,
) -> None:
    """``archiwista doctor --lang en`` prints English and says where it came from."""
    # Arrange
    _nogat_toml_in(OTHER[lang], tmp_path, monkeypatch)
    origin = message("doctor.setting_option", lang, option="--lang")

    # Act
    main(
        _around(lang, where, "doctor"),
        registry=NoSources(),
        paths=local_paths(tmp_path),
    )
    report = capsys.readouterr().out

    # Assert
    assert message("doctor.language", lang, language=lang, origin=origin) in report
