# SKPodcasty Podcast Downloader

> **Jazyk:** [English](../README.md) | **Slovenčina** | [Čeština](README-CZ.md)  
> **Jednoduchý návod na použitie (pre bežných používateľov):** [Slovenčina](README-USER-SK.md) | [Čeština](README-USER-CZ.md) | [English](README-USER.md)

## Popis

Desktopová (Tkinter GUI) aj konzolová (CLI) aplikácia na sťahovanie epizód podcastov zo stránky **skpodcasty.sk** a z priamych **RSS feedov**. Program vytvorí priečinok podľa názvu podcastu, chronologicky očísluje epizódy (`001` = najstaršia) a spoľahlivo stiahne všetky dostupné audio súbory.

![SKPodcasty Downloader](screenshot.png)

## Štruktúra projektu

```text
├── README.md                 # Hlavná technická dokumentácia (EN)
├── requirements.txt          # Zoznam závislostí (runtime, testy, build)
├── docs/
│   ├── README-SK.md          # Technická dokumentácia (SK)
│   ├── README-CZ.md          # Technická dokumentácia (CZ)
│   ├── README-USER.md        # Používateľský návod krok za krokom (EN)
│   ├── README-USER-SK.md     # Používateľský návod krok za krokom (SK)
│   ├── README-USER-CZ.md     # Používateľský návod krok za krokom (CZ)
│   └── screenshot.png        # Ukážka rozhrania aplikácie
├── src/
│   ├── main.py               # Vstupný bod aplikácie (GUI / CLI)
│   ├── cli.py                # Spracovanie argumentov a beh v CLI
│   ├── gui.py                # Moderné HiDPI Tkinter rozhranie
│   ├── config.py             # Centrálna konfigurácia, konštanty a UI téma
│   ├── models.py             # Dátové modely a enumy (Episode, Summary, Strategy)
│   ├── logging_setup.py      # Nastavenie konzolového, GUI a súborového logovania
│   ├── utils.py              # Validácia URL, slugify, kontrola disku, pomocné funkcie
│   ├── http_client.py        # HTTP session, opakovanie požiadaviek, detekcia Cloudflare
│   ├── rss.py                # RSS XML parser a vyhľadávanie cez Apple Podcasts API
│   ├── scraper.py            # Adaptívny HTML scraper a prechádzanie stránkovania
│   └── downloader.py         # Orchestrácia sťahovania a atómický zápis súborov
├── tests/                    # Modulárne unit testy (pytest)
├── tools/
│   └── build_exe.py          # Build skript pre onefile EXE (PyInstaller)
├── build/                    # Dočasné build súbory PyInstallera
└── dist/                     # Výsledný samostatný spustiteľný súbor
```

## Kľúčové funkcie

- **Viacvrstvové získavanie epizód (`Auto` režim):**
  - Detekcia priameho RSS feedu vloženého na stránke podcastu
  - Adaptívny HTML scraping všetkých podstránok (`?page=`, `/page/`, `/epage/`, `rel="next"`, zúženie na sekciu `#epizody`)
  - Automatický fallback cez Apple Podcasts / iTunes API pri JS prehrávači alebo Cloudflare ochrane
- **Priama podpora RSS feedov:** stačí vložiť RSS URL ľubovoľného podcastu
- **Moderné HiDPI Tkinter GUI:** Windows Per-Monitor V2 DPI podpora, ostré škálované prvky, beh na pozadí bez zamŕzania, živé počítadlá, progres bar, tmavá konzola logu, vloženie zo schránky a otvorenie priečinka
- **Spoľahlivé sťahovanie:** atómický zápis `.tmp` -> `os.replace()`, automatické opakovanie s exponenciálnym backoff, ošetrenie HTTP `429`, detekcia prípony (`.mp3`, `.m4a`, `.ogg`, `.wav`, `.aac`, `.opus`), deduplikácia a kontrola voľného miesta na disku

## Požiadavky

- Python 3.10+ (overené na Python 3.13)
- Balíčky z [requirements.txt](../requirements.txt)
- Voliteľne: `cloudscraper` (pri prísnejšej Cloudflare ochrane)

## Inštalácia

```bash
pip install -r requirements.txt
```

## Použitie

### Grafický režim (GUI)

```bash
python -m src.main
# alebo
python src/main.py
```

Dostupné režimy získania:
- **Auto (HTML scraping + RSS fallback)** *(predvolené)*
- **Len HTML scraping (skpodcasty.sk)**
- **Priamo RSS / Apple Podcasts API**

### Konzolový režim (CLI)

```bash
python -m src.main --url "https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou" --out "./podcasty"
```

Prepínače CLI:
- `--url` – URL podcastu na `skpodcasty.sk` alebo priamy RSS feed
- `--out` – Cieľový priečinok (predvolene aktuálny priečinok)
- `--strategy {auto,web,rss}` – Režim získania epizód (predvolene `auto`)
- `--overwrite` – Prepísať už stiahnuté audio súbory
- `--cleanup` – Zmazať `episodes.txt` a `downloader.log` po úspešnom dokončení
- `--debug-html` – Uložiť stiahnuté HTML do `debug_page.html`

## Vytvorenie samostatného `.exe` súboru

Build do `dist/skpodcasty-podcast-downloader.exe` (dočasné súbory sa uložia do `build/`):

```bash
python tools/build_exe.py
```

Ak chceš verziu s konzolovým oknom (pre ladenie alebo CLI na Windows):

```bash
python tools/build_exe.py --console
```

## Spustenie testov

```bash
python -m pytest
```

## Licencia

Zadarmo
