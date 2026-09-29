# FoxScan · Distance Verification

Verifies the travel distances Site Engineers claim on their monthly reimbursement
sheets against real Google Maps routes, and flags over-claims for review.

## How it works
1. Reads every From to To leg from each engineer's Excel sheet (.xlsx / .xls)
2. Cleans the messy address with Gemini (keeps each sheet's own city)
3. Locates it with Google Geocoding, sharpened by the Places API for informal addresses
4. Measures the real two-wheeler route with the Google Routes API
5. Compares to the claimed distance and flags over-claims beyond a set threshold
6. Writes a clean per-engineer report plus a master "top offenders" summary

Every distance comes from Google. AI is used only to clean address text, never to
estimate distance. Uncertain locations are flagged for human review, never auto-blamed.

## Run (Streamlit)
```
pip install -r requirements.txt
streamlit run app.py
```
Configuration and API keys live in `.env` (never committed). See `foxscan/config.py`.

## Structure
- `foxscan/` core: excel_reader, address, gemini, geocode, routing, analyze, excel_writer, usage
- `app.py` Streamlit drag-and-drop UI
- `run_cli.py` command-line runner
