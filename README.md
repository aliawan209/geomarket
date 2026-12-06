# 📍 GeoMarket

**Intelligent Location & Marketing Analytics for Islamabad and Rawalpindi, Pakistan**

GeoMarket helps entrepreneurs decide *where* to open a business and *how* to market it. It combines real
OpenStreetMap data, spatial analytics and marketing frameworks (STP, differentiation, 7Ps) in one web app.

> ⚠️ **Responsible use:** the Opportunity Score is an illustrative, explainable index, not a validated
> prediction of sales or success. OpenStreetMap coverage in Pakistan is incomplete. Absence of competitors does
> **not** prove customer demand. The app never invents population, income, revenue or demand figures.

---

## How to use it (for everyone)

1. Open **https://geomarket-pk.streamlit.app** or the GeoMarket phone app.
2. **Find a Location** (the first screen): tap the business you want to open, then the city.
3. Read your answer: the best area, the **top 3 places** with simple reasons
   (✅ good, ⚠️ watch out), and a map (🔴 competitors, 🔵 places that bring customers).
4. Tap **Download report (PDF)** to keep or share it, or **Ask for advice** to ask a question.

Ratings: **Great spot** (70+), **Good spot** (55-70), **Think twice** (40-55), **Not recommended** (below 40).
On a phone, tap **»** at the top left to open the menu. Detailed analysis lives under **Expert tools**.

## What the app does

| Page | What you can do |
|---|---|
| **Home** | Overview of the product and how to use it |
| **Dashboard** | Rank all 12 research areas for your chosen business; map, KPIs, scatter of competition vs. demand |
| **Map Explorer** | Interactive map of cafés, restaurants, shops, universities, offices, malls…; filter, search, click markers for details, click the map to analyse any point |
| **Location Analysis** | Business environment, competitor intelligence (count, density, spacing, clustering, gap map, complementary businesses), Opportunity Score with adjustable weights |
| **Compare Locations** | Radar, bar and mix charts comparing two or more areas |
| **Marketing Advisor** | Ask questions in plain English; generate a 7-section marketing report |
| **Reports** | Download a professional PDF (map, competitors, score, recommendations, sources, limitations) |
| **Data & Methodology** | Sources, retrieval times, data quality, all scoring assumptions |

**Research areas:** F-6, F-7, F-10, Blue Area, G-9, H-12, Bahria Enclave (Islamabad); Saddar, Bahria Town,
DHA Phase II, Commercial Market, Satellite Town (Rawalpindi). You can add **any other location** by searching
its name, typing coordinates, or clicking on the map.

**Business types:** Café, Restaurant, Clothing store, Grocery store, Beauty salon, Pharmacy, Fitness centre, Bookshop.

---

## How the data works (in simple terms)

The app gets real business locations from **OpenStreetMap** (a free, Wikipedia-style world map) through the
**Overpass API**. It never relies on a single source. It tries these in order:

1. **Saved copy** from the last 7 days (fast)
2. **Live download**: four different Overpass servers are tried in turn
3. **Older saved copy**, or a **bundled snapshot** you created with `prefetch_data.py`
4. **Demo data**: randomly simulated places, clearly labelled *"Simulated (demo data)"* on every page and in every PDF

Cleaning steps: invalid coordinates removed → points outside the radius removed → missing names filled as
"Unnamed …" → duplicates removed (same OSM id, or same name and category within 30 m) → distances calculated.

---

## The Opportunity Score (0–100)

| Factor | Default weight | Measured by |
|---|---|---|
| Customer-generating places | 30% | Offices, malls, banks, hotels, parks… weighted by relevance to your business |
| Competition & market gaps | 25% | Competitors relative to the demand signals above |
| Commercial accessibility | 20% | Transit stops, parking, fuel stations |
| Relevant institutions | 15% | Universities, schools, hospitals (relevance differs per business) |
| Other market indicators | 10% | Overall commercial activity and complementary businesses |

Each factor is converted to 0–100 with a diminishing-returns curve `100 × (1 − e^(−x/k))`, then combined using
the weights. You can change the weights with sliders on the *Location Analysis → Opportunity score* tab. All
relevance weights live in `src/config.py` and can be edited.

If **no** competitors are mapped, the competition factor is capped at 80 (when demand signals exist) or 40 (when
they don't), so empty areas are never automatically treated as perfect opportunities.

---

## The Marketing Advisor

* **Without an API key (default, free):** a rule-based engine reads the app's computed numbers and applies
  marketing frameworks. Every statement is traceable to the data. Nothing is invented.
* **With an API key (optional):** the same numbers are sent to an AI model (Anthropic Claude, OpenAI or Google
  Gemini), which is instructed to use **only** that data. If the AI call fails, the app automatically falls back to
  the rule-based engine and says so.

---

## Run it on your computer (step by step)

You need **Python 3.11 or newer**: download it from <https://www.python.org/downloads/>.
On Windows, tick **"Add Python to PATH"** during installation.

1. **Unzip** the project folder, e.g. to `Documents\geomarket_ai`.
2. **Open a terminal in that folder.**
   *Windows:* open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
   *Mac:* right-click the folder → *New Terminal at Folder*.
3. **Create a private Python environment** (keeps this project's libraries separate):
   ```bash
   python -m venv .venv
   ```
   Activate it. On Windows: `.venv\Scripts\activate`. On Mac/Linux: `source .venv/bin/activate`
4. **Install the libraries:**
   ```bash
   pip install -r requirements.txt
   ```
5. **Start the app:**
   ```bash
   streamlit run app.py
   ```
   Your browser opens at <http://localhost:8501>. The first load of the Dashboard downloads data for 12 areas
   and may take 1–2 minutes; after that it is fast.

To stop the app press `Ctrl + C` in the terminal.

### Optional: turn on the AI model

1. Copy `.env.example` and rename the copy to `.env`.
2. Paste **one** API key, e.g. `ANTHROPIC_API_KEY=sk-ant-...`
   (Get keys from console.anthropic.com, platform.openai.com, or aistudio.google.com; Gemini has a free tier.)
3. Restart the app. The sidebar will show the advisor engine name.

Your `.env` file is listed in `.gitignore`, so it is never uploaded to GitHub.

### Optional: bundle a real-data snapshot

While online, run:
```bash
python prefetch_data.py            # 1000 m radius for all 12 areas
python prefetch_data.py 500 1000 1500
```
This saves real OpenStreetMap data into `data/snapshot/`. Commit that folder to GitHub, and the deployed app will
show real data even if every Overpass server is temporarily down.

---

## Deploy free on Streamlit Community Cloud

1. **Create a GitHub account** at <https://github.com> (free).
2. **Create a new repository** (e.g. `geomarket`), set it to *Public*.
3. **Upload the project:** on the repository page click *Add file → Upload files*, drag in **all** files and folders
   from the project (including the `.streamlit`, `src`, `data`, `tests` folders), then click *Commit changes*.
   Do **not** upload a `.env` file.
   *(Or, if you know Git: `git init`, `git add .`, `git commit -m "GeoMarket"`, `git push`.)*
4. Go to <https://share.streamlit.io>, sign in with GitHub, click **Create app → Deploy a public app from GitHub**.
5. Choose your repository, branch `main`, main file `app.py`. Under *Advanced settings*, choose Python **3.12**.
6. *(Optional AI)* In *Advanced settings → Secrets*, paste one key, for example:
   ```toml
   ANTHROPIC_API_KEY = "sk-ant-..."
   ```
7. Click **Deploy**. After a few minutes you get a public link like `https://geomarket.streamlit.app`.

The app is only deployed once Streamlit shows it running at your link. To update it, upload changed files to
GitHub; Streamlit redeploys automatically.

---

## 📱 Android app (APK)

The `android/` folder contains a small Android app that opens your deployed GeoMarket website
full-screen, with its own icon. It supports PDF/CSV downloads (saved to *Downloads*), the phone's back
button, and an offline screen with a *Try again* button. It needs internet, because the analysis runs
on the Streamlit server.

**How the APK is built (no software needed on your computer):**
GitHub builds it automatically with the workflow in `.github/workflows/build-apk.yml`. Every time
something in `android/` changes, GitHub builds a new APK in about 5 minutes and publishes it under
**Releases → Latest** on your repository page. You can also start a build by hand: *Actions → Build Android
APK → Run workflow*.

**Set the app's link (once your Streamlit app is deployed):**
1. On GitHub, open `android/app-config.properties` and click the ✏️ pencil icon.
2. Change the last line to your link, e.g. `APP_URL=https://geomarket.streamlit.app`
3. Click *Commit changes*. GitHub rebuilds the APK with the link built in.

If you skip this, the app asks for the link the first time it opens and remembers it.

**Install on your phone:** open the repository's *Releases* page on your phone, download the `.apk`,
open it, and allow *Install unknown apps* when Android asks. New versions install over old ones
(the same signing key is used each time). Publishing on the Google Play Store would need a private
signing key and a Play developer account. That isn't required for sharing the APK directly.

---

## Project structure

```
geomarket_ai/
├── app.py                  # Main application: pages, navigation, user interface
├── prefetch_data.py        # Saves a real-data snapshot for offline/deployment use
├── android/                # Android app (APK) project - built automatically by GitHub
├── .github/workflows/      # build-apk.yml: GitHub's automatic APK build
├── requirements.txt        # Python libraries
├── .env.example            # Template for local API keys
├── .streamlit/
│   ├── config.toml         # Theme and server settings
│   └── secrets.toml.example
├── src/
│   ├── config.py           # Areas, categories, OSM tags, weights, settings  ← edit assumptions here
│   ├── data_retrieval.py   # OpenStreetMap / Overpass + Nominatim, caching, fallbacks
│   ├── demo_data.py        # Clearly labelled simulated data
│   ├── data_cleaning.py    # Validation, de-duplication, missing values
│   ├── spatial.py          # Distances, nearest neighbours, clustering, gap grid
│   ├── competitors.py      # Competitor intelligence
│   ├── scoring.py          # Opportunity Score methodology
│   ├── analysis.py         # Runs the full pipeline for one location
│   ├── ai_advisor.py       # Rule-based + optional LLM marketing advisor
│   ├── charts.py           # Plotly charts
│   ├── maps.py             # Folium maps
│   ├── report.py           # PDF generation
│   └── ui.py               # Styling and reusable interface components
├── data/
│   ├── cache/              # Automatic download cache (not committed)
│   └── snapshot/           # Optional bundled real data (commit this)
└── tests/test_core.py      # Automated tests
```

## Running the tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```
The tests cover data parsing, cleaning, duplicates, coordinate validation, mirror-server rotation, API failures,
caching, snapshots, scoring, competitor metrics, the advisor (with and without AI, including AI failure), and PDF
generation.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Demonstration data" banner | OpenStreetMap is unreachable right now. The app retries every 15 minutes; or run `prefetch_data.py` while online and commit `data/snapshot/`. |
| Dashboard slow the first time | Normal: 12 areas are downloaded once, then cached. |
| `pip` not recognised | Reinstall Python with "Add Python to PATH" ticked, or use `python -m pip ...`. |
| AI answers fail | Check the key and model name; the app falls back to the rule-based engine automatically. |
| Location search finds nothing | Try another spelling, or enter coordinates (right-click a spot in Google Maps to copy them). |

## Data sources & attribution

* Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Open Database License (ODbL)
* Base maps: OpenStreetMap and CARTO
* Geocoding: Nominatim (OpenStreetMap)
* Pakistan Bureau of Statistics census data is published mainly at district/tehsil level, too coarse for
  sector-level analysis, so it is deliberately not used or estimated.

## Limitations

* OpenStreetMap is volunteer-mapped; many Pakistani businesses are missing or have no name/hours.
* Area centre points are approximate, not official boundaries.
* Rent, footfall, visibility, household income, competitor quality and regulations (CDA/RDA/cantonment) are not
  measured.
* Relevance weights are analyst assumptions based on general retail-marketing logic.
* Always validate a shortlist with site visits, footfall counts, and conversations with customers and property agents.
