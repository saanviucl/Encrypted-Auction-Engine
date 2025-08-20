from __future__ import annotations
import json, time
from pathlib import Path
from typing import List, Tuple
import requests
from fastapi import FastAPI, HTTPException
from .config import settings
from .models import (
    AuctionCreate, AuctionInfo, SubmitBid, SubmitBidPrepared, CloseRequest, CloseResult, FeatureVector, PublicKey
)
from .store import Auction, Bid, Result, create_auction, get_auction, add_bid, list_bids, store_result, get_result, TRANSCRIPTS_DIR
from .mechanisms import vickrey_winner, k_unit_uniform
from .privacy import get_public_key, make_commitment

app = FastAPI(title="Encrypted Auction API", version="2.0.0")

DATA = Path(settings.DATA_DIR)
TRANSCRIPTS = TRANSCRIPTS_DIR

@app.get("/health")
def health():
    return {"ok": True, "pro_mode": settings.PRO_MODE}

@app.get("/pubkey", response_model=PublicKey)
def pubkey():
    return get_public_key()

@app.post("/auction", response_model=AuctionInfo)
def create(a: AuctionCreate):
    if get_auction(a.auction_id) is not None:
        raise HTTPException(400, "auction_id already exists")
    au = create_auction(Auction(auction_id=a.auction_id, mechanism=a.mechanism, k=a.k, alpha=a.alpha, status="open"))
    return AuctionInfo(**au.__dict__)

@app.get("/auction/{auction_id}", response_model=AuctionInfo)
def get_auction_info(auction_id: str):
    a = get_auction(auction_id)
    if not a:
        raise HTTPException(404, "auction not found")
    return AuctionInfo(**a.__dict__)

@app.post("/submit_bid_auto")
def submit_auto(b: SubmitBid):
    a = get_auction(b.auction_id)
    if not a or a.status != "open":
        raise HTTPException(400, "auction not created or closed")
    # call risk model
    try:
        r = requests.post(f"{settings.RISK_URL}/predict", json={"bid": b.bid, "alpha": a.alpha, "features": b.features.dict()}, timeout=5)
        r.raise_for_status()
        risk = r.json().get("risk", 0.0)
        adjusted = r.json().get("adjusted_bid", b.bid)
    except Exception as e:
        # fallback: no risk
        risk, adjusted = 0.0, b.bid
    commit = make_commitment(b.auction_id, b.bidder_id, b.bid)
    add_bid(Bid(auction_id=b.auction_id, bidder_id=b.bidder_id, bid=b.bid, features=b.features.dict(), submitted_ts=time.time(), commitment=commit))
    return {"ok": True, "commitment": commit, "risk": risk, "adjusted": adjusted}

@app.get("/bids/{auction_id}")
def bids(auction_id: str):
    return [b.__dict__ for b in list_bids(auction_id)]

def _close_local(aid: str, mechanism: str, k: int, alpha: float):
    bids = list_bids(aid)
    if not bids:
        raise HTTPException(400, "no bids in auction")
    # recompute adjusted via risk service deterministically
    adjusted: List[Tuple[str, float]] = []
    for b in bids:
        try:
            r = requests.post(f"{settings.RISK_URL}/predict", json={"bid": b.bid, "alpha": alpha, "features": b.features}, timeout=5)
            r.raise_for_status()
            adj = r.json().get("adjusted_bid", b.bid)
        except Exception:
            adj = b.bid
        adjusted.append((b.bidder_id, float(adj)))
    if mechanism == "vickrey":
        winners, price = vickrey_winner(adjusted)
    else:
        winners, price = k_unit_uniform(adjusted, k)
    return winners, price, adjusted

@app.post("/close", response_model=CloseResult)
def close(req: CloseRequest):
    a = get_auction(req.auction_id)
    if not a:
        raise HTTPException(404, "auction not found")
    if a.status != "open":
        raise HTTPException(400, "auction already closed")
    # Pro mode TEE optional: attempt auditor, else fallback local
    winners, price, adjusted = _close_local(a.auction_id, a.mechanism, a.k, a.alpha)
    # mark closed
    a.status = "closed"
    from .store import _AUCTIONS; _AUCTIONS[a.auction_id] = a  # quick update + persist
    store_result(Result(auction_id=a.auction_id, winner_ids=winners, clearing_price=price, created_ts=time.time(), extra={"pro_mode": settings.PRO_MODE}))
    transcript = {
        "auction": a.__dict__,
        "winners": winners,
        "clearing_price": price,
        "mechanism": a.mechanism,
        "alpha": a.alpha,
        "pro_mode": settings.PRO_MODE,
        "revealed": [{"bidder_id": b, "adjusted": v} for b, v in sorted(adjusted, key=lambda x: x[1], reverse=True)[: min(10, len(adjusted))]]
    }
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    tpath = TRANSCRIPTS / f"{a.auction_id}.json"
    tpath.write_text(json.dumps(transcript, indent=2))
    return CloseResult(auction_id=a.auction_id, winner_ids=winners, clearing_price=price, transcript_path=str(tpath), pro_mode=settings.PRO_MODE)

@app.get("/transcript/{auction_id}")
def get_transcript(auction_id: str):
    path = TRANSCRIPTS / f"{auction_id}.json"
    if not path.exists():
        raise HTTPException(404, "transcript not found")
    return json.loads(path.read_text())