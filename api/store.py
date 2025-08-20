from __future__ import annotations
import json, os, time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional
from .config import settings

DATA = Path(settings.DATA_DIR)
BIDS_DIR = DATA / "bids"
TRANSCRIPTS_DIR = DATA / "transcripts"
for d in (DATA, BIDS_DIR, TRANSCRIPTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

@dataclass
class Auction:
    auction_id: str
    mechanism: str  # "vickrey" | "kuniform"
    k: int = 1
    alpha: float = 0.25
    status: str = "open"

@dataclass
class Bid:
    auction_id: str
    bidder_id: str
    bid: float
    features: dict
    submitted_ts: float
    commitment: str

@dataclass
class Result:
    auction_id: str
    winner_ids: List[str]
    clearing_price: float
    created_ts: float
    extra: dict

_AUCTIONS: Dict[str, Auction] = {}
_BIDS: Dict[str, List[Bid]] = {}
_RESULTS: Dict[str, Result] = {}

def save_all():
    (DATA / "auctions.json").write_text(json.dumps({k: asdict(v) for k, v in _AUCTIONS.items()}, indent=2))
    # store bids per-auction file
    for aid, bids in _BIDS.items():
        (BIDS_DIR / f"{aid}.json").write_text(json.dumps([asdict(b) for b in bids], indent=2))
    (DATA / "results.json").write_text(json.dumps({k: asdict(v) for k, v in _RESULTS.items()}, indent=2))

def load_all():
    global _AUCTIONS, _BIDS, _RESULTS
    try:
        _AUCTIONS = {k: Auction(**v) for k, v in json.loads((DATA / "auctions.json").read_text()).items()}
    except Exception:
        _AUCTIONS = {}
    try:
        _RESULTS = {k: Result(**v) for k, v in json.loads((DATA / "results.json").read_text()).items()}
    except Exception:
        _RESULTS = {}
    # bids
    _BIDS = {}
    for p in BIDS_DIR.glob("*.json"):
        try:
            arr = json.loads(p.read_text())
            aid = p.stem
            _BIDS[aid] = [Bid(**b) for b in arr]
        except Exception:
            pass

def create_auction(a: Auction) -> Auction:
    _AUCTIONS[a.auction_id] = a
    save_all()
    return a

def get_auction(aid: str) -> Optional[Auction]:
    return _AUCTIONS.get(aid)

def add_bid(b: Bid):
    _BIDS.setdefault(b.auction_id, []).append(b)
    save_all()

def list_bids(auction_id: str) -> list:
    return _BIDS.get(auction_id, [])

def store_result(r: Result):
    _RESULTS[r.auction_id] = r
    save_all()

def get_result(auction_id: str) -> Optional[Result]:
    return _RESULTS.get(auction_id)

load_all()