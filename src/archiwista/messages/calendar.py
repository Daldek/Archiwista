"""Calendar events of a download schedule: refusals and descriptions for people."""

from archiwista.messages import Text

MESSAGES = {
    # Refusals of `archiwista.jobs.oncalendar.parse_calendar`.
    "empty": Text(
        'The schedule is empty; write when to run, e.g. "daily Europe/Warsaw".',
        "Harmonogram jest pusty; wpisz, kiedy uruchamiać, np. „daily Europe/Warsaw”.",
    ),
    "zone_missing": Text(
        (
            'The schedule "{expression}" names no time zone; add " Europe/Warsaw" or'
            ' " UTC" at its end.'
        ),
        (
            "Harmonogram „{expression}” nie podaje strefy czasowej; dopisz na końcu"
            " „ Europe/Warsaw” lub „ UTC”."
        ),
    ),
    "zone_unknown": Text(
        (
            'The schedule "{expression}" names the time zone "{zone}", which this'
            ' computer does not know; write e.g. "Europe/Warsaw" or "UTC".'
        ),
        (
            "Harmonogram „{expression}” podaje strefę czasową „{zone}”, której ten"
            " komputer nie zna; wpisz np. „Europe/Warsaw” lub „UTC”."
        ),
    ),
    "zone_only": Text(
        (
            'The schedule "{expression}" names only a time zone; write when to run'
            ' before it, e.g. "daily {zone}".'
        ),
        (
            "Harmonogram „{expression}” podaje tylko strefę czasową; wpisz przed nią,"
            " kiedy uruchamiać, np. „daily {zone}”."
        ),
    ),
    "unreadable": Text(
        (
            'The schedule "{expression}" cannot be read at "{part}"; write it in'
            " systemd's OnCalendar syntax, e.g."
            ' "Mon..Fri *-*-* 07:00 Europe/Warsaw".'
        ),
        (
            "Nie można odczytać harmonogramu „{expression}” w miejscu „{part}”;"
            " zapisz go w składni OnCalendar systemd, np."
            " „Mon..Fri *-*-* 07:00 Europe/Warsaw”."
        ),
    ),
    "weekday_unknown": Text(
        (
            '"{part}" in the schedule "{expression}" is not a day of the week; write'
            " Mon, Tue, Wed, Thu, Fri, Sat or Sun, or the full name (e.g. Monday)."
        ),
        (
            "„{part}” w harmonogramie „{expression}” nie jest dniem tygodnia; wpisz"
            " Mon, Tue, Wed, Thu, Fri, Sat lub Sun albo pełną nazwę angielską"
            " (np. Monday)."
        ),
    ),
    "last_days": Text(
        (
            'The schedule "{expression}" counts days from the end of a month ("~"),'
            " which Archiwista does not support; write the days of the month"
            " instead."
        ),
        (
            "Harmonogram „{expression}” liczy dni od końca miesiąca („~”), czego"
            " Archiwista nie obsługuje; wpisz zamiast tego dni miesiąca."
        ),
    ),
    "fraction": Text(
        (
            'The schedule "{expression}" has a fraction of a second ("{part}");'
            " Archiwista takes whole seconds only."
        ),
        (
            "Harmonogram „{expression}” zawiera ułamek sekundy („{part}”); Archiwista"
            " przyjmuje tylko pełne sekundy."
        ),
    ),
    "star_step": Text(
        (
            'The schedule "{expression}" repeats from "*" ("{part}"), which systemd'
            ' does not read; write the first value, e.g. "00/15" instead of "*/15".'
        ),
        (
            "Harmonogram „{expression}” powtarza od „*” („{part}”), czego systemd nie"
            " odczytuje; wpisz pierwszą wartość, np. „00/15” zamiast „*/15”."
        ),
    ),
    "out_of_range": Text(
        '{field} {value} in the schedule "{expression}" is outside {low}–{high}.',
        (
            "{field} {value} w harmonogramie „{expression}” wykracza poza zakres"
            " {low}–{high}."
        ),
    ),
    "range_reversed": Text(
        (
            'The range "{part}" in the schedule "{expression}" runs backwards; write'
            " the smaller value first."
        ),
        (
            "Zakres „{part}” w harmonogramie „{expression}” jest odwrócony; wpisz"
            " najpierw mniejszą wartość."
        ),
    ),
    "step_zero": Text(
        (
            'The repetition "{part}" in the schedule "{expression}" has the step 0;'
            " write a step of at least 1."
        ),
        (
            "Powtórzenie „{part}” w harmonogramie „{expression}” ma krok 0; wpisz"
            " krok co najmniej 1."
        ),
    ),
    "step_too_long": Text(
        (
            'The step of the repetition "{part}" in the schedule "{expression}" is'
            " too long: the next value would pass {high}; write a smaller step or"
            " the value alone."
        ),
        (
            "Krok powtórzenia „{part}” w harmonogramie „{expression}” jest za długi:"
            " następna wartość przekroczyłaby {high}; wpisz mniejszy krok albo samą"
            " wartość."
        ),
    ),
    "never": Text(
        (
            'The schedule "{expression}" never comes: no moment of the years 1970 to'
            " 2199 matches it."
        ),
        (
            "Harmonogram „{expression}” nigdy nie nastąpi: nie pasuje do niego żaden"
            " moment lat 1970–2199."
        ),
    ),
    # The fields of a calendar event, at the start of ``out_of_range``.
    "field_year": Text("Year", "Rok"),
    "field_month": Text("Month", "Miesiąc"),
    "field_day": Text("Day", "Dzień"),
    "field_hour": Text("Hour", "Godzina"),
    "field_minute": Text("Minute", "Minuta"),
    "field_second": Text("Second", "Sekunda"),
    # Descriptions of `archiwista.jobs.oncalendar.describe_calendar`: the days,
    # then the times, then the zone in brackets.
    "zoned": Text("{text} ({zone})", "{text} ({zone})"),
    "zone_warsaw": Text("Polish time", "czas polski"),
    "words": Text("{first} {second}", "{first} {second}"),
    "list_pair": Text("{first} and {last}", "{first} i {last}"),
    "list_more": Text("{first}, {rest}", "{first}, {rest}"),
    "every_day": Text("every day", "codziennie"),
    # A weekday that opens a list (with its preposition), one that continues it,
    # and one that bounds a range ("od poniedziałku do piątku").
    "weekday_on_mon": Text("on Mondays", "w poniedziałki"),
    "weekday_on_tue": Text("on Tuesdays", "we wtorki"),
    "weekday_on_wed": Text("on Wednesdays", "w środy"),
    "weekday_on_thu": Text("on Thursdays", "w czwartki"),
    "weekday_on_fri": Text("on Fridays", "w piątki"),
    "weekday_on_sat": Text("on Saturdays", "w soboty"),
    "weekday_on_sun": Text("on Sundays", "w niedziele"),
    "weekday_then_mon": Text("Mondays", "poniedziałki"),
    "weekday_then_tue": Text("Tuesdays", "wtorki"),
    "weekday_then_wed": Text("Wednesdays", "środy"),
    "weekday_then_thu": Text("Thursdays", "czwartki"),
    "weekday_then_fri": Text("Fridays", "piątki"),
    "weekday_then_sat": Text("Saturdays", "soboty"),
    "weekday_then_sun": Text("Sundays", "niedziele"),
    "weekday_range_mon": Text("Monday", "poniedziałku"),
    "weekday_range_tue": Text("Tuesday", "wtorku"),
    "weekday_range_wed": Text("Wednesday", "środy"),
    "weekday_range_thu": Text("Thursday", "czwartku"),
    "weekday_range_fri": Text("Friday", "piątku"),
    "weekday_range_sat": Text("Saturday", "soboty"),
    "weekday_range_sun": Text("Sunday", "niedzieli"),
    "weekdays_range": Text("{first} to {last}", "od {first} do {last}"),
    # A month of a date ("24 grudnia"), one that opens a list of months (with its
    # preposition) and one that continues it ("w lipcu i sierpniu").
    "month_of_jan": Text("January", "stycznia"),
    "month_of_feb": Text("February", "lutego"),
    "month_of_mar": Text("March", "marca"),
    "month_of_apr": Text("April", "kwietnia"),
    "month_of_may": Text("May", "maja"),
    "month_of_jun": Text("June", "czerwca"),
    "month_of_jul": Text("July", "lipca"),
    "month_of_aug": Text("August", "sierpnia"),
    "month_of_sep": Text("September", "września"),
    "month_of_oct": Text("October", "października"),
    "month_of_nov": Text("November", "listopada"),
    "month_of_dec": Text("December", "grudnia"),
    "month_in_jan": Text("in January", "w styczniu"),
    "month_in_feb": Text("in February", "w lutym"),
    "month_in_mar": Text("in March", "w marcu"),
    "month_in_apr": Text("in April", "w kwietniu"),
    "month_in_may": Text("in May", "w maju"),
    "month_in_jun": Text("in June", "w czerwcu"),
    "month_in_jul": Text("in July", "w lipcu"),
    "month_in_aug": Text("in August", "w sierpniu"),
    "month_in_sep": Text("in September", "we wrześniu"),
    "month_in_oct": Text("in October", "w październiku"),
    "month_in_nov": Text("in November", "w listopadzie"),
    "month_in_dec": Text("in December", "w grudniu"),
    "month_then_jan": Text("January", "styczniu"),
    "month_then_feb": Text("February", "lutym"),
    "month_then_mar": Text("March", "marcu"),
    "month_then_apr": Text("April", "kwietniu"),
    "month_then_may": Text("May", "maju"),
    "month_then_jun": Text("June", "czerwcu"),
    "month_then_jul": Text("July", "lipcu"),
    "month_then_aug": Text("August", "sierpniu"),
    "month_then_sep": Text("September", "wrześniu"),
    "month_then_oct": Text("October", "październiku"),
    "month_then_nov": Text("November", "listopadzie"),
    "month_then_dec": Text("December", "grudniu"),
    "day_of_every_month": Text(
        "on day {day} of every month", "{day}. dnia każdego miesiąca"
    ),
    "days_of_every_month": Text(
        "on days {days} of every month", "w dniach {days} każdego miesiąca"
    ),
    "date_of_months": Text("on {day} {months}", "{day} {months}"),
    "days_of_months": Text("on days {days} of {months}", "w dniach {days} {months}"),
    "in_year": Text("in {year}", "w roku {year}"),
    "in_years": Text("in {years}", "w latach {years}"),
    "at_times": Text("at {times}", "o {times}"),
    "every_hours_one": Text("every hour", "co godzinę"),
    "every_hours_few": Text("every {count} hours", "co {count} godziny"),
    "every_hours_many": Text("every {count} hours", "co {count} godzin"),
    "every_minutes_one": Text("every minute", "co minutę"),
    "every_minutes_few": Text("every {count} minutes", "co {count} minuty"),
    "every_minutes_many": Text("every {count} minutes", "co {count} minut"),
    "every_seconds_one": Text("every second", "co sekundę"),
    "every_seconds_few": Text("every {count} seconds", "co {count} sekundy"),
    "every_seconds_many": Text("every {count} seconds", "co {count} sekund"),
    "period_at": Text("{period} at {marks}", "{period} o {marks}"),
    "period_between": Text(
        "{period} from {first} to {last}", "{period} od {first} do {last}"
    ),
    "at_hours_minutes": Text(
        "at hours {hours}, minutes {minutes}",
        "w godzinach {hours}, w minutach {minutes}",
    ),
    "at_hours_minutes_seconds": Text(
        "at hours {hours}, minutes {minutes}, seconds {seconds}",
        "w godzinach {hours}, w minutach {minutes}, w sekundach {seconds}",
    ),
}
