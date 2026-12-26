"""Texts shared by every area."""

from archiwista.messages import Text

MESSAGES = {
    # A producer's own text in both languages (``messages.both``).
    "both": Text("{en}{pl:other}", "{en:other}{pl}"),
    "joined": Text(
        "{head}; {tail}",
        "{head}; {tail}",
    ),
    "with_detail": Text(
        "{message}: {detail}",
        "{message}: {detail}",
    ),
    "with_detail_sentence": Text(
        "{message:sentence}: {detail}{end}",
        "{message:sentence}: {detail}{end}",
    ),
}
