"""Optional one-time, checksum-verified model installation."""
import httpx
from setup_model import valid
from pathlib import Path

ROOT=Path(__file__).resolve().parent/".nli"
REV="b95119ce93d3e065de6214e38cd4a97b0f2f2c6d"
BASE=f"https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/resolve/{REV}/"
FILES={"tokenizer.json":"82139106e603ee4e1d5bc99d056ccbed5a92bc24848b1b5a7137c26e00d0dbf6",
       "onnx/model_quint8_avx2.onnx":"44391a5241a62e0083c1a8899a71e69a092b95aea5ba89e14062925468eceac7"}


def setup():
    ROOT.mkdir(exist_ok=True)
    for remote,digest in FILES.items():
        target=ROOT/Path(remote).name
        if valid(target,digest):
            continue
        temp=target.with_suffix(".part")
        print("Downloading",remote,flush=True)
        with httpx.stream("GET",BASE+remote,follow_redirects=True,timeout=180) as r:
            r.raise_for_status()
            with temp.open("wb") as f:
                for block in r.iter_bytes():
                    f.write(block)
        if not valid(temp,digest):
            raise RuntimeError("Model verification failed. Retry setup.")
        temp.replace(target)


if __name__=="__main__":
    setup()
    from backend.inference import classify
    print(classify("The replacement was approved.","The replacement was refused."))
