"""One document per process. Never execute content from uploaded files."""
import io
import os
os.environ["OMP_THREAD_LIMIT"] = "1"
import json
import subprocess
import sys
import pymupdf as pdf
from PIL import Image, ImageOps

MAX_PIXELS = 16_000_000


def ocr(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    result = subprocess.run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
                            input=buffer.getvalue(), capture_output=True, check=True, timeout=40)
    return result.stdout.decode("utf8").strip()


def extract(raw, kind):
    pages = []

    def add(method, text):
        text = text.replace("\x00", "").strip()
        pages.append(dict(number=len(pages)+1, method=method, text=text[:30000],
                          truncated=len(text)>30000))

    if kind == "pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError
        with pdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass or not 1 <= len(doc) <= 10:
                raise ValueError
            for page in doc:
                text = page.get_text("text", sort=True).strip()
                if text:
                    add("PDF text", text)
                else:
                    scale = min(3, 2900/max(page.rect.width,page.rect.height))
                    pix = page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csGRAY)
                    add("OCR", ocr(Image.frombytes("L",(pix.width,pix.height),pix.samples)))
    else:
        with Image.open(io.BytesIO(raw), formats=[kind.upper()]) as image:
            if image.width*image.height > MAX_PIXELS or getattr(image,'n_frames',1)>1:
                raise ValueError
            img = ImageOps.exif_transpose(image).convert("RGBA")
            white = Image.new("RGB",img.size,"white")
            white.paste(img,mask=img.getchannel("A"))
            add("OCR", ocr(white.convert("L")))
    return pages


if __name__ == "__main__":
    try:
        pages = extract(sys.stdin.buffer.read(), sys.argv[1])
        print(json.dumps(pages))
    except FileNotFoundError:
        sys.exit(3)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        sys.exit(4)
    except Exception:
        sys.exit(2)
