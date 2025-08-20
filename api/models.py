from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Dict, Optional

class AuctionCreate(BaseModel):
    auction_id: str
    mechanism: str = Field("vickrey", pattern="^(vickrey|kuniform)$")
    k: int = 1
    alpha: float = 0.25

class AuctionInfo(BaseModel):
    auction_id: str
    mechanism: str
    k: int
    alpha: float
    status: str

class FeatureVector(BaseModel):
    market_vol_5m: float = 0.3
    market_vol_1h: float = 0.25
    spread_bps: float = 6.0
    time_to_close_min: float = 10.0
    bidder_win_rate: float = 0.4
    bid_timing_entropy: float = 0.7
    bid_dispersion_bps: float = 25.0
    cluster_tightness: float = 0.2
    jump_indicator: int = 0
    price_deviation_bps: float = 12.0

class SubmitBid(BaseModel):
    auction_id: str
    bidder_id: str
    bid: float
    features: FeatureVector

class SubmitBidPrepared(BaseModel):
    auction_id: str
    bidder_id: str
    enc_bid: str
    features: FeatureVector

class CloseRequest(BaseModel):
    auction_id: str

class CloseResult(BaseModel):
    auction_id: str
    winner_ids: List[str]
    clearing_price: float
    transcript_path: str
    pro_mode: str

class PublicKey(BaseModel):
    n: int