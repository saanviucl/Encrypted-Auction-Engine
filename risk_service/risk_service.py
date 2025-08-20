from __future__ import annotations
import argparse, json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel, Field
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
from joblib import dump, load
import xgboost as xgb

FEATURES: List[str] = [
    "market_vol_5m","market_vol_1h","spread_bps","time_to_close_min","bidder_win_rate",
    "bid_timing_entropy","bid_dispersion_bps","cluster_tightness","jump_indicator","price_deviation_bps",
]
MONO_CONSTRAINTS = "(1,1,1,-1,1,-1,-1,1,1,1)"
MODELS_DIR = Path("models"); MODELS_DIR.mkdir(exist_ok=True)
MODEL_PATH = MODELS_DIR / "risk_xgb.json"
CALIBRATOR_PATH = MODELS_DIR / "calibrator.joblib"
METADATA_PATH = MODELS_DIR / "metadata.json"

def _rng(seed=None):
    return np.random.default_rng(seed)

def simulate_features(n, seed=None):
    g = _rng(seed)
    regime = g.choice([0,1], size=n, p=[0.7,0.3])
    market_vol_5m = g.gamma(shape=2.0+regime, scale=0.15, size=n)
    market_vol_1h = g.gamma(shape=3.0+regime, scale=0.10, size=n)
    spread_bps = np.clip(g.normal(8 + 10*regime, 3.0, size=n), 1.0, 60.0)
    time_to_close_min = np.clip(g.normal(20, 12, size=n), 0.0, 60.0)
    bidder_win_rate = np.clip(g.beta(2, 4, size=n) + 0.2*regime, 0.0, 1.0)
    bid_timing_entropy = np.clip(g.normal(0.7 - 0.2*regime, 0.15, size=n), 0.0, 1.0)
    bid_dispersion_bps = np.clip(g.normal(25 + 10*(1-regime), 10.0, size=n), 0.0, 120.0)
    cluster_tightness = np.clip(g.beta(1.8 + 1.5*regime, 3.0, size=n), 0.0, 1.0)
    jump_indicator = g.binomial(1, p=0.08 + 0.25*regime, size=n)
    price_deviation_bps = np.clip(g.normal(10 + 15*regime + 35*jump_indicator, 10.0, size=n), 0.0, 200.0)
    return pd.DataFrame({
        "market_vol_5m": market_vol_5m,
        "market_vol_1h": market_vol_1h,
        "spread_bps": spread_bps,
        "time_to_close_min": time_to_close_min,
        "bidder_win_rate": bidder_win_rate,
        "bid_timing_entropy": bid_timing_entropy,
        "bid_dispersion_bps": bid_dispersion_bps,
        "cluster_tightness": cluster_tightness,
        "jump_indicator": jump_indicator,
        "price_deviation_bps": price_deviation_bps,
    })

def simulate_risk_labels(df, seed=None):
    g = _rng(seed)
    x = df
    score = (
        1.2*x.market_vol_5m + 0.8*x.market_vol_1h + 0.05*x.spread_bps - 0.03*x.time_to_close_min +
        0.8*x.bidder_win_rate - 0.7*x.bid_timing_entropy - 0.01*x.bid_dispersion_bps + 1.4*x.cluster_tightness +
        1.5*x.jump_indicator + 0.03*x.price_deviation_bps
    )
    score += 0.02*x.spread_bps * (1.0 - np.tanh(x.time_to_close_min/15.0))
    score += 1.0*x.cluster_tightness * (x.bidder_win_rate)
    score += 0.02*x.price_deviation_bps * x.jump_indicator
    score += g.normal(0.0, 0.8, size=len(x))
    risk = 1.0 / (1.0 + np.exp(-score))
    return np.clip(risk, 0.0, 1.0)

@dataclass
class RiskModel:
    model: xgb.XGBRegressor
    calibrator: IsotonicRegression | None = None

    @staticmethod
    def new_default():
        return RiskModel(xgb.XGBRegressor(
            n_estimators=500, max_depth=5, learning_rate=0.05,
            subsample=0.9, colsample_bytree=0.9, reg_lambda=2.0,
            tree_method="hist", monotone_constraints=MONO_CONSTRAINTS,
            objective="reg:squarederror", random_state=42
        ))

    def fit(self, X, y, calibrate=True, random_state=42):
        Xtr, Xva, ytr, yva = train_test_split(X, y, test_size=0.25, random_state=random_state)
        self.model.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        pred = np.clip(self.model.predict(Xva), 0.0, 1.0)
        if calibrate:
            self.calibrator = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
            self.calibrator.fit(pred, yva)
        yhat = self.predict_proba(Xva)
        meta = {"mae": float(mean_absolute_error(yva, yhat)), "r2": float(r2_score(yva, yhat)), "features": FEATURES}
        METADATA_PATH.write_text(json.dumps(meta, indent=2))

    def predict_proba(self, X):
        raw = np.clip(self.model.predict(X), 0.0, 1.0)
        if self.calibrator is not None:
            return np.clip(self.calibrator.predict(raw), 0.0, 1.0)
        return raw

    def save(self):
        self.model.save_model(MODEL_PATH)
        dump(self.calibrator, CALIBRATOR_PATH)

    @staticmethod
    def load():
        m = xgb.XGBRegressor()
        if MODEL_PATH.exists():
            m.load_model(MODEL_PATH)
            cal = load(CALIBRATOR_PATH) if CALIBRATOR_PATH.exists() else None
            return RiskModel(m, cal)
        X = simulate_features(5000, seed=123)
        y = simulate_risk_labels(X, seed=123)
        rm = RiskModel.new_default(); rm.fit(X,y,calibrate=True); rm.save()
        return rm

from fastapi import FastAPI
from pydantic import BaseModel

class FeatureVector(BaseModel):
    market_vol_5m: float
    market_vol_1h: float
    spread_bps: float
    time_to_close_min: float
    bidder_win_rate: float
    bid_timing_entropy: float
    bid_dispersion_bps: float
    cluster_tightness: float
    jump_indicator: int
    price_deviation_bps: float

class PredictRequest(BaseModel):
    bid: float
    alpha: float = 0.25
    features: FeatureVector

class PredictResponse(BaseModel):
    risk: float
    adjusted_bid: float

class RiskOnlyRequest(BaseModel):
    bid: float = 0.0
    alpha: float = 0.25
    features: FeatureVector

class RiskOnlyResponse(BaseModel):
    risk: float

app = FastAPI(title="Encrypted Auction — AI Risk Service", version="1.1.0")

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    model = RiskModel.load()
    X = pd.DataFrame([{k: getattr(req.features, k) for k in FEATURES}], columns=FEATURES)
    risk = float(model.predict_proba(X)[0])
    a = max(0.0, min(0.5, float(req.alpha)))
    adj = float(req.bid * (1 - a * risk))
    return PredictResponse(risk=risk, adjusted_bid=adj)

@app.post("/risk_only", response_model=RiskOnlyResponse)
def risk_only(req: RiskOnlyRequest):
    model = RiskModel.load()
    X = pd.DataFrame([{k: getattr(req.features, k) for k in FEATURES}], columns=FEATURES)
    risk = float(model.predict_proba(X)[0])
    return RiskOnlyResponse(risk=risk)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
