# SKPodcasty Podcast Downloader

> **Jazyk:** [English](../README.md) | [Slovenčina](README-SK.md) | **Čeština**  
> **Jednoduchý návod k použití (pro běžné uživatele):** [Čeština](README-USER-CZ.md) | [Slovenčina](README-USER-SK.md) | [English](README-USER.md)

## Popis

Desktopová (Tkinter GUI) i konzolová (CLI) aplikace pro stahování epizod podcastů z webu **skpodcasty.sk** a z přímých **RSS feedů**. Program vytvoří složku podle názvu podcastu, chronologicky očísluje epizody (`001` = nejstarší) a spolehlivě stáhne všechny dostupné audio soubory.

![SKPodcasty Downloader](screenshot.png)

## Struktura projektu

```text
├── README.md                 # Hlavní technická dokumentace (EN)
├── requirements.txt          # Seznam závislostí (runtime, testy, build)
├── docs/
│   ├── README-SK.md          # Technická dokumentace (SK)
│   ├── README-CZ.md          # Technická dokumentace (CZ)
│   ├── README-USER.md        # Uživatelský návod krok za krokem (EN)
│   ├── README-USER-SK.md     # Uživatelský návod krok za krokem (SK)
│   ├── README-USER-CZ.md     # Uživatelský návod krok za krokem (CZ)
│   └── screenshot.png        # Ukázka rozhraní aplikace
├── src/
│   ├── main.py               # Vstupní bod aplikace (GUI / CLI)
│   ├── cli.py                # Zpracování argumentů a běh v CLI
│   ├── gui.py                # Moderní HiDPI Tkinter rozhraní
│   ├── config.py             # Centrální konfigurace, konstanty a UI téma
│   ├── models.py             # Datové modely a výčty (Episode, Summary, Strategy)
│   ├── logging_setup.py      # Nastavení konzolového, GUI a souborového logování
│   ├── utils.py              # Validace URL, slugify, kontrola disku, pomocné funkce
│   ├── http_client.py        # HTTP session, opakování požadavků, detekce Cloudflare
│   ├── rss.py                # RSS XML parser a vyhledávání přes Apple Podcasts API
│   ├── scraper.py            # Adaptivní HTML scraper a procházení stránkování
│   └── downloader.py         # Orchestrace stahování a atomický zápis souborů
├── tests/                    # Modulární unit testy (pytest)
├── tools/
│   └── build_exe.py          # Build skript pro onefile EXE (PyInstaller)
├── build/                    # Dočasné build soubory PyInstalleru
└── dist/                     # Výsledný samostatný spustitelný soubor
```

## Klíčové funkce

- **Vícevrstvé získávání epizod (`Auto` režim):**
  - Detekce přímého RSS feedu přímo na stránce podcastu
  - Adaptivní HTML scraping všech podstránek (`?page=`, `/page/`, `/epage/`, `rel="next"`, zúžení na sekci `#epizody`)
  - Automatický fallback přes Apple Podcasts / iTunes API při JS přehrávači nebo ochraně Cloudflare
- **Přímá podpora RSS feedů:** stačí vložit RSS URL libovolného podcastu
- **Moderní HiDPI Tkinter GUI:** podpora Windows Per-Monitor V2 DPI, ostré škálované prvky, běh na pozadí bez zamrzání, živá počítadla, ukazatel průběhu, tmavá konzole logu, vložení ze schránky a otevření složky
- **Spolehlivé stahování:** atomický zápis `.tmp` -> `os.replace()`, automatické opakování s exponenciálním backoff, ošetření HTTP `429`, detekce přípony (`.mp3`, `.m4a`, `.ogg`, `.wav`, `.aac`, `.opus`), deduplikace a kontrola volného místa na disku

## Požadavky

- Python 3.10+ (ověřeno na Python 3.13)
- Balíčky z [requirements.txt](../requirements.txt)
- Volitelně: `cloudscraper` (při přísnější ochraně Cloudflare)

## Instalace

```bash
pip install -r requirements.txt
```

## Použití

### Grafický režim (GUI)

```bash
python -m src.main
# nebo
python src/main.py
```

Dostupné režimy získání:
- **Auto (HTML scraping + RSS fallback)** *(výchozí)*
- **Len HTML scraping (skpodcasty.sk)**
- **Priamo RSS / Apple Podcasts API**

### Konzolový režim (CLI)

```bash
python -m src.main --url "https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou" --out "./podcasty"
```

Přepínače CLI:
- `--url` – URL podcastu na `skpodcasty.sk` nebo přímý RSS feed
- `--out` – Cílová složka (výchozí je aktuální složka)
- `--strategy {auto,web,rss}` – Režim získání epizod (výchozí `auto`)
- `--overwrite` – Přepsat již stažené audio soubory
- `--cleanup` – Smazat `episodes.txt` a `downloader.log` po úspěšném dokončení
- `--debug-html` – Uložit stažené HTML do `debug_page.html`

## Sestavení samostatného `.exe` souboru

Build do `dist/skpodcasty-podcast-downloader.exe` (dočasné soubory se uloží do `build/`):

```bash
python tools/build_exe.py
```

Pokud chceš verzi s konzolovým oknem (pro ladění nebo CLI na Windows):

```bash
python tools/build_exe.py --console
```

## Spuštění testů

```bash
python -m pytest
```

## Licence

Zdarma
