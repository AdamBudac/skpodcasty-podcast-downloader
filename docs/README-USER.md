# User Guide – SKPodcasty Downloader

> **Guide language:** [Slovenčina](README-USER-SK.md) | [Čeština](README-USER-CZ.md) | **English**  
> **For developers (technical documentation):** [English](../README.md) | [Slovenčina](README-SK.md) | [Čeština](README-CZ.md)

This app lets you **easily download all episodes of your favorite podcast** from **skpodcasty.sk** directly to your computer so you can listen offline (in your car, phone, or MP3 player). No technical experience is required.

![SKPodcasty Downloader](screenshot.png)

---

## 1. Starting the App

1. Open the folder where you saved **`skpodcasty-podcast-downloader.exe`**.
2. **Double-click** `skpodcasty-podcast-downloader.exe`.
3. The **SKPodcasty Downloader** window will open.

> **Note for Windows:** On the first launch, Windows SmartScreen may show *"Windows protected your PC"*. Click **More info** and then **Run anyway**. This happens only because the free app does not have a paid digital certificate.

---

## 2. How to Download a Podcast (Step by Step)

### Step 1: Copy the podcast link
1. Open **[skpodcasty.sk](https://skpodcasty.sk)** in your web browser and go to the podcast you want to download.
2. Click the browser address bar at the top and copy the entire link (for example `https://skpodcasty.sk/podcasty/ekonomia-ludskou-recou`) using **Ctrl + C** or right-click → **Copy**.

### Step 2: Paste the link into the app
1. Click the **Vložiť** (Paste) button next to the *URL podcastu* field (or click inside the box and press **Ctrl + V**).
2. *(Tip: You can also paste any direct podcast RSS feed URL.)*

### Step 3: Choose where to save the files
1. Next to **Cieľový priečinok** (Target folder), click **Vybrať...** (Browse) and pick a folder such as *Music* or *Desktop*.
2. The app automatically creates a subfolder named after the podcast so all episodes stay neatly organized.

### Step 4: Settings (defaults work best)
- **Režim získania** (Fetch mode): Keep **`Auto (HTML scraping + RSS fallback)`** — the app automatically picks the most reliable method.
- **Prepísať existujúce epizódy** (Overwrite existing):
  - *Unchecked (recommended):* Skips episodes you already downloaded and only downloads new or missing ones.
  - *Checked:* Downloads everything again and replaces existing files.
- **Ponechať episodes.txt a log:** Off by default (keeps only audio files after a successful run; if an error occurs, the log is kept automatically). Check this if you always want to keep the episode list and log.
- **Uložiť debug HTML:** Leave unchecked (only used for troubleshooting).

### Step 5: Start downloading
1. Click the blue **▶ Stiahnuť epizódy** button.
2. Watch the progress bar, counters (**Stiahnuté** = Downloaded, **Preskočené** = Skipped, **Zlyhané** = Failed), and live activity log at the bottom.
3. When finished, a summary popup appears.
4. Click **Otvoriť** (Open) next to the folder path to immediately open your downloaded episodes.

---

## 3. What You Will Find in the Folder

Episodes are automatically numbered from oldest to newest:
- `podcast-name_001_first-episode.mp3`
- `podcast-name_002_second-episode.mp3`
- ...

Because of the `001`, `002`, `003` numbering, every media player plays them in the right chronological order.

---

## 4. Frequently Asked Questions

- **Can I stop and continue later?**  
  Yes! Click **■ Zastaviť** (Stop) or press `Esc`. Next time you run the app with the same URL and folder, **already downloaded episodes are automatically skipped** and it picks up right where it left off.
- **What if my internet drops or the app closes?**  
  No problem. Any unfinished files are automatically cleaned up and re-downloaded on the next run.
- **The app says disk space is low:**  
  Free up some space (at least 100 MB), then click **Áno** (Yes) in the dialog to continue.
- **No episodes were found:**  
  Make sure you copied the address of a specific podcast page (it includes `/podcasty/podcast-name`), not just the homepage `skpodcasty.sk`.
