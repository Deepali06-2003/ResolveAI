"""Start an isolated demo or join the previous database network."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess

ROOT=Path(__file__).resolve().parent


def previous():
    pointer=ROOT.parent/"ResolveAI-Phase12"/".phase6"
    folder=Path(os.environ.get("PHASE6_DIR") or
                (pointer.read_text().strip() if pointer.is_file() else ROOT.parent/"ResolveAI-Phase6"))
    if not (folder/"compose.yaml").is_file() or not (folder/".env").is_file():
        raise SystemExit("Set PHASE6_DIR to the original Phase 6 directory or pass --fresh for a separate demo.")
    return folder


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["up","down","logs","ps","test","benchmark"])
    parser.add_argument("--fresh",action="store_true")
    args=parser.parse_args()
    mode="fresh" if args.fresh else "existing"
    env=os.environ.copy()
    if args.fresh:
        file=ROOT/".fresh-password"
        if not file.exists():
            with os.fdopen(os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f:
                f.write(secrets.token_urlsafe(32))
        env["POSTGRES_PASSWORD"]=file.read_text().strip()
    else:
        if args.command=="test":
            raise SystemExit("Use test --fresh to keep test traffic separate from existing cases.")
        folder=previous()
        old=["docker","compose"]
        if args.command=="up":
            subprocess.run(old+["up","-d","--wait","db"],cwd=folder,check=True)
        cid=subprocess.check_output(old+["ps","-a","-q","db"],cwd=folder,text=True).strip()
        if not cid:
            raise SystemExit("Database container missing. Run python3 stack.py up first.")
        networks=json.loads(subprocess.check_output(["docker","inspect","--format",
            "{{json .NetworkSettings.Networks}}",cid],text=True))
        names=[n for n,v in networks.items() if "db" in (v.get("Aliases") or [])]
        if len(names)!=1:
            raise SystemExit("Expected exactly one Phase 6 network with the db alias.")
        env["RESOLVE_NETWORK"]=names[0]
        env["POSTGRES_PASSWORD"]=(folder/".env").read_text().strip().removeprefix("POSTGRES_PASSWORD=")
    cmd=["docker","compose","-p","resolve13"+mode,"-f","compose.yaml","-f",f"compose.{mode}.yaml"]
    options={"up":["up","--build","--wait"],"down":["down"],"logs":["logs","--tail","60","api"],
             "ps":["ps"],"test":["exec","-T","api","python","-m","unittest","-v"],
             "benchmark":["exec","-T","api","python","benchmark.py","--out","/tmp/report"]}
    subprocess.run(cmd+options[args.command],env=env,cwd=ROOT,check=True)
    if args.command=="benchmark":
        (ROOT/"results").mkdir(exist_ok=True)
        # Read inside the container so reports on the /tmp tmpfs are visible.
        for name in ("metrics.json", "report.html"):
            data=subprocess.check_output(cmd+["exec","-T","api","cat","/tmp/report/"+name],
                                         env=env,cwd=ROOT)
            if not data.strip():
                raise SystemExit("Empty benchmark output: "+name)
            if name=="metrics.json":
                json.loads(data)
            (ROOT/"results"/name).write_bytes(data)


if __name__=="__main__":
    main()
