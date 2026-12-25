/**
 * Texts of „Harmonogram” in „Zadania” (views/schedule.js; A-ADR-065): the
 * download schedule of the server's `config.toml`, each entry with its
 * command, when it runs, its last and next run and its state, what an
 * administrator does with it and the form of an entry. The states of an
 * entry are the words of `archiwista schedule list`; the states of a run are
 * the shared words of `common` (`job_state`).
 */

export const schedule = {
  intro:
    "Pobrania, które serwer uruchamia sam o stałych porach, każde jako zadanie „pobranie”. " +
    "Harmonogram jest zapisany w pliku config.toml serwera i tylko tam.",
  read_only: "Zmieniać harmonogram może administrator (rola admin).",
  /** An administrator who cannot run an entry now: what „Uruchom teraz” needs. */
  run_needs:
    "„Uruchom teraz” wymaga roli admin i uprawnienia „zapis do magazynu” (rola " +
    "store_writer), a do tego wyłączonego trybu offline.",
  not_running:
    "Ten serwer nie uruchamia harmonogramu, bo działa bez zadań w tle: wpisy uruchomi " +
    "dopiero serwer z zadaniami.",
  alerts:
    "Gdy uruchomienie z harmonogramu zakończy się błędem albo dwa razy z rzędu częściowo, " +
    "serwer uruchamia polecenie alertu ([schedule_alert] w config.toml).",
  add: "Nowy wpis",
  add_title: "Dodaj pobranie do harmonogramu",
  empty: "Harmonogram nie ma wpisów.",
  table: "Harmonogram pobrań",
  scroll: "Przesuń tabelę w bok, aby zobaczyć pozostałe kolumny.",
  columns: {
    name: "Nazwa",
    command: "Polecenie",
    when: "Kiedy",
    last: "Ostatnie uruchomienie",
    next: "Następne uruchomienie",
    state: "Stan",
    actions: "Działania",
  },
  command_value: "{producer} · {command}",
  store: "magazyn „{store}”",
  after: "po zakończeniu „{entry}”",
  when_title: "OnCalendar: {when}",
  never: "jeszcze nie",
  /** A run a person started („Uruchom teraz”), not the scheduler. */
  by_person: "ręcznie: {who}",
  you: "Ty",
  details: "Szczegóły",
  details_hide: "Ukryj szczegóły",
  /** The states of an entry, as `archiwista schedule list` says them. */
  states: {
    paused: "wstrzymany",
    queued: "w kolejce",
    running: "trwa",
    invalid: "błędny",
    waiting: "czeka",
    ended: "bez dalszych uruchomień",
    scheduled: "zaplanowany",
  },
  waiting: "Czeka od {time} na zakończenie „{entry}”.",
  refusal: "Nie uruchomiono {time}: {detail}",
  /** A problem of an entry with the fix the server knows. */
  problem: "{message} — {hint}",
  actions: {
    label: "Działania wpisu „{name}”",
    run: "Uruchom teraz",
    run_title: "Uruchom ten wpis teraz jako twoje pobranie; liczy się jako jego uruchomienie.",
    run_no_store_write:
      "Uruchomienie wymaga roli admin i uprawnienia „zapis do magazynu” (rola " +
      "store_writer), a ta sesja nie ma uprawnienia „zapis do magazynu”.",
    run_active: "Uruchomienie tego wpisu jeszcze czeka w kolejce albo trwa.",
    pause: "Wstrzymaj",
    pause_title: "Wpis zostaje w harmonogramie, ale nie będzie uruchamiany.",
    resume: "Wznów",
    resume_title: "Wpis znów będzie uruchamiany według harmonogramu, od najbliższego terminu.",
    edit: "Edytuj",
    check: "Sprawdź",
    check_title: "Sprawdź u źródła, co pobrałoby uruchomienie teraz; nic nie zostanie pobrane.",
    remove: "Usuń",
  },
  done: {
    added: "Dodano wpis „{name}”.",
    saved: "Zapisano wpis „{name}”.",
    removed: "Usunięto wpis „{name}”.",
  },
  remove: {
    title: "Usunąć wpis „{name}”?",
    text:
      "Wpis zniknie z harmonogramu i z pliku config.toml serwera. Jego dotychczasowe " +
      "uruchomienia zostaną na liście zadań.",
    cancel: "Anuluj",
    yes: "Usuń wpis",
  },
  /** The plan of „Sprawdź”, from the `check` job's summary. */
  check: {
    todo: "Do pobrania teraz: {todo} z {positions} pozycji planu, {size}.",
    size: "rozmiar {size}",
    size_partial: "rozmiar co najmniej {size}",
    size_unknown: "rozmiar nieznany",
    nothing:
      "Magazyn ma już wszystko, co podało źródło: uruchomienie nie miałoby teraz " +
      "czego pobrać.",
  },
  form: {
    title_new: "Nowy wpis harmonogramu",
    title_edit: "Edycja wpisu „{name}”",
    id: "Identyfikator",
    id_hint: "Krótki i stały: małe litery, cyfry, „-” i „_”, najwyżej 32 znaki, np. imgw-noc.",
    name: "Nazwa",
    name_hint: "Co pobiera, dla ludzi, np. „IMGW-PIB: zbiory nocne”.",
    call: "Polecenie producenta",
    producer: "Producent",
    /** A producer of the entry whose plugin offers no commands now. */
    producer_missing: "{producer} (niedostępny)",
    command: "Polecenie",
    /** A command of the entry the producer's catalog does not offer now. */
    command_missing: "{command} (spoza katalogu)",
    command_none: "Ten producent nie ma poleceń, które można zaplanować.",
    paste: "Wklej polecenie producenta",
    paste_hint:
      "Gotowa linia, np. „obserwator store sync --datasets pl.imgw.hydro_daily " +
      "--years 2025,2026”, wypełni producenta, polecenie i opcje.",
    paste_read: "Wczytaj",
    paste_done: "Wczytano polecenie {producer} · {command}.",
    paste_not_offered:
      "Polecenia {producer} · {command} nie można zaplanować: nie pracuje na magazynie albo " +
      "nie ma planu bez skutków.",
    options: "Opcje",
    options_none: "To polecenie nie ma opcji do ustawienia.",
    options_kept: "Bez zmian zostają też opcje spoza formularza: {options}",
    store: "Magazyn",
    store_default: "domyślny: pierwszy magazyn z katalogiem producenta",
    store_hint: "Magazyn, do którego zapisuje uruchomienie.",
    when: "Kiedy",
    pattern: "Wzór",
    patterns: {
      daily: "Codziennie o …",
      weekly: "Co tydzień w … o …",
      monthly: "Co miesiąc dnia … o …",
      hourly: "Co godzinę o minucie …",
      custom: "Własne wyrażenie",
    },
    time: "Godzina",
    weekday: "Dzień tygodnia",
    weekdays: {
      Mon: "poniedziałek",
      Tue: "wtorek",
      Wed: "środa",
      Thu: "czwartek",
      Fri: "piątek",
      Sat: "sobota",
      Sun: "niedziela",
    },
    day: "Dzień miesiąca",
    day_hint: "Od 1 do 28, które ma każdy miesiąc; inny dzień wpisz w wyrażeniu.",
    minute: "Minuta",
    zone: "Strefa czasowa",
    zones: {
      "Europe/Warsaw": "czas polski",
      UTC: "UTC",
    },
    expression: "Wyrażenie OnCalendar",
    expression_hint:
      "Składnia OnCalendar systemd ze strefą czasową, np. „*-*-* 00:30:00 UTC” albo " +
      "„Sat 07:00 Europe/Warsaw”; wzór powyżej wpisuje je sam.",
    next: "Najbliższe uruchomienia: {times}.",
    next_none: "To wyrażenie nie ma już kolejnych terminów.",
    after: "Po zakończeniu wpisu",
    after_none: "— bez czekania —",
    after_hint: "Uruchomienie poczeka, aż skończy się uruchomienie wybranego wpisu.",
    catch_up: "Nadrób pominięte po starcie serwera",
    catch_up_hint:
      "Gdy serwer nie działał w terminie, wpis uruchomi się raz zaraz po starcie " +
      "(jak Persistent=true w systemd).",
    enabled: "Włączony",
    enabled_hint: "Wyłączony wpis zostaje w harmonogramie, ale nie jest uruchamiany.",
    invalid: "Popraw zaznaczone pola.",
    cancel: "Anuluj",
    save: "Zapisz",
    add: "Dodaj wpis",
  },
};
