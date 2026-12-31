# DroneGuard AI: Drone Security Analyst Agent

A prototype that turns drone observations into a searchable log, rule-based security alerts and plain-language answers for a property owner.

> **Simulation only.** Frames are written text descriptions and telemetry is made up. No camera or drone is connected, and no computer vision runs.

## 1. Project Overview

DroneGuard stores each simulated frame, links related observations over time, raises explainable alerts and presents the evidence in a Streamlit dashboard. A Groq-hosted LLM can optionally summarise records and answer questions about them.

## 2. Problem Statement

A drone monitoring a property produces more footage than an owner can review. The owner needs to know what was seen, what needs attention and which frames support that conclusion. This prototype explores that workflow using simulated inputs.

## 3. Key Features

- **Simulated ingestion:** frame descriptions with timestamp, location, battery and altitude, loaded from JSON or typed into the dashboard.
- **Object and activity extraction:** keyword matching for trucks, cars, people, some colours and activities.
- **SQLite index:** frame-by-frame storage, searchable by object, colour, location and time.
- **Context tracking:** groups observations of the same object type, colour and location within a 5-minute gap.
- **Security alerts:** deterministic rules, each with severity, time, supporting frame IDs and a recommended action.
- **Summary and Q&A:** Groq when configured, otherwise a local template and keyword lookup. The page shows which one answered.
- **Dashboard:** overview, observation search, data entry, alerts with evidence, questions and data-source notes.

### Alert rules

| Alert | Condition | Severity |
|---|---|---|
| Loitering | Person seen at `main_gate` across at least 5 minutes, with gaps of 5 minutes or less | High from 22:00 to 05:00, otherwise Medium |
| Repeat vehicle | Same colour and vehicle type described as entering 2 or more times in a calendar day | Medium |
| Low battery | Battery below 20%; shows the lowest reading of the low period | High |

The rules alone decide alerts. The LLM never creates or changes them.

## 4. System Architecture

```mermaid
flowchart LR
    A[Simulated frames and telemetry] --> B[Keyword analyser]
    B --> C[(SQLite)]
    C --> D[Context tracker]
    D --> E[Rule engine]
    C -->|battery readings| E
    E -->|alerts| C
    C --> F[Streamlit dashboard]
    C -->|relevant records| G[Summary and Q&A]
    G -->|optional| H[Groq API]
    G --> F
```

Groq replies are rejected if they cite frame numbers or clock times absent from the supplied records, and the app then falls back to local answers.

## 5. Technology Stack

| Tool | Use |
|---|---|
| Python | Application logic |
| SQLite | Frame, object and alert storage |
| Streamlit, Altair, Pandas | Dashboard, battery chart and tables |
| Groq Python SDK | Optional LLM summary and Q&A |
| python-dotenv | Loads local settings from `.env` |
| pytest | Automated tests |

## 6. Project Structure

```text
droneguard/
├── app.py               # Streamlit dashboard
├── demo.py              # Index and search demo
├── demo_alerts.py       # Frame-by-frame alert demo
├── check_groq.py        # Manual check with real Groq calls
├── requirements.txt
├── .streamlit/config.toml
├── data/frames.json     # Six simulated frames
├── droneguard/
│   ├── analyser.py      # Object and activity extraction
│   ├── store.py         # SQLite index and search
│   ├── tracker.py       # Context across frames
│   ├── rules.py         # Alert engine
│   └── agent.py         # Summary and Q&A
└── tests/
```

## 7. Installation and Setup (Windows PowerShell)

You need Python 3 (developed with 3.12). From the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run this first. It applies only to the current window:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

## 8. Groq API Configuration (optional)

Create a key at [console.groq.com/keys](https://console.groq.com/keys). Then create `.env` in the project folder:

```powershell
if (-not (Test-Path .env)) { notepad .env }
```

Add your own key:

```text
GROQ_API_KEY=your_groq_api_key_here
```

- Add `.env` to `.gitignore`, and never commit or share it.
- The app uses `openai/gpt-oss-120b`, or `openai/gpt-oss-20b` if the first is unavailable. Set `GROQ_MODEL` to override this.
- When you request a summary or answer, the relevant records are sent to Groq.

## 9. Running the Application

```powershell
streamlit run app.py
```

Open `http://localhost:8501`. The app creates `droneguard.db` and loads the sample frames when the database is empty.

Optional demos:

```powershell
python demo.py
python demo_alerts.py
python check_groq.py
```

`check_groq.py` makes real API calls. It reads `.env` only if the script calls `load_dotenv()`; otherwise set `$env:GROQ_API_KEY` in the terminal first.

## 10. Running Tests

```powershell
python -m pytest -v
```

The tests cover indexing and search, alert thresholds, midnight transitions, duplicate prevention, the dashboard, and Groq fallback and grounding checks. Groq calls are mocked, so no API key is needed.

## 11. Example Security Scenarios

These use the sample data. Run them in order, starting with a fresh database.

| Step | Expected result |
|---|---|
| Open the dashboard | High loitering alert (frames 4, 5, 6) and high low-battery alert (frame 6, 18%) |
| **Add Observation:** submit the prefilled truck entry | Medium repeat-vehicle alert (frames 1, 7) |
| Add an observation at `2026-01-16 00:20` with battery `15` | Low-battery alert updates to 15% (frames 6, 8) without duplicating |
| Ask "What vehicles were observed?" | An answer listing supporting frame IDs |

## 12. Limitations and Assumptions

- Inputs are simulated; there is no video processing, live telemetry or drone control.
- Keyword extraction has a small vocabulary. Any clause containing "no" or "without" is skipped.
- Matching attributes never confirm identity. Different people or similar vehicles may be grouped.
- Vehicles without a recognised colour are not counted as repeat visits.
- Timestamps are assumed to be local site time.
- Grounding checks cannot prove every LLM statement is true or fully prevent prompt injection.
- Alert rules reprocess all stored frames, which suits a prototype rather than a large deployment.
- There is no user authentication, and alerts are shown only in the app.

## 13. Future Improvements

- Generate frame descriptions from images with a vision model, and evaluate it on labelled examples.
- Improve extraction and compare it with the keyword baseline.
- Process new frames incrementally and use a server database for multiple drones or sites.
- Add authentication, notifications and alert acknowledgement.
- Make sites, zones and alert thresholds configurable in the interface.
