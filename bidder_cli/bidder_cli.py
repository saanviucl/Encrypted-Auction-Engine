#!/usr/bin/env python3
import argparse, json, requests, random

API = "http://localhost:8000"

FEATURE_TEMPLATE = {
  "market_vol_5m": 0.35,
  "market_vol_1h": 0.30,
  "spread_bps": 8.0,
  "time_to_close_min": 15,
  "bidder_win_rate": 0.40,
  "bid_timing_entropy": 0.70,
  "bid_dispersion_bps": 25.0,
  "cluster_tightness": 0.20,
  "jump_indicator": 0,
  "price_deviation_bps": 12.0
}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("auction_id")
    p.add_argument("bidder_id")
    p.add_argument("bid", type=float)
    p.add_argument("--auto", action="store_true", help="Let server encrypt & commit (demo)")
    args = p.parse_args()

    if args.auto:
        r = requests.post(f"{API}/submit_bid_auto", json={
            "auction_id": args.auction_id,
            "bidder_id": args.bidder_id,
            "bid": args.bid,
            "features": FEATURE_TEMPLATE,
        })
        print(r.json())
    else:
        print("Use --auto for demo mode. For client-side crypto, fetch /pubkey and encrypt locally.")

if __name__ == "__main__":
    main()
