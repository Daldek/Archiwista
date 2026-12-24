# Archiwista: browse, download and compare Kartograf and Obserwator data

## What it is

Archiwista is a local web application for the data stores of Kartograf (Polish and
Czech spatial data) and Obserwator (IMGW-PIB and ČHMÚ archives and series). It shows
what a store holds on a map and in a catalog, with file previews and version
comparison, and downloads what is missing through Kartograf and Obserwator, from a
plan you confirm or on a schedule. Projects pin the versions you work with and hold
your own data. It is for hydrologists and GIS specialists, alone or as a team on a
local network.

## Installation

Prerequisites: Linux, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone --branch v0.10.0 --depth 1 https://github.com/Daldek/Archiwista.git
cd Archiwista
uv sync --locked --all-extras
uv run archiwista doctor    # check the installation
uv run archiwista serve     # start: the GUI opens in your browser
```

## First use

1. In „Pierwsze uruchomienie” give the Kartograf store root (the directory with
   `kartograf-store.json`) or Obserwator's directories, then „Zapisz i zindeksuj”.
   A default store from `nogat.toml` skips this step.
2. In „Mapa” draw an area with „Prostokąt” or „Wielokąt” and choose a product:
   „Stan lokalny” shows how much of the area the store holds.
3. Click a file's outline: its card shows the versions („Oś wersji”) and a „Podgląd”.
4. Download what is missing with „Sprawdź u źródła” and „Pobierz…” in „U źródła”,
   or with „Polecenia producenta” in „Magazyn” for Obserwator's archives. Nothing is
   written before you confirm the plan.

## More

- [User guide](https://github.com/Daldek/Archiwista/blob/main/docs/USAGE.md)
- [In-app guide](https://github.com/Daldek/Archiwista/blob/main/src/archiwista/web/guide/index.html) in Polish: „Instrukcja” in the
  top bar, `/guide` of the running server
- [Changelog](https://github.com/Daldek/Archiwista/blob/main/docs/CHANGELOG.md)
- [Licence](https://github.com/Daldek/Archiwista/blob/main/LICENSE)

MIT licence · Author: [Piotr de Bever](https://www.linkedin.com/in/piotr-de-bever/)
