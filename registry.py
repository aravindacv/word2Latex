
from typing import List, Dict, Any
import os, glob, yaml

class JournalProfile:
    def __init__(self, data: Dict[str, Any]):
        self.data = data
        self.id = data.get("id")
        self.title = data.get("title")
        self.publisher = data.get("publisher")
        self.version = data.get("version", "0")

def load_registry(journals_dir: str = "journals") -> List[JournalProfile]:
    profiles = []
    for yml in glob.glob(os.path.join(journals_dir, "*.yml")):
        with open(yml, "r", encoding="utf-8") as f:
            profiles.append(JournalProfile(yaml.safe_load(f)))
    profiles.sort(key=lambda p: (p.publisher or "", p.title or ""))
    return profiles

def get_profile(journal_id: str, journals_dir: str = "journals") -> JournalProfile:
    for p in load_registry(journals_dir):
        if p.id == journal_id:
            return p
    raise KeyError(f"Unknown journal id: {journal_id}")
