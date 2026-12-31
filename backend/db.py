import os
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from .rules import review

ROOT = Path(__file__).resolve().parent.parent


def connect():
    options = dict(row_factory=dict_row, connect_timeout=4)
    if os.getenv("DATABASE_URL"):
        return psycopg.connect(os.environ["DATABASE_URL"], **options)
    pointer = ROOT / ".phase6"
    file = (Path(pointer.read_text().strip()) if pointer.is_file() else ROOT.parent / "ResolveAI-Phase6") / ".env"
    if not file.exists():
        raise HTTPException(503, "Start the database with python setup_db.py")
    password = file.read_text().strip().removeprefix("POSTGRES_PASSWORD=")
    return psycopg.connect(host="127.0.0.1", port=55436, user="resolve",
                           dbname="resolve", password=password, **options)


def initialize():
    with connect() as db:
        db.execute((ROOT / "backend/schema.sql").read_text())
    checkpoint_setup()


def history(db, case_id, owner):
    rows = db.execute("SELECT * FROM reviews WHERE case_id=%s AND EXISTS (SELECT 1 FROM cases WHERE id=case_id AND owner_id=%s) ORDER BY revision DESC",
                      (case_id, owner)).fetchall()
    if not rows:
        raise HTTPException(404, "Unknown case")
    return rows


def save(case, owner, case_id=None):
    with connect() as db:
        if case_id is None:
            case_id = uuid4()
            db.execute("INSERT INTO cases(id,owner_id) VALUES (%s,%s)", (case_id,owner))
            revision = 1
        else:
            # Serialize concurrent writes to the same case.
            if not db.execute("SELECT id FROM cases WHERE id=%s AND owner_id=%s FOR UPDATE", (case_id,owner)).fetchone():
                raise HTTPException(404, "Unknown case")
            revision = db.execute("SELECT max(revision)+1 AS n FROM reviews WHERE case_id=%s",
                                  (case_id,)).fetchone()["n"]
        return db.execute("""
            INSERT INTO reviews(case_id,revision,delivery,complaint,days,count_delivery,
                                reason,result,rule_version)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'timing-v1') RETURNING *
        """, (case_id, revision, case.delivery, case.complaint, case.days,
              case.count_delivery, case.reason, Jsonb(jsonable_encoder(review(case))))).fetchone()


def checkpoint_setup():
    from langgraph.checkpoint.postgres import PostgresSaver
    with connect() as conn:
        conn.autocommit=True
        if not conn.execute("SELECT 1 FROM setup_history WHERE task='langgraph-v1'").fetchone():
            PostgresSaver(conn).setup()
            conn.execute("INSERT INTO setup_history(task) VALUES ('langgraph-v1') ON CONFLICT DO NOTHING")
