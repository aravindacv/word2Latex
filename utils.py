
import hashlib, os

def sha256_of_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

def ensure_dir(p: str):
    os.makedirs(p, exist_ok=True)

def safe_stem(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename))[0]
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in stem)
