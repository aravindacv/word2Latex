
import os, re
from typing import List, Dict, Any, Tuple, Optional
from conversion import image_dpi

def lint_project(project_dir: str, profile: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    warnings: List[Dict[str, Any]] = []
    fixes: List[Dict[str, Any]] = []

    fig_dir = os.path.join(project_dir, "figures")
    min_dpi = profile.get("float_policy", {}).get("min_dpi", 300)
    allowed_exts = set("." + e for e in profile.get("float_policy", {}).get("figure_exts", ["png","jpg","pdf","tif"]))
    if os.path.isdir(fig_dir):
        for fn in os.listdir(fig_dir):
            p = os.path.join(fig_dir, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext not in allowed_exts:
                warnings.append({
                    "id":"figure_ext",
                    "severity":"warning",
                    "location":p,
                    "message":f"Figure extension {ext} not allowed by journal.",
                    "suggestion":f"Convert to one of: {sorted(allowed_exts)}"
                })
            dpi = image_dpi(p)
            if dpi is not None and dpi < min_dpi:
                warnings.append({
                    "id":"figure_dpi",
                    "severity":"warning",
                    "location":p,
                    "message":f"Detected {dpi:.0f} DPI (< {min_dpi}).",
                    "suggestion":"Replace with higher-DPI image."
                })

    main_tex = os.path.join(project_dir, "main.tex")
    if os.path.exists(main_tex):
        txt = open(main_tex, "r", encoding="utf-8").read()
        unresolved = re.findall(r"\\cite\{[^}]*\?\?[^}]*\}", txt)
        for match in unresolved:
            warnings.append({
                "id":"unresolved_citation",
                "severity":"error",
                "location":"main.tex",
                "message":f"Unresolved citation: {match}",
                "suggestion":"Fix the .bib entry and citation key."
            })
        required_sections = profile.get("section_policy", {}).get("order", [])
        for sec in required_sections:
            if re.search(rf"\\section\*?\{{\s*{re.escape(sec)}\s*\}}", txt, flags=re.IGNORECASE) is None and \
               re.search(rf"\\section\{{[^}}]*{re.escape(sec)}[^}}]*\}}", txt, flags=re.IGNORECASE) is None:
                warnings.append({
                    "id":"missing_section",
                    "severity":"warning",
                    "location":"main.tex",
                    "message":f"Required section not detected: {sec}",
                    "suggestion":f"Add a section titled '{sec}' as required by the journal."
                })
    return warnings, fixes
