"""Use the existing Phase 6 Compose project without copying or replacing data."""
import os
from pathlib import Path
import subprocess
import sys
from backend.db import ROOT, initialize
from setup_model import CACHE, FILES, valid
import shutil


if __name__ == "__main__":
    from setup_nli import FILES as NLI_FILES
    prior=Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 else ROOT.parent/"ResolveAI-Phase12"
    for remote,digest in NLI_FILES.items():
        name=Path(remote).name
        src=prior/".nli"/name
        dst=ROOT/".nli"/name
        if valid(src,digest) and not valid(dst,digest):
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(src,dst)
    if not os.getenv("DATABASE_URL"):
        pointer=ROOT/".phase6"
        folder=(Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 else
                Path(pointer.read_text().strip()) if pointer.exists() else ROOT.parent/"ResolveAI-Phase6")
        if len(sys.argv)==1 and not pointer.exists() and (prior/".phase6").is_file():
            folder=prior
        if (folder/".phase6").is_file():
            folder=Path((folder/".phase6").read_text().strip())
        if not all((folder/f).is_file() for f in (".env","compose.yaml","backend/search.py")):
            sys.exit('Pass your existing Phase 6 folder to python setup_db.py "/path/to/ResolveAI-Phase6"')
        subprocess.run(["docker","compose","up","-d","--wait","db"],cwd=folder,check=True)
        pointer.write_text(str(folder))
        CACHE.mkdir(exist_ok=True)
        for name,(_,digest) in FILES.items():
            source=folder/".models"/name
            if valid(source,digest) and not valid(CACHE/name,digest):
                shutil.copyfile(source,CACHE/name)
    initialize()
    print("Phase 6 database ready. No record migration required.")
