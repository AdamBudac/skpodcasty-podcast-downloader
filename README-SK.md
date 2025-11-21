# skpodcasty.sk podcast downloader

English guide here: [README.md](README.md)

## Popis

Nástroj na sťahovanie podcastov zo skpodcasty.sk. Program vytvorí priečinok s názvom podcastu, stiahne, zoradí a pomenuje všetky dostupné epizódy.

## Funkcie

### Základné
- Automatická detekcia počtu stránok a epizód
- Sťahovanie po častiach (chunk streaming)
- Grafické rozhranie pre jednoduché použitie
- Zachovanie poradia epizód podľa dátumu publikácie
- Podporuje len podcasty zo skpodcasty.sk

### Pokročilé
- 🔄 **Retry mechanizmy** - Automatické opakovanie pri zlyhaní (3 pokusy s exponenciálnym backoff)
- 💾 **Monitoring miesta na disku** - Kontrola pred a po každom stiahnutí + možnosť pozastaviť/pokračovať
- 🛡️ **Ochrana pred neúplnými stiahnutiami** - Temporary files approach s atomic rename operáciami
- ✓ **Pokročilá validácia URL** - Kontrola formátu, domény a existencie stránky
- ♻️ **Hromadné potvrdenie prepísania** - Jednorazové rozhodnutie pre všetky existujúce súbory
- ⏸️ **Možnosť obnovenia** - Pokračovanie v sťahovaní po prerušení

## Požiadavky

- Python 3.12/3.13
- requests 2.31.0 alebo vyššie
- beautifulsoup 4.12.0 alebo vyššie

## Inštalácia

1. Nainštalujte [Python](https://www.python.org/) 3.12/3.13
2. Nainštalujte potrebné balíčky:
```bash
pip install -r requirements.txt
```

## Použitie

1. Spustite skript dvojklikom alebo v konzole:
```bash
python skpodcasty.py
```
2. Do okna vložte URL adresu podcastu zo skpodcasty.sk
   - Príklad: `https://skpodcasty.sk/podcasty/nazov-podcastu`
3. Kliknite na tlačidlo "Download"
4. Program vytvorí priečinok s názvom podcastu a stiahne všetky epizódy do tohto priečinka

## Výstup

Program vytvorí priečinok s názvom podcastu obsahujúci:

- **MP3 súbory** vo formáte: `{nazov-podcastu}_{cislo_epizody}_{id_epizody}.mp3`
- **episodes.txt** - Zoznam všetkých epizód s ich URL adresami (dočasný súbor)
- **downloader.log** - Detailný log celého procesu sťahovania s časovými značkami (dočasný súbor)

**Poznámka:** Po úspešnom dokončení sťahovania sa `episodes.txt` a `downloader.log` automaticky vymažú.

## Kľúčové funkcie v detaile

### 🛡️ Ochrana pred neúplnými stiahnutiami
Program používa "temporary files approach" pre maximálnu spoľahlivosť:
- Súbory sa sťahujú do `.tmp` súborov (napr. `epizoda.mp3.tmp`)
- Po úspešnom dokončení sa vykoná **atomic rename** na finálny názov
- Ak program spadne alebo je prerušený, nekompletné `.tmp` súbory sa automaticky zmažu pri ďalšom spustení
- Finalizované súbory sú vždy **kompletné a funkčné**

### 🔄 Retry mechanizmy
Pri zlyhaní sťahovania (sieťová chyba, timeout, server error) program automaticky zopakuje pokus:
- 3 pokusy celkom
- Exponenciálny backoff: 1s, 2s, 4s medzi pokusmi
- Všetky pokusy sú zaznamenané v logu

### 💾 Monitoring miesta na disku
- Kontrola voľného miesta **pred** každým stiahnutím
- Kontrola voľného miesta **po** každom stiahnutí
- Pri nedostatku miesta (< 100 MB) sa zobrazí dialog:
  - **Yes** - Program znovu skontroluje miesto (pre prípad, že ste uvoľnili priestor)
  - **No** - Program sa bezpečne ukončí
- Po kliknutí na "Yes" sa miesto znovu skontroluje (aj keď používateľ ignoroval upozornenie)

### ✓ Pokročilá validácia URL
Program overuje URL na viacerých úrovniach:
- Kontrola, že URL nie je prázdna
- Kontrola, že URL je z domény `skpodcasty.sk`
- Kontrola, že URL obsahuje názov podcastu (formát: `/podcasty/nazov-podcastu`)
- **HTTP verifikácia** - Overenie, že stránka skutočne existuje (kontrola HTTP status)
- Používateľsky prívetivé chybové hlášky s príkladmi

### ♻️ Hromadné potvrdenie prepísania
Ak program nájde existujúce súbory:
- Zobrazí sa **jeden** dialog s počtom existujúcich súborov
- Používateľ vyberie:
  - **Yes** = Prepísať všetky existujúce súbory
  - **No** = Preskočiť všetky existujúce súbory
- Rozhodnutie platí pre všetky súbory v danom behu

### 🧹 Automatický cleanup
- **Počas behu:** Nekompletné `.tmp` súbory sa automaticky zmažú pri štarte
- **Po dokončení:** `downloader.log` a `episodes.txt` sa automaticky zmažú
- Ostanú len finálne MP3 súbory

## Licencia

Zadarmo
