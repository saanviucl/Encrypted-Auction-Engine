
#!/usr/bin/env python3
import argparse, json, requests, os
from datetime import datetime

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import cm
except Exception as e:
    raise SystemExit("Missing dependency reportlab. Install with: pip install reportlab") from e

def load_transcript(from_api: str | None, auction_id: str | None, path: str | None):
    if from_api and auction_id:
        url = f"{from_api.rstrip('/')}/transcript/{auction_id}"
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.json()
    if path:
        return json.loads(open(path, "r").read())
    raise ValueError("Provide either --from-api + --auction-id OR --path")

def draw_wrapped(c, text, x, y, max_width, line_height=14):
    from textwrap import wrap
    for line in wrap(text, width=int(max_width/7)):
        c.drawString(x, y, line)
        y -= line_height
    return y

def generate_pdf(transcript: dict, out_path: str):
    c = canvas.Canvas(out_path, pagesize=A4)
    w, h = A4
    x = 2*cm
    y = h - 2*cm
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x, y, "Encrypted Auction — Regulator Case File")
    y -= 20
    c.setFont("Helvetica", 11)
    c.drawString(x, y, f"Generated: {datetime.utcnow().isoformat()}Z"); y -= 14
    a = transcript.get("auction", {})
    c.drawString(x, y, f"Auction ID: {a.get('auction_id')}   Mechanism: {transcript.get('mechanism')}   Alpha: {transcript.get('alpha')}"); y -= 14
    c.drawString(x, y, f"Pro Mode: {transcript.get('pro_mode', 'mvp')}"); y -= 20

    winners = transcript.get("winners", [])
    c.setFont("Helvetica-Bold", 12); c.drawString(x, y, "Outcome"); y -= 16
    c.setFont("Helvetica", 11)
    c.drawString(x, y, f"Winner(s): {', '.join(winners) if winners else '-'}"); y -= 14
    c.drawString(x, y, f"Clearing Price: {transcript.get('clearing_price')}"); y -= 20

    if "revealed" in transcript:
        c.setFont("Helvetica-Bold", 12); c.drawString(x, y, "Revealed Adjusted Bids (MVP)"); y -= 16
        c.setFont("Helvetica", 10)
        for row in transcript["revealed"]:
            line = f"{row['bidder_id']}: adjusted={row['adjusted']:.6f}  risk={row.get('risk','-')}  commit={row['commitment'][:12]}…"
            y = draw_wrapped(c, line, x, y, w - 4*cm, 12)
            if y < 3*cm: c.showPage(); y = h - 2*cm
    else:
        c.setFont("Helvetica-Bold", 12); c.drawString(x, y, "Privacy: TEE mode — losing bids not revealed."); y -= 16
        att = transcript.get("auditor_attestation")
        if att:
            c.setFont("Helvetica", 10)
            y = draw_wrapped(c, f"Auditor attestation: {att}", x, y, w - 4*cm, 12)

    c.showPage()
    c.save()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-api", help="API base URL, e.g. http://localhost:8000")
    ap.add_argument("--auction-id", help="Auction ID when using --from-api")
    ap.add_argument("--path", help="Path to transcript JSON if not using API")
    ap.add_argument("--out", required=True, help="Output PDF path")
    args = ap.parse_args()
    tr = load_transcript(args.from_api, args.auction_id, args.path)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    generate_pdf(tr, args.out)
    print({"ok": True, "out": args.out})
