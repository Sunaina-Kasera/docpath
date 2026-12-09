# DocPath

Simple Flask app to help users understand health insurance and government scheme policies (like Ayushman Bharat or CGHS) in plain language. Also using this project to practice testing, Docker, and CI/CD.

> **Note:** DocPath gives general information only. It is not medical advice, and it does not diagnose conditions or suggest medicine doses. Always verify details with a doctor or your official insurer/scheme portal.

## Current features
- Paste policy or scheme text to get a plain-language summary (covered, excluded, claim steps)
- Saves past policy checks in SQLite (`docpath.db`)
- Runs in `mock` AI mode by default so no API key is needed

## Run locally

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Run tests

```powershell
pytest
```
