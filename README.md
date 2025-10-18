# Manuscript → Journal LaTeX (Streamlit-only)

This version is designed for Streamlit Cloud (free tier). It runs as a single Streamlit app without a separate FastAPI server.

## What it does
- Upload `.docx` (DOC is disabled in Cloud mode) and optional `figures.zip` / `supplements.zip`
- Choose a journal (profiles included: IEEE Access, IEEE TIP, Elsevier EAAI, Scientific Reports)
- Converts to LaTeX (via Pandoc), assembles a project, lints, and lets you download:
  - `manuscript_<job>.zip` (LaTeX project)
  - `report_<job>.json` (lint report)

## Deploy on Streamlit Cloud
1. Push this folder to a Git repo.
2. In Streamlit Cloud, set the app entry point to `streamlit_app.py`.
3. Ensure `requirements.txt` and `packages.txt` are in the repo root.
4. The app will install Pandoc (via apt). No TeX Live is required for LaTeX generation-only.

## Local run
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

### Notes
- Legacy `.doc` to `.docx` conversion requires LibreOffice, which is **not** included here. Convert locally and upload `.docx`.
- PDF compilation is not done on Cloud; download the LaTeX project and compile locally with TeX Live/MiKTeX if needed.
