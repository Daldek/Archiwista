# Archiwista: a local web application for browsing spatial-data stores

Archiwista shows on a map and in a catalog what Kartograf (Polish and Czech
spatial data) and Obserwator (IMGW-PIB and ČHMÚ archives and series) have
downloaded, with file previews, version comparison and projects with their
own data. It is for hydrologists and GIS specialists who use those stores,
alone on their computer or as a team on a local network. Archiwista never
writes to a store itself: every download, a scheduled one too, goes through
the producer.

## Installation

On Linux (tested on Debian 13), as the user who will run Archiwista:

1. Install Git (`sudo apt install git` on Debian) and
   [uv](https://docs.astral.sh/uv/getting-started/installation/). uv takes
   Python 3.12 or newer from the system or downloads it; no other system
   package is needed.
2. Download the latest release, 0.8.0, by its tag and install it with its
   locked dependencies, Kartograf 0.12.0 and Obserwator 3.10.0 among them:

   ```bash
   git clone --branch v0.8.0 --depth 1 https://github.com/Daldek/Archiwista.git
   cd Archiwista
   uv sync --locked --all-extras
   ```

3. Check that it works. Each line is one check, and a problem comes with its
   fix; before the first start, the missing settings file and store are only
   warnings:

   ```bash
   uv run archiwista doctor
   ```

4. Start the server, which opens the GUI in your browser:

   ```bash
   uv run archiwista serve
   ```

   The server listens on `127.0.0.1`, port 8090. The GUI opens at a one-time
   address valid for 10 minutes; if no browser opens, open the address the
   terminal shows. `Ctrl+C` stops the server.

## First use

1. **Choose a store.** Without one, „Pierwsze uruchomienie” asks for the
   Kartograf store root (the directory with `kartograf-store.json`) or
   Obserwator's directories; „Zapisz i zindeksuj” saves them and indexes the
   store in the background. When Kartograf or Obserwator keep a store in
   their default directories of `nogat.toml`, Archiwista takes it as
   „Magazyn domyślny” and skips this step.
2. **Choose an area and a product.** In „Mapa”, draw a „Prostokąt” or a
   „Wielokąt”, take „Widok mapy” or a sheet code, or load a „Plik…”; then
   pick a product. „Stan lokalny” shows how much of the area the store holds.
3. **Open a file.** Click its outline on the map, or a row of the list that
   „Pokaż pliki obszaru w Katalogu” opens: the file's card shows its versions
   („Oś wersji”) and a „Podgląd”.
4. **Download what is missing.** For Kartograf's data, „Sprawdź u źródła” in
   „U źródła” asks the source and „Pobierz…” shows the plan; for Obserwator's
   archives, „Polecenia producenta” in „Magazyn”. Nothing is written before
   you confirm the plan; on a team server this needs the role „zapis do
   magazynu”.

## More

- [User guide](docs/USAGE.md): every view, projects, the download schedule
  („Zadania” → „Harmonogram”), `nogat.toml`, a team server, the command line,
  upgrading and troubleshooting.
- „Instrukcja” in the app's top bar: a short illustrated guide in Polish, at
  [`/guide`](http://127.0.0.1:8090/guide) of the running server.
- [Changelog](docs/CHANGELOG.md) ·
  [API and CLI for scripts and agents](docs/AGENT_API.md) ·
  [Contributing](CONTRIBUTING.md) · [MIT licence](LICENSE)

Author: [Piotr de Bever](https://www.linkedin.com/in/piotr-de-bever/).
