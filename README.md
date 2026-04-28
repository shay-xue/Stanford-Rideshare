# StanfordRides

A Streamlit web app for coordinating rideshares among the Stanford GSB community. Upload a WhatsApp group chat export, search for rides that match your schedule, and post your own travel plans — all in one place.

---

## Prerequisites

- Python 3.11 or higher
- An [OpenAI API key](https://platform.openai.com/api-keys) (used for extracting ride details from chat messages)

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/shay-xue/Stanford-Rideshare.git
cd Stanford-Rideshare
```

### 2. Create a virtual environment

```bash
python3 -m venv ridevenv
source ridevenv/bin/activate      # macOS / Linux
# ridevenv\Scripts\activate       # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
pip install openai==2.32.0 python-dotenv==1.2.2
```

> `openai` and `python-dotenv` are used by the LLM extraction layer and are not included in `requirements.txt`. Install them separately as shown above.

### 4. Add your OpenAI API key

Create a file named `.env` in the project root:

```bash
touch .env
```

Open it in any text editor and add:

```
OPENAI_API_KEY=sk-...your-key-here...
```

The app reads this key automatically on startup. The `.env` file is gitignored and will never be committed.

### 5. Create the data directory

The SQLite database is stored in `data/` which is gitignored. Create it manually:

```bash
mkdir -p data
```

The database file (`data/rides.db`) is created automatically the first time the app runs.

---

## Running the app

From the project root (with the virtual environment active):

```bash
streamlit run ui/app.py
```

Streamlit will print a local URL (typically `http://localhost:8501`). Open it in your browser.

> Always run from the **project root**, not from inside the `ui/` folder. The app resolves module paths relative to the root.

---

## How to use

### Uploading a WhatsApp chat export

1. In WhatsApp, open the rideshare group chat.
2. Tap the group name → **Export Chat** → **Without Media**.
3. Save the resulting `.txt` file to your computer.
4. On the app's home page, click **Upload WhatsApp Chat Export** and select the file.
5. The app sends the messages to OpenAI (`gpt-4o-mini`) in batches, extracts structured ride data (direction, departure time, pickup zone, destination), and stores everything in the local database.

Each upload clears previous WhatsApp-sourced entries and replaces them with the new file, so you always have a fresh snapshot. Manually added rides are never overwritten.

### Searching for a ride

Fill in the search form on the home page:

| Field | Description |
|---|---|
| Direction | Whether you are going **to SFO**, **from SFO**, **outbound** (leaving the Stanford area), or **inbound** (returning) |
| Pickup zone | Your nearest zone (e.g. GSB / Schwab, Palo Alto, Mountain View) |
| Date | The date you want to travel |
| Time | Your desired departure time |

Hit **Search** to see the top matching rides ranked by direction, zone proximity, and time closeness. Results within 90 minutes of your requested time are shown; anything further out is filtered.

### Adding your own plans

Click **Add My Plans** on the home page to post your own travel details:

- **One Way** — enter From zone, To zone, date, and time.
- **Round Trip** — enter two separate legs, each with their own From, To, date, and time.

Zone fields accept free-form text. Common typos (e.g. "SFI" → "SFO", "Stanfrod" → "Stanford Main Campus") are silently corrected before saving.

---

## Project structure

```
Stanford-Rideshare/
├── ui/
│   ├── app.py              # Home page (upload, search form, recent activity, add plans)
│   └── pages/
│       └── results.py      # Search results page with ranked ride cards
├── ingestion/
│   ├── parser.py           # Parses WhatsApp .txt export into raw messages
│   ├── llm_extractor.py    # Sends messages to OpenAI, returns structured JSON
│   ├── location_resolver.py# LLM-based zone typo correction
│   └── system_prompt.txt   # Prompt engineering for ride extraction
├── ranking/
│   └── ranker.py           # Scores rides by direction, zone proximity, and time
├── db/
│   └── database.py         # SQLite helpers (init, insert, query, clear)
├── config.py               # Zone list, zone adjacency graph, custom zone helpers
├── data/
│   └── rides.db            # SQLite database (gitignored, auto-created)
├── requirements.txt        # Core Python dependencies
└── .env                    # Your OpenAI API key (gitignored, you create this)
```

### Pickup zones

The app starts with a fixed set of zones for matching and ranking:

- Stanford Main Campus
- GSB / Schwab
- EVGR / East Campus
- Palo Alto
- Menlo Park
- Mountain View
- Redwood City
- SFO / Airport

If you type a location that does not match any of these, the app will create a custom zone entry and add it to `custom_zones.json` automatically.

---

## Troubleshooting

**App shows stale data after I edited a Python file**
Clear the bytecode cache and restart Streamlit:
```bash
find . -name "__pycache__" -type d | xargs rm -rf
streamlit run ui/app.py
```

**`ModuleNotFoundError` for `openai` or `dotenv`**
Make sure you activated the virtual environment before running the app:
```bash
source ridevenv/bin/activate
```

**OpenAI API errors / no rides extracted**
Verify your `.env` file exists in the project root and contains a valid `OPENAI_API_KEY`. The key must have access to `gpt-4o-mini`.

**`data/` directory not found error on first run**
```bash
mkdir -p data
```

---

## Notes

- The app uses `gpt-4o-mini` for extraction and zone resolution. Each upload of a typical group chat (< 200 messages) costs a few cents at current OpenAI pricing.
- The recent activity panel shows rides from the last 3 days relative to the most recent entry in the database.
- The search ranker uses a 90-minute window: rides more than 90 minutes from your requested time are excluded from results.
