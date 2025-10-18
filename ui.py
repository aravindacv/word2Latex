# ui.py — Polished Streamlit frontend for the FastAPI backend (with logo)
# Endpoints:
#   GET  /journals
#   POST /convert
#   GET  /download/{build_id}?artifact=latex|report

import os
import json
import io
import requests
import streamlit as st

# ============ Page config (must be first) ============
st.set_page_config(
    page_title=" .docx/doc → Manuscript → Journal → LaTeX",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============ Minimal theming via CSS ============
st.markdown("""
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
.header-card {
  background: linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0ea5e9 100%);
  color: #f8fafc;
  padding: 22px 24px;
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(2,6,23,.45);
  margin-bottom: 1rem;
}
.header-title {font-size: 1.6rem; font-weight: 700; margin: 0; line-height: 1.15;}
.header-sub  {opacity: .9; margin-top: .25rem;}
.card {
  background: #0b1220;
  border: 1px solid #1f2937;
  border-radius: 14px;
  padding: 18px;
  box-shadow: 0 8px 20px rgba(2,6,23,.35);
}
.card h3 {margin: 0 0 0.6rem 0; font-size: 1.05rem; color: #e5e7eb;}
.card .help {font-size: .9rem; color: #9ca3af; margin-bottom: .75rem;}
.stButton>button {
  background: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%);
  color: white; border: 0; border-radius: 10px; padding: 0.6rem 1rem;
  font-weight: 700;
}
.stButton>button:hover {filter: brightness(1.08);}
.pill {
  display:inline-block; padding: .25rem .6rem; border-radius: 999px;
  background:#0ea5e9; color:#00131a; font-weight:700; font-size:.8rem; margin-left:.5rem;
}
.small {font-size: .85rem; color: #9ca3af;}
</style>
""", unsafe_allow_html=True)

# ============ LOGO ============
# logo_path = "w2t.png"  # make sure the file is in the same directory
# if os.path.exists(logo_path):
#     st.image(logo_path, use_container_width=False, width=500)
# else:
#     st.markdown("<h2 style='text-align:center;'>📄 Word → TeX Converter</h2>", unsafe_allow_html=True)


# ============ LOGO (compatible with older Streamlit) ============
logo_path = "w2t.png"  # file next to ui.py
if os.path.exists(logo_path):
    # center the image using 3 columns
    _c1, _c2, _c3 = st.columns([1, 2, 1])
    with _c2:
        st.image(logo_path, width=500)  # no use_container_width here
else:
    st.markdown("<h2 style='text-align:center;'>📄 Word → TeX Converter</h2>", unsafe_allow_html=True)

# ============ Header ============
st.markdown("""
<div class="header-card">
  <div class="header-title">📄 Manuscript → Journal LaTeX Converter
    <span class="pill">v1.0</span>
  </div>
  <div class="header-sub">Upload a Word manuscript, pick a journal profile, and download a ready-to-compile LaTeX project + quality report.</div>
  <div style="text-align:center; color:#9ca3af; font-size:0.9rem; margin-top:10px;">
    Built with ❤️ Skill 2 Hill
  </div>
</div>
""", unsafe_allow_html=True)


# ============ Sidebar: API URL and health ============
default_api = os.getenv("API_URL", "http://localhost:8000")
st.sidebar.subheader("⚙️ Backend API")
api_url = st.sidebar.text_input("API base URL", value=default_api, help="Change this if your API runs on another host/port.")
col_sb1, col_sb2 = st.sidebar.columns([1,1])
with col_sb1:
    check = st.button("Check API")
with col_sb2:
    st.write("")

api_ok = False
api_err = None
if check:
    try:
        r = requests.get(f"{api_url}/journals", timeout=10)
        api_ok = r.ok
        if not api_ok: api_err = f"HTTP {r.status_code}"
    except Exception as e:
        api_err = str(e)

if api_ok:
    st.sidebar.success("API reachable ✓")
elif api_err:
    st.sidebar.error(f"API unreachable: {api_err}")

st.sidebar.markdown("---")
st.sidebar.caption("Tip: start the backend\n`uvicorn server:app --host 0.0.0.0 --port 8000`")

# ============ Step 1: Uploads ============
st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown("### 1) Upload manuscript and assets")
st.markdown('<div class="help">DOC or DOCX for the main file; figures/supplements as ZIP archives.</div>', unsafe_allow_html=True)

c1, c2, c3 = st.columns([1.4, 1, 1])
with c1:
    manu = st.file_uploader("Manuscript (.doc / .docx)", type=["doc","docx"], help="If you use .doc, your server needs LibreOffice for conversion.")
with c2:
    fig_zip = st.file_uploader("Figures (figures.zip)", type=["zip"])
with c3:
    sup_zip = st.file_uploader("Supplements (supplements.zip)", type=["zip"])
st.markdown('</div>', unsafe_allow_html=True)

# ============ Step 2: Journal selection ============
st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown("### 2) Choose a journal")
journals = []
journals_err = None
try:
    resp = requests.get(f"{api_url}/journals", timeout=15)
    if resp.ok:
        journals = resp.json() or []
    else:
        journals_err = f"HTTP {resp.status_code}"
except Exception as e:
    journals_err = str(e)

if journals_err:
    st.error(f"Could not load journals: {journals_err}")
choices = {f'{j.get("publisher","")} — {j.get("title","")} (v{j.get("version","")})': j.get("id") for j in journals}
jid_label = st.selectbox("Journal profile", list(choices.keys())) if choices else None
journal_id = choices.get(jid_label) if jid_label else None
st.markdown('</div>', unsafe_allow_html=True)

# ============ Step 3: Convert ============
st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown("### 3) Convert to LaTeX")
st.markdown('<div class="help">We convert to LaTeX with Pandoc, assemble a project per the journal profile, and run lint checks.</div>', unsafe_allow_html=True)

convert_disabled = not (manu and journal_id)
if st.button("🚀 Convert", disabled=convert_disabled):
    with st.spinner("Converting your manuscript..."):
        data = {"journal_id": journal_id}
        files = {"manuscript": (manu.name, manu.getvalue())}
        if fig_zip:
            files["figures_zip"] = (fig_zip.name, fig_zip.getvalue())
        if sup_zip:
            files["supplements_zip"] = (sup_zip.name, sup_zip.getvalue())

        try:
            r = requests.post(f"{api_url}/convert", files=files, data=data, timeout=300)
        except Exception as e:
            st.error(f"Request failed: {e}")
        else:
            if r.status_code != 200:
                st.error(f"Conversion failed (HTTP {r.status_code})")
                st.code(r.text)
            else:
                res = r.json()
                st.success(
                    f"✅ Conversion complete! "
                    f"Build ID: **{res.get('build_id')}** · Journal: **{res.get('journal_id')}**"
                )

                col_w, col_f = st.columns(2)
                with col_w:
                    st.markdown("**Warnings**")
                    st.json(res.get("warnings", []))
                with col_f:
                    st.markdown("**Fixes Applied**")
                    st.json(res.get("fixes_applied", []))

                build_id = res.get("build_id")
                if build_id:
                    try:
                        bz = requests.get(f"{api_url}/download/{build_id}?artifact=latex", timeout=120)
                        br = requests.get(f"{api_url}/download/{build_id}?artifact=report", timeout=60)
                        dcol1, dcol2 = st.columns([1,1])
                        with dcol1:
                            if bz.ok:
                                st.download_button(
                                    "⬇️ Download LaTeX Project (.zip)",
                                    data=bz.content,
                                    file_name=f"manuscript_{build_id}.zip",
                                    mime="application/zip",
                                )
                            else:
                                st.warning(f"LaTeX ZIP unavailable (HTTP {bz.status_code})")
                        with dcol2:
                            if br.ok:
                                st.download_button(
                                    "⬇️ Download Report (.json)",
                                    data=br.content,
                                    file_name=f"report_{build_id}.json",
                                    mime="application/json",
                                )
                            else:
                                st.warning(f"Report unavailable (HTTP {br.status_code})")
                    except Exception as e:
                        st.error(f"Download failed: {e}")
st.markdown('</div>', unsafe_allow_html=True)

# ============ Footer ============
st.markdown(
    "<p style='text-align:center; color:#888; font-size:0.85rem;'>"
    "Built with ❤️ Skill 2 Hill"
    "</p>",
    unsafe_allow_html=True
)
