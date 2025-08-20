
import os, io, time, random, json
import requests
import pandas as pd
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
RISK = os.getenv("RISK_URL", "http://localhost:8010")

st.set_page_config(page_title="Encrypted Auction Engine", layout="wide")
if "active_auction" not in st.session_state:
    st.session_state["active_auction"] = None

# Header 
st.markdown('''
<div style="display:flex;align-items:center;gap:12px">
  <div style="font-size:28px;">🔐 <b>Encrypted Auction Engine</b></div>
  <span style="opacity:.75">sealed‑bid • privacy • AI risk • Vickrey / k‑uniform</span>
</div>
''', unsafe_allow_html=True)

#  Sidebar 
with st.sidebar:
    st.subheader("⚙️ Controls")
    default_id = st.session_state.get("active_auction", f"demo-{int(time.time())}")
    auction_id = st.text_input("Auction ID", value=default_id, help="Give your auction a memorable id.")
    mech = st.selectbox("Mechanism", ["vickrey", "kuniform"], help="Vickrey = single-winner second price; k‑uniform = top‑k, pay (k+1)th price.")
    k = st.number_input("k (for k‑uniform)", min_value=1, value=3, help="Ignored for Vickrey.")
    alpha = st.slider("Risk aversion α", 0.0, 0.5, 0.25, 0.01, help="Higher α = more discount for risky contexts.")
    c1, c2 = st.columns(2)
    if c1.button("Create auction", use_container_width=True):
        r = requests.post(f"{API}/auction", json={"auction_id": auction_id, "mechanism": mech, "k": int(k), "alpha": float(alpha)})
        if r.status_code == 200:
            st.session_state["active_auction"] = auction_id
            st.toast(f"Auction created: {auction_id}", icon="✅")
        else:
            st.error(r.text)
    if c2.button("Close auction", type="primary", use_container_width=True):
        r = requests.post(f"{API}/close", json={"auction_id": st.session_state.get("active_auction", auction_id)})
        if r.status_code == 200:
            st.toast("Auction closed.", icon="✅")
        else:
            st.error(r.text)

# Active badge 
active = st.session_state.get("active_auction")
if active:
    try:
        info = requests.get(f"{API}/auction/{active}")
        if info.status_code == 200:
            st.markdown(f"#### ✅ Active auction: **{active}**")
        else:
            st.markdown(f"#### ⚠️ Active auction not found: **{active}**")
    except Exception:
        st.markdown(f"#### ℹ️ Active auction: **{active}**")
else:
    st.markdown("#### ℹ️ No active auction yet — create one in the sidebar.")

#  Helpers 
def ensure_active_auction(current_id: str, mech: str, k: int, alpha: float):
    """Ensure an open auction exists and set session_state. Returns the active id or None on error."""
    if not current_id:
        return None
    try:
        r = requests.get(f"{API}/auction/{current_id}")
        if r.status_code == 200:
            info = r.json()
            st.session_state["active_auction"] = current_id
            if info.get("status") != "open":
                st.error("Auction exists but is closed. Use a new Auction ID.")
                return None
            return current_id
    except Exception:
        pass
    # Create it
    r = requests.post(f"{API}/auction", json={"auction_id": current_id, "mechanism": mech, "k": int(k), "alpha": float(alpha)})
    if r.status_code == 200:
        st.session_state["active_auction"] = current_id
        st.toast(f"Created auction {current_id}", icon="✅")
        return current_id
    else:
        st.error(getattr(r, "text", "Failed to create auction."))
        return None

def auto_features(regime: str):
    return {
        "market_vol_5m": 0.3 if regime=="calm" else 1.0 + random.random()*0.5,
        "market_vol_1h": 0.25 if regime=="calm" else 0.9 + random.random()*0.4,
        "spread_bps": 6.0 if regime=="calm" else 25.0 + random.random()*10,
        "time_to_close_min": random.uniform(3,25),
        "bidder_win_rate": random.uniform(0.1,0.7),
        "bid_timing_entropy": 0.8 if regime=="calm" else 0.4 + random.random()*0.2,
        "bid_dispersion_bps": 35.0 if regime=="calm" else 10.0 + random.random()*15,
        "cluster_tightness": 0.1 if regime=="calm" else 0.6 + random.random()*0.3,
        "jump_indicator": 0 if regime=="calm" else (1 if random.random()<0.3 else 0),
        "price_deviation_bps": 8.0 if regime=="calm" else 40.0 + random.random()*30,
    }

#  Submit a bid 
st.markdown("### 🎯 Submit a bid")
advanced = st.toggle("Switch to advanced settings", value=False)
left, right = st.columns([2,1], gap="large")

with left:
    bidder_id = st.text_input("Bidder ID", value=f"B{random.randint(100,999)}")
    bid = st.number_input("Bid price", min_value=0.0, value=100.0, step=0.01)
    if not advanced:
        regime_simple = st.selectbox("Market regime (auto features)", ["calm", "volatile"], help="Used to auto-fill the AI risk feature vector.")
        fv = auto_features(regime_simple)
    else:
        with st.expander("Advanced feature controls", expanded=True):
            st.markdown("**Market microstructure**")
            c1,c2,c3 = st.columns(3)
            vol5 = c1.slider("vol 5m", 0.0, 2.0, 0.4, 0.01, help="Short-horizon realized volatility")
            vol1 = c2.slider("vol 1h", 0.0, 2.0, 0.3, 0.01, help="Medium-horizon realized volatility")
            spr  = c3.slider("spread bps", 0.0, 100.0, 8.0, 0.5, help="Bid-ask spread in basis points")

            st.markdown("**Timing & behavior**")
            c4,c5,c6 = st.columns(3)
            ttc = c4.slider("time to close (min)", 0.0, 60.0, 15.0, 1.0)
            win = c5.slider("win rate", 0.0, 1.0, 0.4, 0.01, help="Historical success rate")
            ent = c6.slider("timing entropy", 0.0, 1.0, 0.7, 0.01, help="Irregularity of bid timing")

            st.markdown("**Dispersion & jumps**")
            c7,c8,c9 = st.columns(3)
            dsp = c7.slider("dispersion bps", 0.0, 200.0, 25.0, 1.0)
            clu = c8.slider("cluster tightness", 0.0, 1.0, 0.2, 0.01, help="Are bids clustered?")
            jmp = c9.selectbox("jump event", [0,1], help="Recent jump detected?")

            dev = st.slider("price deviation (bps)", 0.0, 300.0, 12.0, 1.0, help="Deviation vs reference")

            fv = {
                "market_vol_5m": vol5,
                "market_vol_1h": vol1,
                "spread_bps": spr,
                "time_to_close_min": ttc,
                "bidder_win_rate": win,
                "bid_timing_entropy": ent,
                "bid_dispersion_bps": dsp,
                "cluster_tightness": clu,
                "jump_indicator": jmp,
                "price_deviation_bps": dev,
            }

    b1, b2 = st.columns(2)
    if b1.button("Submit bid", type="primary"):
        active_id = ensure_active_auction(st.session_state.get("active_auction", auction_id), mech, int(k), float(alpha))
        if active_id:
            payload = {"auction_id": active_id, "bidder_id": bidder_id, "bid": bid, "features": fv}
            r = requests.post(f"{API}/submit_bid_auto", json=payload)
            if r.status_code == 200:
                st.session_state['last_commitment'] = r.json().get('commitment')
                st.success("Bid submitted.")
            else:
                st.error(r.text)

with right:
    st.caption("AI risk preview (monotone XGBoost, calibrated) — this calls the model service")
    if st.button("Preview AI risk"):
        r = requests.post(f"{RISK}/predict", json={"bid": bid, "alpha": float(alpha), "features": fv}).json()
        st.metric("Risk (0..1)", f"{r['risk']:.3f}")
        st.metric("Adjusted bid", f"{r['adjusted_bid']:.4f}")
    with st.expander("See feature vector used", expanded=False):
        st.json(fv)

# Bulk CSV Upload 
with st.expander("📥 Bulk upload (CSV)", expanded=False):
    st.caption("Upload CSV with columns: bidder_id,bid. Missing features are auto-filled.")
    st.code("bidder_id,bid", language="text")
    upl = st.file_uploader("Choose CSV", type=["csv"])
    if upl is not None:
        df_up = pd.read_csv(upl)
        required = {"bidder_id","bid"}
        if not required.issubset(df_up.columns):
            st.error("CSV must contain columns: bidder_id,bid")
        else:
            sent = 0
            for _, row in df_up.iterrows():
                fv_row = auto_features("calm")
                payload = {"auction_id": st.session_state.get("active_auction", auction_id), "bidder_id": str(row["bidder_id"]), "bid": float(row["bid"]), "features": fv_row}
                requests.post(f"{API}/submit_bid_auto", json=payload)
                sent += 1
            st.success(f"Uploaded {sent} bids.")

#  Presets 
st.markdown("### ⚡ Presets")
def submit_many(aid: str, n: int, regime: str, k: int):
    for i in range(n):
        fv = auto_features(regime)
        bidv = round(random.uniform(90, 110), 4)
        payload = {"auction_id": aid, "bidder_id": f"U{i+1}", "bid": bidv, "features": fv}
        requests.post(f"{API}/submit_bid_auto", json=payload)

pc1, pc2, pc3 = st.columns(3)
if pc1.button("Calm market · k=3 · 15 bidders"):
    requests.post(f"{API}/auction", json={"auction_id": auction_id, "mechanism": "kuniform", "k": 3, "alpha": float(alpha)})
    st.session_state["active_auction"] = auction_id
    submit_many(auction_id, 15, "calm", 3)
    st.toast("Preset filled.")
if pc2.button("Volatile & clustered · k=2 · 20 bidders"):
    requests.post(f"{API}/auction", json={"auction_id": auction_id, "mechanism": "kuniform", "k": 2, "alpha": float(alpha)})
    st.session_state["active_auction"] = auction_id
    submit_many(auction_id, 20, "volatile", 2)
    st.toast("Preset filled.")
if pc3.button("Vickrey calm · 10 bidders"):
    requests.post(f"{API}/auction", json={"auction_id": auction_id, "mechanism": "vickrey", "k": 1, "alpha": float(alpha)})
    st.session_state["active_auction"] = auction_id
    submit_many(auction_id, 10, "calm", 1)
    st.toast("Preset filled.")

# Live bids
st.markdown("### 📈 Live bids")
try:
    bids = requests.get(f"{API}/bids/{st.session_state.get('active_auction', auction_id)}").json()
    if len(bids) > 0:
        df = pd.DataFrame(bids)
        df['when'] = pd.to_datetime(df['submitted_ts'], unit='s')
        df['commitment_preview'] = df['commitment'].str.slice(0,10) + '…'
        df_disp = df[['bidder_id','when','features','commitment_preview']].rename(columns={'commitment_preview':'commitment (hash)'} )
        st.dataframe(df_disp, use_container_width=True, hide_index=True)
    else:
        st.caption("No bids yet.")
except Exception as e:
    st.caption("No bids yet or API not ready.")

#  Tournament Runner 
st.markdown("### 🧪 Tournament (multi‑auction)")
t1, t2, t3 = st.columns(3)
n_auctions = t1.number_input("How many auctions?", min_value=1, value=5)
bidders_per = t2.number_input("Bidders per auction", min_value=5, value=15)
regime = t3.selectbox("Market regime", ["calm", "volatile"])
if st.button("Run tournament"):
    prices = []
    progress = st.progress(0)
    for i in range(int(n_auctions)):
        aid = f"{auction_id}-t{i+1}"
        mech_use = "kuniform" if mech=="kuniform" else "vickrey"
        k_use = int(k)
        requests.post(f"{API}/auction", json={"auction_id": aid, "mechanism": mech_use, "k": k_use, "alpha": float(alpha)})
        submit_many(aid, int(bidders_per), regime, k_use)
        requests.post(f"{API}/close", json={"auction_id": aid})
        tr = requests.get(f"{API}/transcript/{aid}").json()
        prices.append(tr.get("clearing_price", 0.0))
        progress.progress((i+1)/n_auctions)
    st.line_chart(prices, height=220)

#  Results & Downloads 
st.markdown("### 🏁 Results & downloads")
def pdf_from_transcript(tr):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import cm
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4; x=2*cm; y=h-2*cm
    c.setFont("Helvetica-Bold", 16); c.drawString(x,y,"Encrypted Auction — Case File"); y-=18
    c.setFont("Helvetica", 10); c.drawString(x,y,f"Auction: {tr.get('auction',{}).get('auction_id')}"); y-=12
    c.drawString(x,y,f"Mechanism: {tr.get('mechanism')}  Alpha: {tr.get('alpha')}  Mode: {tr.get('pro_mode','mvp')}"); y-=12
    c.drawString(x,y,f"Winners: {', '.join(tr.get('winners',[]))}  Price: {tr.get('clearing_price')}"); y-=16
    if "revealed" in tr:
        c.setFont("Helvetica-Bold", 12); c.drawString(x,y,"Revealed (subset)"); y-=14
        c.setFont("Helvetica", 9)
        for r in tr.get("revealed", []):
            # Defensive access
            bidder = r.get("bidder_id", "?")
            adj = r.get("adjusted", "-")
            risk = r.get("risk", None)
            commit = r.get("commitment", None)

            # Normalise adjusted to string
            if isinstance(adj, (int, float)):
                adj_str = f"{adj:.6f}"
            else:
                adj_str = str(adj)

            line = f"{bidder}: adj={adj_str}"
            if risk is not None:
                line += f" risk={risk}"
            if commit:
                line += f" commit={str(commit)[:10]}…"

            c.drawString(x, y, line); y -= 11
            if y < 3*cm:
                c.showPage(); y = h - 2*cm

    c.showPage(); c.save(); buf.seek(0)
    return buf

if st.button("Generate PDF now", type="primary"):
    aid = st.session_state.get("active_auction", auction_id)
    tr = requests.get(f"{API}/transcript/{aid}")
    if tr.status_code != 200:
        st.error("No transcript yet — close the auction first.")
    else:
        pdf_bytes = pdf_from_transcript(tr.json())
        st.download_button("Download PDF", pdf_bytes, file_name=f"{aid}_casefile.pdf", mime="application/pdf")


#  Methodology Tab 
tab = st.tabs(["Methodology"])[0]
with tab:
    st.markdown("**Effective bid**")
    st.latex(r"b_{\text{eff}} = b \cdot (1 - \alpha\, r), \quad r \in [0,1],\; \alpha \in [0,0.5]")
    st.markdown("- **Guardrails:** we clip *r* to `[0,1]` and cap **α** at `0.5`.")

    st.markdown("**Mechanisms**")
    st.markdown("- **Vickrey** (single winner): winner = argmax $b_{\text{eff}}$; price = 2nd-highest $b_{\text{eff}}$.")
    st.markdown("- **k‑uniform price**: top‑k bidders win; everyone pays the $(k+1)$‑th highest $b_{\text{eff}}$.")

    st.markdown("**Risk model (AI)**")
    st.markdown("- XGBoost regressor with monotonic constraints (↑volatility ⇒ ↑risk).")
    st.markdown("- Isotonic calibration maps raw scores to $[0,1]$.")
    st.markdown("- Features (auto‑filled in Simple mode): short/medium volatility, spread, time‑to‑close, behavior stats, jump, price deviation.")

    st.markdown("**Privacy (Pro mode)**")
    st.markdown("- Paillier HE with fixed‑point scaling: bids scaled by $S_B$, coefficients by $S_C$.")
    st.latex(r"\text{Enc}(b)^{\lfloor(1-\alpha r)S_C\rfloor} \Rightarrow \text{Enc}\big(b\cdot \lfloor(1-\alpha r)S_C\rfloor\big)")
    st.markdown("- Secure auditor (TEE) decrypts only to compute argmax/k‑max and returns winners + price; losing bids stay hidden.")

    st.markdown("**Auditability**")
    st.markdown("- Salted commitments bind each submission.")
    st.markdown("- Transcript contains winners & price; MVP reveals minimal adjusted values; Pro mode adds an attestation.")

    st.markdown("**Numerics**")
    st.markdown("- Fixed‑point integers for determinism under HE; final prices are de‑scaled.")

if st.session_state.get('last_commitment'):
    st.caption('Last commitment: ' + st.session_state['last_commitment'][:18] + '…')
