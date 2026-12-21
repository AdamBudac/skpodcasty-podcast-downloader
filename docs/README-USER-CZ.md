# Návod k použití – SKPodcasty Downloader

> **Jazyk návodu:** [Slovenčina](README-USER-SK.md) | **Čeština** | [English](README-USER.md)  
> **Pro vývojáře (technická dokumentace):** [Čeština](README-CZ.md) | [Slovenčina](README-SK.md) | [English](../README.md)

Tento program ti umožní **snadno stáhnout všechny epizody tvého oblíbeného podcastu** z webu **skpodcasty.sk** přímo do počítače (např. pro poslech bez internetu v autě, mobilu nebo MP3 přehrávači). Nepotřebuješ žádné technické znalosti.

![SKPodcasty Downloader](screenshot.png)

---

## 1. Spuštění programu

1. Otevři složku, kde máš uložený soubor **`skpodcasty-podcast-downloader.exe`**.
2. **Dvakrát klikni** na `skpodcasty-podcast-downloader.exe`.
3. Otevře se přehledné okno programu **SKPodcasty Downloader**.

> **Poznámka pro Windows:** Pokud se při prvním spuštění zobrazí modré okno *„Systém Windows ochránil váš počítač“* (SmartScreen), klikni na **Další informace** a poté na **Přesto spustit**. Program je bezpečný – jen nemá placený digitální podpis.

---

## 2. Jak stáhnout podcast (krok za krokem)

### Krok 1: Zkopíruj adresu podcastu
1. Otevři v prohlížeči stránku **[skpodcasty.sk](https://skpodcasty.sk)** a najdi podcast, který chceš stáhnout.
2. Klikni nahoře do adresního řádku prohlížeče a zkopíruj celý odkaz (například `https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou`) pomocí **Ctrl + C** nebo pravým tlačítkem myši → **Kopírovat**.

### Krok 2: Vlož adresu do programu
1. V okně programu klikni na tlačítko **Vložiť** hned vedle pole *URL podcastu* (nebo klikni do pole a stiskni **Ctrl + V**).
2. *(Tip: Program podporuje i přímé RSS odkazy podcastů, pokud nějaký máš.)*

### Krok 3: Vyber, kam se epizody uloží
1. U položky **Cieľový priečinok** klikni na tlačítko **Vybrať...** a vyber složku (např. *Hudba* nebo *Plocha*).
2. Program uvnitř automaticky vytvoří novou podsložku s názvem podcastu, aby byly všechny díly pěkně pohromadě.

### Krok 4: Nastavení (můžeš nechat tak, jak jsou)
- **Režim získania:** Ponech výchozí možnost **`Auto (HTML scraping + RSS fallback)`** – program sám vybere nejspolehlivější způsob stažení.
- **Prepísať existujúce epizódy:**
  - *Nezaškrtnuto (doporučeno):* Již stažené epizody se přeskočí, stáhnou se jen nové nebo chybějící.
  - *Zaškrtnuto:* Všechny epizody se stáhnou znovu a přepíší staré soubory.
- **Ponechať episodes.txt a log:** Ve výchozím stavu vypnuto (po bezchybném stažení zůstanou jen audio soubory; při chybě se log uchová automaticky). Zaškrtni, pokud chceš textový seznam epizod a záznam vždy zachovat.
- **Uložiť debug HTML:** Nech vypnuté (slouží jen pro hledání chyb).

### Krok 5: Spusť stahování
1. Klikni na modré tlačítko **▶ Stiahnuť epizódy**.
2. Ve spodní části okna uvidíš průběh stahování, postup na liště i počítadla (**Stiahnuté**, **Preskočené**, **Zlyhané**).
3. Po dokončení se zobrazí okno se souhrnem.
4. Kliknutím na tlačítko **Otvoriť** (vedle cílové složky) se ti rovnou otevře složka se staženými soubory.

---

## 3. Co najdeš ve stažené složce?

Epizody jsou automaticky pojmenované a seřazené od nejstarší po nejnovější:
- `nazev-podcastu_001_prvni-epizoda.mp3`
- `nazev-podcastu_002_druha-epizoda.mp3`
- ...

Díky číslování `001`, `002`, `003` si je každý přehrávač seřadí ve správném pořadí.

---

## 4. Časté dotazy a řešení problémů

- **Chci stahování přerušit a pokračovat později:**  
  Klikni na červené tlačítko **■ Zastaviť** (nebo stiskni klávesu `Esc`). Až program spustíš příště se stejnou adresou a složkou, **již stažené epizody automaticky přeskočí** a naváže tam, kde skončil.
- **Vypadl internet nebo se program zavřel:**  
  Nic se neděje. Nedokončené soubory se při příštím spuštění automaticky vyčistí a stáhnou znovu.
- **Program hlásí málo místa na disku:**  
  Uvolni místo na disku (alespoň 100 MB), potom klikni v okně na **Áno** a stahování bude pokračovat.
- **Nenašly se žádné epizody:**  
  Zkontroluj, zda jsi zkopíroval adresu konkrétního podcastu (obsahuje `/podcasty/nazev-podcastu`), nikoli jen hlavní stránku `skpodcasty.sk`.
