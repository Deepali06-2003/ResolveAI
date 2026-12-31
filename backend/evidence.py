import hashlib
import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile, Response
from psycopg.types.json import Jsonb
from .auth import identity
from .db import connect

evidence_router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["Evidence"])
LIMIT = 5 * 1024**2


def check_owner(conn, case_id, user):
    if not conn.execute("SELECT 1 FROM cases WHERE id=%s AND owner_id=%s",
                        (case_id,user["id"])).fetchone():
        raise HTTPException(404,"Unknown case")


def read_pages(raw, kind):
    try:
        run = subprocess.run([sys.executable,str(Path(__file__).with_name("extract.py")),kind],
                             input=raw, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise HTTPException(422,"Extraction timed out. Try a smaller file.")
    if run.returncode == 3:
        raise HTTPException(503,"Install Tesseract and restart the server.")
    if run.returncode == 4:
        raise HTTPException(422,"OCR failed. Check English language data or try a clearer image.")
    if run.returncode:
        raise HTTPException(422,"Check file format, password protection, page count or image size.")
    return json.loads(run.stdout)


@evidence_router.post("", status_code=201)
def attach(case_id: UUID, file: UploadFile, user=Depends(identity)):
    name = (file.filename or "").replace(chr(92),"/").split("/")[-1]
    kind = Path(name).suffix.lower().lstrip(".")
    if kind == "jpg":
        kind = "jpeg"
    if kind not in {"pdf","png","jpeg"} or not name.isprintable() or len(name)>200:
        raise HTTPException(415,"Choose a PDF, PNG or JPEG with a short filename.")
    raw = file.file.read(LIMIT+1)
    if not raw or len(raw)>LIMIT:
        raise HTTPException(413,"Choose a nonempty file up to 5 MiB.")
    digest = hashlib.sha256(raw).hexdigest()
    with connect() as conn:
        check_owner(conn,case_id,user)
        if conn.execute("SELECT 1 FROM evidence WHERE case_id=%s AND digest=%s",
                        (case_id,digest)).fetchone():
            raise HTTPException(409,"File already attached to this case.")
    expected={"pdf":"application/pdf","png":"image/png","jpeg":"image/jpeg"}[kind]
    declared=(file.content_type or "").split(";")[0].strip().lower()
    if declared not in ("","application/octet-stream",expected):
        raise HTTPException(415,"File type and extension disagree.")
    signatures={"pdf":b"%PDF-","png":b"\x89PNG\r\n\x1a\n","jpeg":b"\xff\xd8\xff"}
    if not raw.startswith(signatures[kind]):
        raise HTTPException(422,"The contents do not match the file extension.")
    pages = read_pages(raw,kind)
    with connect() as conn:
        check_owner(conn,case_id,user)
        row = conn.execute("""
            INSERT INTO evidence(id,case_id,filename,kind,digest,original,pages)
            VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (case_id,digest) DO NOTHING
            RETURNING id,filename,pages,created_at
        """,(uuid4(),case_id,name,kind,digest,raw,Jsonb(pages))).fetchone()
        if not row:
            raise HTTPException(409,"File already attached to this case.")
        return row


@evidence_router.get("")
def documents(case_id: UUID, user=Depends(identity)):
    with connect() as conn:
        check_owner(conn,case_id,user)
        return conn.execute("SELECT id,filename,pages,created_at FROM evidence WHERE case_id=%s ORDER BY created_at DESC",
                            (case_id,)).fetchall()


@evidence_router.get("/{document_id}/original")
def download(case_id: UUID, document_id: UUID, user=Depends(identity)):
    with connect() as conn:
        check_owner(conn,case_id,user)
        row = conn.execute("SELECT original,kind FROM evidence WHERE id=%s AND case_id=%s",
                           (document_id,case_id)).fetchone()
        if not row:
            raise HTTPException(404,"Unknown document")
        return Response(bytes(row["original"]), media_type="application/octet-stream",
                        headers={"Content-Disposition":f'attachment; filename="{document_id}.{row["kind"]}"',
                                 "X-Content-Type-Options":"nosniff"})
