#!/usr/bin/env python3
import json, sys

def verify_transcript(path: str) -> bool:
    t = json.loads(open(path).read())
    if t.get("pro_mode") == "tee":
        # In TEE mode, rely on auditor attestation in transcript
        return bool(t.get("auditor_attestation"))
    # MVP mode verification
    revealed = t["revealed"]
    winners = t["winners"]
    price = float(t["clearing_price"])
    mech = t["mechanism"]
    adj_sorted = sorted(revealed, key=lambda x: x["adjusted"], reverse=True)
    if mech == "vickrey":
        ok_price = (len(adj_sorted) >= 2) and abs(adj_sorted[1]["adjusted"] - price) < 1e-9
        ok_winner_in_revealed = winners[0] == adj_sorted[0]["bidder_id"]
        return ok_price and ok_winner_in_revealed
    else:
        k = t["auction"]["k"]
        ok_price = (len(adj_sorted) >= k+1) and abs(adj_sorted[k]["adjusted"] - price) < 1e-9
        ok_winners = set(winners) == set([r["bidder_id"] for r in adj_sorted[:k]])
        return ok_price and ok_winners

if __name__ == "__main__":
    ok = verify_transcript(sys.argv[1])
    print({"verified": ok})
