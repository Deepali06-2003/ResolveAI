CREATE TABLE IF NOT EXISTS cases (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cases_recent ON cases(created_at DESC);
CREATE TABLE IF NOT EXISTS reviews (
    case_id uuid REFERENCES cases(id) ON DELETE CASCADE,
    revision integer CHECK (revision > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    delivery date,
    complaint date,
    days integer CHECK (days BETWEEN 1 AND 365),
    count_delivery boolean NOT NULL,
    reason text NOT NULL CHECK (reason IN ('late','other','unknown')),
    result jsonb NOT NULL,
    rule_version text NOT NULL,
    PRIMARY KEY (case_id, revision)
);

CREATE TABLE IF NOT EXISTS accounts (
    id uuid PRIMARY KEY,
    username text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE cases ADD COLUMN IF NOT EXISTS owner_id uuid REFERENCES accounts(id);
CREATE INDEX IF NOT EXISTS cases_owner ON cases(owner_id);
CREATE TABLE IF NOT EXISTS sessions (
    id uuid PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence (
    id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    filename text NOT NULL,
    kind text NOT NULL,
    digest text NOT NULL,
    original bytea NOT NULL,
    pages jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(case_id,digest)
);

CREATE TABLE IF NOT EXISTS field_snapshots(
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    data jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS snapshot_latest ON field_snapshots(case_id,id DESC);

CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS passages(
    evidence_id uuid NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    page_number integer NOT NULL,
    position integer NOT NULL,
    passage text NOT NULL,
    method text NOT NULL,
    model text NOT NULL,
    embedding vector(384) NOT NULL,
    PRIMARY KEY(evidence_id,model,page_number,position)
);
CREATE TABLE IF NOT EXISTS setup_history (
    task text PRIMARY KEY,
    completed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS case_workflows (
    id uuid PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    owner_id uuid NOT NULL REFERENCES accounts(id),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workflows_recent ON case_workflows(case_id,created_at DESC);

CREATE TABLE IF NOT EXISTS evaluations (
    id bigserial PRIMARY KEY,
    case_id uuid NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    owner_id uuid NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    run_id uuid UNIQUE REFERENCES case_workflows(id) ON DELETE CASCADE,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    operation text NOT NULL,
    outcome text NOT NULL,
    elapsed_ms double precision NOT NULL,
    passages integer,
    verdict text,
    strategy text,
    rating text,
    rated_at timestamptz
);
CREATE INDEX IF NOT EXISTS evaluations_recent ON evaluations(owner_id,id DESC);
