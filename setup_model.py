"""Fetch only the pinned public MiniLM model and tokenizer, never user data."""
from pathlib import Path
import hashlib
import httpx

CACHE=Path(__file__).resolve().parent/".models"
REV="1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
BASE=f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REV}/"
FILES={
    "tokenizer.json":("tokenizer.json","be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    "quant.onnx":("onnx/model_quint8_avx2.onnx","b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
}


def valid(path,digest):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest


def setup():
    CACHE.mkdir(exist_ok=True)
    for name,(remote,digest) in FILES.items():
        target=CACHE/name
        if not valid(target,digest):
            temp=target.with_suffix(".part")
            print("Downloading",remote,flush=True)
            with httpx.stream("GET",BASE+remote,follow_redirects=True,timeout=120) as r:
                r.raise_for_status()
                with temp.open("wb") as output:
                    for data in r.iter_bytes():
                        output.write(data)
            if not valid(temp,digest):
                raise RuntimeError("Unexpected file. Check connection and retry.")
            temp.replace(target)
        print("Verified",name)


if __name__=="__main__":
    setup()
    from backend.embeddings import encoder
    print("CPU model ready",encoder().encode(["Example document"]).shape)
