
import os, re
from typing import Dict, Any, Tuple, List, Optional
import pypandoc
from PIL import Image
from utils import ensure_dir

def convert_docx_to_latex(docx_path: str, out_dir: str, journal_profile: Dict[str, Any]) -> Tuple[str, List[str]]:
    ensure_dir(out_dir)
    main_tex = os.path.join(out_dir, "main.tex")
    extra_args = ["--wrap=auto", "--top-level-division=section", "--mathml"]
    warnings: List[str] = []
    latex = pypandoc.convert_file(docx_path, "latex", format="docx", extra_args=extra_args)
    with open(main_tex, "w", encoding="utf-8") as f:
        f.write(latex)
    return main_tex, warnings

def image_dpi(path: str) -> Optional[float]:
    try:
        im = Image.open(path)
        dpi = None
        if "dpi" in im.info and isinstance(im.info["dpi"], tuple):
            xdpi, ydpi = im.info["dpi"]
            dpi = float(xdpi or ydpi or 0)
        return dpi
    except Exception:
        return None
