# Encrypted Auction Engine

Sealed-bid auction sandbox with **privacy** and **AI risk**. Includes Vickrey (single-winner) and k-unit (uniform price) modes, a Streamlit UI, and a FastAPI backend.

---

## Key Features
- **Simple bid panel** (Bidder ID, Bid) with auto-features; optional **Advanced** sliders (toggle).
- **AI risk preview** (monotone XGBoost + isotonic calibration).
- **Sticky Active Auction** (no mismatch between create/submit/close).
- **Bulk CSV** uploads (`bidder_id,bid`).
- **Presets & Tournament** generators.
- **One-click PDF** case file export.
- **Commitments** per bid (SHA-256 hex shown in Live Bids).
- **API docs** at `/docs`.

---

## Architecture
- **UI**: Streamlit (`ui/app_streamlit.py`) → calls API & Risk services.
- **API**: FastAPI (`api/main.py`) → auctions, bids, closing, transcript.
- **Risk**: model service (`risk`) → returns `risk ∈ [0,1]` and `adjusted_bid`.
- **Storage**: JSON files under `auction_data/` (auctions, bids, transcripts).

---

## Quick Start (Docker)
```bash
cd auction/infra
docker compose up --build