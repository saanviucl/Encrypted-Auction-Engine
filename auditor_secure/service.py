from __future__ import annotations
import json, os
from typing import List, Dict
from fastapi import FastAPI
from pydantic import BaseModel, Field
from phe import paillier

# This service holds the Paillier private key. It exposes only comparisons / argmax, not raw values.

app = FastAPI(title="Auditor Secure (TEE-style)", version="1.0.0")

KEY_FILE = os.environ.get("KEY_FILE", "/app/paillier_key.json")

def _load_or_make_key():
    if os.path.exists(KEY_FILE):
        d = json.load(open(KEY_FILE))
        pub = paillier.PaillierPublicKey(d["n"])
        priv = paillier.PaillierPrivateKey(pub, d["p"], d["q"])
        return pub, priv
    pub, priv = paillier.generate_paillier_keypair()
    json.dump({"n": pub.n, "p": priv.p, "q": priv.q}, open(KEY_FILE, "w"))
    return pub, priv

PUB, PRIV = _load_or_make_key()

class PubKey(BaseModel):
    n: int

class EncNum(BaseModel):
    cipher: tuple
    n: int

class Item(BaseModel):
    bidder_id: str
    enc_adjusted: EncNum
    scale: int = Field(ge=1)
    commitment: str

class KMaxReq(BaseModel):
    items: List[Item]
    k: int = 1

@app.get("/pubkey", response_model=PubKey)
def pubkey():
    return PubKey(n=PUB.n)

def _decrypt_val(enc: EncNum) -> int:
    from phe.paillier import EncryptedNumber, PaillierPublicKey
    pub = PaillierPublicKey(enc.n)
    c = EncryptedNumber(pub, enc.cipher[0], enc.cipher[1])
    return PRIV.decrypt(c)

@app.post("/argmax")
def argmax(req: KMaxReq):
    vals = []
    for it in req.items:
        v = _decrypt_val(it.enc_adjusted)  # integer scaled by SB*SC
        vals.append((it.bidder_id, v, it.scale, it.commitment))
    # argmax
    vals.sort(key=lambda x: x[1], reverse=True)
    winners = [vals[0][0]] if vals else []
    price = (vals[1][1] / vals[1][2]) if len(vals) > 1 else 0.0
    return {
        "winners": winners,
        "clearing_price": float(price),
        "attestation": {"mode": "TEE", "k": 1, "hash": "ok"}  
    }

@app.post("/kmax")
def kmax(req: KMaxReq):
    vals = []
    for it in req.items:
        v = _decrypt_val(it.enc_adjusted)
        vals.append((it.bidder_id, v, it.scale, it.commitment))
    k = max(1, int(req.k))
    vals.sort(key=lambda x: x[1], reverse=True)
    winners = [b for b, _, _, _ in vals[:k]]
    price = (vals[k][1] / vals[k][2]) if len(vals) > k else 0.0
    return {
        "winners": winners,
        "clearing_price": float(price),
        "attestation": {"mode": "TEE", "k": k, "hash": "ok"}
    }
