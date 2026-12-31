"""Local administrator utility. Never exposed through HTTP."""
import argparse
from backend.db import connect, initialize

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--to")
    parser.add_argument("--confirm-all", action="store_true")
    args = parser.parse_args()
    initialize()
    with connect() as conn:
        count = conn.execute("SELECT count(*) AS n FROM cases WHERE owner_id IS NULL").fetchone()["n"]
        print("Unassigned Phase 2 cases:", count)
        if args.to and args.confirm_all:
            user = conn.execute("SELECT id FROM accounts WHERE username=%s", (args.to.lower(),)).fetchone()
            if not user:
                raise SystemExit("Unknown account")
            print("Assigned:",conn.execute("UPDATE cases SET owner_id=%s WHERE owner_id IS NULL",
                                           (user["id"],)).rowcount)
