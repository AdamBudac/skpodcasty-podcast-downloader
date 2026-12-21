# Návod na použitie – SKPodcasty Downloader

> **Jazyk návodu:** **Slovenčina** | [Čeština](README-USER-CZ.md) | [English](README-USER.md)  
> **Pre vývojárov (technická dokumentácia):** [Slovenčina](README-SK.md) | [Čeština](README-CZ.md) | [English](../README.md)

Tento program ti umožní **jednoducho stiahnuť všetky epizódy tvojho obľúbeného podcastu** z webu **skpodcasty.sk** priamo do počítača (napr. na počúvanie bez internetu v aute, mobile alebo MP3 prehrávači). Nepotrebuješ žiadne technické znalosti.

![SKPodcasty Downloader](screenshot.png)

---

## 1. Spustenie programu

1. Otvor priečinok, kde máš uložený súbor **`skpodcasty-podcast-downloader.exe`**.
2. **Dvakrát klikni** na `skpodcasty-podcast-downloader.exe`.
3. Otvorí sa prehľadné okno programu **SKPodcasty Downloader**.

> **Poznámka pre Windows:** Ak sa pri prvom spustení zobrazí modré okno *„Windows ochránil váš počítač“* (SmartScreen), klikni na **Ďalšie informácie** a potom na **Napriek tomu spustiť**. Program je bezpečný – len nemá platený digitálny podpis.

---

## 2. Ako stiahnuť podcast (krok za krokom)

### Krok 1: Skopíruj adresu podcastu
1. Otvor si v prehliadači stránku **[skpodcasty.sk](https://skpodcasty.sk)** a nájdi podcast, ktorý chceš stiahnuť.
2. Klikni hore na adresný riadok prehliadača a skopíruj celý odkaz (napríklad `https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou`) pomocou **Ctrl + C** alebo pravým tlačidlom myši → **Kopírovať**.

### Krok 2: Vlož adresu do programu
1. V okne programu klikni na tlačidlo **Vložiť** hneď vedľa poľa *URL podcastu* (alebo klikni do poľa a stlač **Ctrl + V**).
2. *(Tip: Program podporuje aj priame RSS odkazy podcastov, ak nejaký máš.)*

### Krok 3: Vyber, kam sa epizódy uložia
1. Pri položke **Cieľový priečinok** klikni na tlačidlo **Vybrať...** a vyber priečinok (napr. *Hudba* alebo *Plocha*).
2. Program vo vnútri automaticky vytvorí nový podpriečinok s názvom podcastu, aby boli všetky diely pekne pokope.

### Krok 4: Nastavenia (môžeš nechať tak, ako sú)
- **Režim získania:** Nechaj predvolenú možnosť **`Auto (HTML scraping + RSS fallback)`** – program sám vyberie najspoľahlivejší spôsob stiahnutia.
- **Prepísať existujúce epizódy:**
  - *Nezaškrtnuté (odporúčané):* Už stiahnuté epizódy sa preskočia, stiahnu sa len nové alebo chýbajúce.
  - *Zaškrtnuté:* Všetky epizódy sa stiahnu znova a prepíšu staré súbory.
- **Ponechať episodes.txt a log:** Predvolene vypnuté (po bezchybnom stiahnutí zostanú len audio súbory; pri chybe sa log uchová automaticky). Zaškrtni, ak chceš textový zoznam epizód a záznam vždy zachovať.
- **Uložiť debug HTML:** Nechaj vypnuté (slúži len na hľadanie chýb).

### Krok 5: Spusti sťahovanie
1. Klikni na modré tlačidlo **▶ Stiahnuť epizódy**.
2. V spodnej časti okna uvidíš priebeh sťahovania, postup na lište aj počítadlá (**Stiahnuté**, **Preskočené**, **Zlyhané**).
3. Po dokončení sa zobrazí okno so súhrnom.
4. Kliknutím na tlačidlo **Otvoriť** (vedľa cieľového priečinka) sa ti rovno otvorí priečinok so stiahnutými súbormi.

---

## 3. Čo nájdeš v stiahnutom priečinku?

Epizódy sú automaticky pomenované a zoradené od najstaršej po najnovšiu:
- `nazov-podcastu_001_prva-epizoda.mp3`
- `nazov-podcastu_002_druha-epizoda.mp3`
- ...

Vďaka číslovaniu `001`, `002`, `003` si ich každý prehrávač zoradí v správnom poradí.

---

## 4. Časté otázky a riešenie problémov

- **Chcem sťahovanie prerušiť a pokračovať neskôr:**  
  Klikni na červené tlačidlo **■ Zastaviť** (alebo stlač kláves `Esc`). Keď program spustíš nabudúce s rovnakou adresou a priečinkom, **už stiahnuté epizódy automaticky preskočí** a bude pokračovať tam, kde skončil.
- **Vypadol internet alebo program sa zavrel:**  
  Nič sa nedeje. Nedokončené súbory sa pri ďalšom spustení automaticky vyčistia a stiahnu nanovo.
- **Program hlási málo miesta na disku:**  
  Uvoľni miesto na disku (aspoň 100 MB), potom klikni v okne na **Áno** a sťahovanie bude pokračovať.
- **Nenašli sa žiadne epizódy:**  
  Skontroluj, či si skopíroval adresu konkrétneho podcastu (obsahuje `/podcasty/nazov-podcastu`), nie len hlavnú stránku `skpodcasty.sk`.
