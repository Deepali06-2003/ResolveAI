"""Request metadata only. Route templates exclude case identifiers."""
import json
import logging
import shutil
import time
from uuid import uuid4
from datetime import datetime, timezone
from fastapi.responses import JSONResponse
from . import db
from .embeddings import encoder

logger=logging.getLogger("resolve.requests")
logger.setLevel(logging.INFO)
logger.propagate=False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


async def observe(request,call_next):
    started=time.monotonic()
    rid=uuid4().hex
    status=500
    event=None
    try:
        response=await call_next(request)
        status=response.status_code
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Request-ID"]=rid
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        path=request.url.path.rstrip("/")
        if status==429:
            event="throttled"
        elif status==413:
            event="size_rejected"
        elif path in ("/auth/login","/auth/register","/auth/logout","/auth/logout-others"):
            event=path.split("/")[-1]+("_ok" if status<300 else "_failed")
        elif status in (401,403):
            event="access_denied"
        elif path.endswith("/evidence") and status in (415,422):
            event="upload_rejected"
        return response
    finally:
        logger.info(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(),
            security_event=event,request_id=rid,method=request.method,status=status,
            route=getattr(request.scope.get("route"),"path","unmatched"),
            elapsed_ms=round((time.monotonic()-started)*1000,2))))


def live():
    return {"status":"alive"}


def ready():
    checks={"database":False,"embeddings":False,"ocr":bool(shutil.which("tesseract"))}
    try:
        with db.connect() as conn:
            conn.execute("SET LOCAL statement_timeout = '2s'")
            conn.execute("SELECT embedding FROM passages LIMIT 1")
            checks["database"]=True
    except Exception:
        pass
    try:
        encoder()
        checks["embeddings"]=True
    except Exception:
        pass
    ok=all(checks.values())
    return JSONResponse({"status":"ready" if ok else "unavailable","checks":checks},200 if ok else 503)
