from __future__ import annotations

import io
import os
import re
import json
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from registry import load_registry, get_profile
from conversion import convert_docx_to_latex
from packaging import write_project
from linter import lint_project
from utils import ensure_dir

# ---------- Config ----------
APP_WORK = Path(os.environ.get("APP_WORK", "work")).resolve()
JOURNALS_DIR = Path(os.environ.get("JOURNALS_DIR", "journals")).resolve()
TEMPLATES_DIR = Path(os.environ.get("TEMPLATES_DIR", "templates")).resolve()
APP_WORK.mkdir(parents=True, exist_ok=True)

# ---------- App ----------
app = FastAPI(title="Manuscript-to-Journal LaTeX API", version="1.0.0")

# Allow Streamlit UIs hosted elsewhere to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten if you have a fixed frontend origin
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Models ----------
class ConvertResponse(BaseModel):
    build_id: str
    journal_id: str
    warnings: List[Dict[str, Any]]
    fixes_applied: List[Dict[str, Any]]


# ---------- Helpers ----------
def _extract_zip_to(b: bytes, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        z.extractall(out_dir)


_LATEX_DOC_BEGIN = re.compile(r"\\begin\{document\}", re.IGNORECASE)
_LATEX_DOC_END = re.compile(r"\\end\{document\}", re.IGNORECASE)


def _split_latex_header_body_footer(tex: str) -> Tuple[str, str, str]:
    """
    Split a latex document into header, body, footer around the document environment.
    If not found, returns ("", tex, "") treating all as body.
    """
    begin = _LATEX_DOC_BEGIN.search(tex)
    end = _LATEX_DOC_END.search(tex)
    if not begin or not end or end.start() <= begin.end():
        return "", tex, ""
    header = tex[: begin.end()]
    body = tex[begin.end() : end.start()]
    footer = tex[end.start() :]
    return header, body, footer


def _apply_template_to_body(template_text: str, body: str) -> str:
    """
    If template has a %BODY% marker, replace it.
    Else, attempt to insert body right before \end{document}.
    """
    if "%BODY%" in template_text:
        return template_text.replace("%BODY%", body)

    # Insert before \end{document}
    parts = _split_latex_header_body_footer(template_text)
    if parts == ("", template_text, ""):
        # No document environment, just append
        return template_text + "\n" + body + "\n"
    header, _, footer = parts
    return header + "\n" + body + "\n" + footer


def _safe_collect_figures(root: Path) -> List[Path]:
    exts = {".png", ".jpg", ".jpeg", ".pdf", ".tif", ".tiff"}
    out: List[Path] = []
    if root.is_dir():
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in exts:
                out.append(p)
    return out


# ---------- Endpoints ----------
@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/journals")
def list_journals() -> List[Dict[str, Any]]:
    profiles = load_registry(str(JOURNALS_DIR))
    return [
        {
            "id": p.id,
            "title": p.title,
            "publisher": p.publisher,
            "version": p.version,
        }
        for p in profiles
    ]


@app.post("/convert", response_model=ConvertResponse)
async def convert(
    manuscript: UploadFile = File(..., description=".docx preferred"),
    journal_id: str = Form(...),
    figures_zip: Optional[UploadFile] = File(None),
    supplements_zip: Optional[UploadFile] = File(None),
):
    # Workspace for this job
    workdir = Path(tempfile.mkdtemp(prefix="job_", dir=str(APP_WORK)))
    ensure_dir(str(workdir))

    # Save manuscript
    in_main = workdir / manuscript.filename
    in_main.write_bytes(await manuscript.read())

    # Reject legacy .doc (unless you add a LibreOffice path and conversion)
    if in_main.suffix.lower() == ".doc":
        return JSONResponse(
            {
                "error": "Legacy .doc is not supported on this server. "
                         "Please convert to .docx and retry."
            },
            status_code=400,
        )

    # Optional assets
    fig_dir = workdir / "figs"
    sup_dir = workdir / "sups"
    fig_dir.mkdir(exist_ok=True)
    sup_dir.mkdir(exist_ok=True)

    if figures_zip is not None:
        try:
            _extract_zip_to(await figures_zip.read(), fig_dir)
        except Exception as e:
            return JSONResponse({"error": f"Invalid figures.zip: {e}"}, status_code=400)

    if supplements_zip is not None:
        try:
            _extract_zip_to(await supplements_zip.read(), sup_dir)
        except Exception as e:
            return JSONResponse({"error": f"Invalid supplements.zip: {e}"}, status_code=400)

    # Resolve journal profile
    try:
        profile = get_profile(journal_id, str(JOURNALS_DIR)).data
    except Exception as e:
        return JSONResponse({"error": f"Unknown journal_id '{journal_id}': {e}"}, status_code=400)

    # Convert DOCX -> LaTeX body
    out_dir = workdir / "project"
    out_dir.mkdir(exist_ok=True)
    try:
        main_tex_path_str, conv_warnings = convert_docx_to_latex(str(in_main), str(out_dir), profile)
    except Exception as e:
        return JSONResponse({"error": f"DOCX→LaTeX conversion failed: {e}"}, status_code=500)

    main_tex_path = Path(main_tex_path_str)

    # Build LaTeX project (generic preamble/closing handled in packaging)
    figure_paths = [str(p) for p in _safe_collect_figures(fig_dir)]
    proj_dir = Path(write_project(str(out_dir), profile, str(main_tex_path), figure_paths))

    # OPTIONAL: apply a family template if present (e.g., IEEE/Elsevier skeleton)
    try:
        template_name = profile.get("template")
        if template_name:
            template_path = TEMPLATES_DIR / template_name
            if template_path.exists():
                # Read the body we just produced (strip header/footer)
                body_now = Path(proj_dir / "main.tex").read_text(encoding="utf-8")
                _, body_only, _ = _split_latex_header_body_footer(body_now)
                template_text = template_path.read_text(encoding="utf-8")
                merged_tex = _apply_template_to_body(template_text, body_only)
                (proj_dir / "main.tex").write_text(merged_tex, encoding="utf-8")
    except Exception as e:
        # Non-fatal: keep packaged file even if template merge fails
        pass

    # Lint project
    try:
        warnings, fixes = lint_project(str(proj_dir), profile)
    except Exception as e:
        return JSONResponse({"error": f"Linting failed: {e}"}, status_code=500)

    # Save a combined report
    report = {
        "journal_id": journal_id,
        "conv_warnings": conv_warnings,
        "lint_warnings": warnings,
        "fixes_applied": fixes,
    }
    (proj_dir / ".tool-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    build_id = workdir.name
    return ConvertResponse(build_id=build_id, journal_id=journal_id, warnings=warnings, fixes_applied=fixes)


@app.get("/download/{build_id}")
def download(build_id: str, artifact: str = "latex"):
    workdir = APP_WORK / build_id
    proj_dir = workdir / "project"
    if not proj_dir.is_dir():
        return JSONResponse({"error": "build not found"}, status_code=404)

    if artifact == "latex":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in proj_dir.rglob("*"):
                if p.is_file():
                    zf.write(p, arcname=str(p.relative_to(proj_dir)))
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="manuscript_{build_id}.zip"'},
        )

    if artifact == "report":
        rep = proj_dir / ".tool-report.json"
        if not rep.exists():
            return JSONResponse({"error": "report missing"}, status_code=404)
        data = rep.read_bytes()
        return StreamingResponse(
            io.BytesIO(data),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="report_{build_id}.json"'},
        )

    return JSONResponse({"error": "unknown artifact"}, status_code=400)
