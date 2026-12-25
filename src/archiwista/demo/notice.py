"""The notice of the demo mode: the deployment's text, read from its file (A-ADR-074).

Archiwista holds no text of a notice, only what shows one: ``read_notice`` reads the
file the setting ``notice`` of ``[demo]`` names, at the start and at every visit, and
gives the page its blocks. The Markdown it knows is small: headings (``#``), quotes
(``>``), lists (``-``, ``*``), paragraphs and links (``[text](address)`` and
``<address>``). Everything else, HTML too, is text: the blocks hold plain strings, which
the page puts in as text and never as markup. An address becomes a link only as
``http``, ``https`` or ``mailto``; another one stays as it is written.
"""

import re
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlsplit

from archiwista.errors import ArchiwistaError
from archiwista.messages import message, with_detail

MAX_NOTICE_BYTES: Final = 64 * 1024

type Span = dict[str, str | None]
type Block = dict[str, Any]

_HEADING = re.compile(r"(#{1,6})\s+(.+?)(?:\s+#+)?")
_ITEM = re.compile(r"[-*]\s+(.+)")
_QUOTE = re.compile(r">\s?(.*)")
_LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)|<([^<>\s]+)>")
_MAIL = re.compile(r"[^@:/\s]+@[^@:/\s]+")


class DemoNoticeError(ArchiwistaError):
    """The file of the demo's notice cannot be shown: ``demo_notice_unusable``."""

    default_code = "io_error"
    default_reason = "demo_notice_unusable"


def read_notice(path: Path) -> list[Block]:
    """Return the blocks of the notice as the file holds it now.

    Parameters
    ----------
    path : Path
        A UTF-8 file of at most ``MAX_NOTICE_BYTES``.

    Raises
    ------
    DemoNoticeError
        The file cannot be read, is too large, is not UTF-8 or holds no text.
    """
    try:
        with path.open("rb") as file:
            content = file.read(MAX_NOTICE_BYTES + 1)
        if len(content) > MAX_NOTICE_BYTES:
            raise _unusable(path, message("demo.notice_large", limit=MAX_NOTICE_BYTES))
        text = content.decode("utf-8-sig")
    except OSError as error:
        raise _unusable(path, error.strerror or str(error)) from error
    except UnicodeDecodeError as error:
        raise _unusable(path, "UTF-8") from error
    blocks = parse_notice(text)
    if not blocks:
        raise _unusable(path, message("demo.notice_empty"))
    return blocks


def parse_notice(text: str) -> list[Block]:
    """Return the blocks of a Markdown text (see the module).

    A block has a ``kind``: ``heading`` with its ``level``, ``paragraph`` and ``quote``
    with their ``spans``, ``list`` with the spans of each of its ``items``. A span is a
    ``text`` with the ``href`` of a link, or ``None``. Lines that follow one another are
    one paragraph, quote or item, as in Markdown.
    """
    blocks: list[Block] = []
    lines: list[str] = []  # the open paragraph, quote or item
    kind = "paragraph"

    def close() -> None:
        nonlocal kind
        if lines:
            spans = _spans(" ".join(lines))
            if kind != "item":
                blocks.append({"kind": kind, "spans": spans})
            elif blocks and blocks[-1]["kind"] == "list":
                blocks[-1]["items"].append(spans)
            else:
                blocks.append({"kind": "list", "items": [spans]})
            lines.clear()
        kind = "paragraph"

    for raw in text.splitlines():
        line = raw.strip()
        if heading := _HEADING.fullmatch(line):
            close()
            blocks.append(
                {
                    "kind": "heading",
                    "level": len(heading[1]),
                    "spans": _spans(heading[2]),
                }
            )
        elif item := _ITEM.fullmatch(line):
            close()
            kind = "item"
            lines.append(item[1])
        elif quote := _QUOTE.fullmatch(line):
            if kind != "quote" or not quote[1].strip():
                close()
            if quote[1].strip():
                kind = "quote"
                lines.append(quote[1].strip())
        elif not line:
            close()
        else:
            if kind == "quote":
                close()
            lines.append(line)
    close()
    return blocks


def _spans(text: str) -> list[Span]:
    """Return the text cut at its links."""
    spans: list[Span] = []
    at = 0
    for found in _LINK.finditer(text):
        address = found[2] or found[3]
        href = _href(address, bare=found[2] is None)
        if href is None:
            continue
        if found.start() > at:
            spans.append({"text": text[at : found.start()], "href": None})
        spans.append({"text": found[1] or found[3], "href": href})
        at = found.end()
    if at < len(text):
        spans.append({"text": text[at:], "href": None})
    return spans


def _href(address: str, *, bare: bool) -> str | None:
    """Return the target of a link: ``http``, ``https`` or ``mailto`` only."""
    if not address.isprintable():
        return None
    if bare and _MAIL.fullmatch(address):
        return f"mailto:{address}"
    try:
        parts = urlsplit(address)
    except ValueError:
        return None
    if parts.scheme == "mailto":
        return address if _MAIL.fullmatch(parts.path) else None
    return address if parts.scheme in ("http", "https") and parts.netloc else None


def _unusable(path: Path, detail: str) -> DemoNoticeError:
    return DemoNoticeError(
        with_detail(message("demo.notice_unusable", path=path), detail),
        hint=message("demo.hint_notice"),
    )
