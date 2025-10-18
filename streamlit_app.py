
import streamlit as st
import zipfile, io, os, tempfile, json
from typing import List
from registry import load_registry, get_profile
from conversion import convert_docx_to_latex
from packaging import write_project
from linter import lint_project
from utils import ensure_dir

st.set_page_config(page_title="Manuscript → LaTeX (Streamlit-only)", layout="wide")
st.title("Manuscript → Journal LaTeX Converter")

st.info("Cloud mode: **DOCX only**. PDF compile is disabled on Streamlit Cloud. Download LaTeX and compile locally if needed.")

# Uploads
manu = st.file_uploader("Upload manuscript (.docx)", type=["docx"])
fig_zip = st.file_uploader("Optional: figures.zip", type=["zip"])
sup_zip = st.file_uploader("Optional: supplements.zip", type=["zip"])

# Journals
profiles = load_registry("journals")
label_to_id = {f"{p.publisher} — {p.title} (v{p.version})": p.id for p in profiles}
jid_label = st.selectbox("Journal", list(label_to_id.keys()) if label_to_id else [])
jid = label_to_id.get(jid_label) if jid_label else None

# Convert button
do_convert = st.button("Convert to LaTeX", disabled=not (manu and jid))

if do_convert:
    with st.spinner("Converting..."):
        workdir = tempfile.mkdtemp(prefix="st_job_")
        ensure_dir(workdir)

        # save manuscript
        manu_path = os.path.join(workdir, manu.name)
        with open(manu_path, "wb") as f:
            f.write(manu.getvalue())

        # unpack figures/supplements
        figure_paths: List[str] = []
        if fig_zip:
            import zipfile, io, os
            z = zipfile.ZipFile(io.BytesIO(fig_zip.getvalue()))
            z.extractall(os.path.join(workdir, "figs"))
            for r, _, files in os.walk(os.path.join(workdir, "figs")):
                for fn in files:
                    if fn.lower().endswith((".png",".jpg",".jpeg",".pdf",".tif",".tiff")):
                        figure_paths.append(os.path.join(r, fn))
        if sup_zip:
            z = zipfile.ZipFile(io.BytesIO(sup_zip.getvalue()))
            z.extractall(os.path.join(workdir, "sups"))

        profile = get_profile(jid, "journals").data

        out_dir = os.path.join(workdir, "project")
        main_tex, conv_warnings = convert_docx_to_latex(manu_path, out_dir, profile)

        # Assemble project
        proj_dir = write_project(out_dir, profile, main_tex, figure_paths)

        # Lint
        warnings, fixes = lint_project(proj_dir, profile)

        # Save report
        report = {
            "journal_id": jid,
            "conv_warnings": conv_warnings,
            "lint_warnings": warnings,
            "fixes_applied": fixes,
        }
        with open(os.path.join(proj_dir, ".tool-report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        # Prepare downloads
        buf_zip = io.BytesIO()
        with zipfile.ZipFile(buf_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(proj_dir):
                for fn in files:
                    p = os.path.join(root, fn)
                    zf.write(p, arcname=os.path.relpath(p, proj_dir))
        buf_zip.seek(0)

        buf_rep = io.BytesIO(json.dumps(report, indent=2).encode("utf-8"))

        st.success("Conversion complete.")
        st.subheader("Warnings")
        st.json(warnings)
        st.subheader("Fixes applied")
        st.json(fixes)

        st.download_button("Download LaTeX project (.zip)", data=buf_zip, file_name="manuscript_project.zip")
        st.download_button("Download report (.json)", data=buf_rep, file_name="report.json")
