# Local deployment and repository handoff

Run commands from the directory containing stack.py. Python 3.11 or 3.12, Docker Desktop or Docker Engine with Compose v2, and network access for the first image build are required. Use trusted synthetic files only.

## New checkout

```bash
python3 stack.py up --fresh
python3 stack.py ps --fresh
curl -fsS http://127.0.0.1:8000/ready
```

Open [the dashboard](http://127.0.0.1:8000). The first run creates a private .fresh-password and an isolated PostgreSQL volume. The same Compose project name is reused across versions, so --fresh can reconnect to a previous demo volume. Keep the matching password. Do not run two versions simultaneously.

## Existing installation

In the Phase 18 folder stop the API with `python3 stack.py down`. If you used --fresh, use `python3 stack.py down --fresh` instead, copy the hidden .fresh-password privately into the new folder before startup, and continue with --fresh for every command.

For the original shared database keep the Phase 6 folder and its .env. The launcher checks PHASE6_DIR, the Phase 12 pointer and the sibling ResolveAI-Phase6 directory. Back up any data you need before an upgrade. Run in the new directory without --fresh.

```bash
python3 stack.py up
python3 stack.py ps
```

The API joins the existing database network. Sign in again. To roll back, stop this API and restart the earlier folder in its original mode. No database schema change was added for this documentation release.

## Verify and troubleshoot

| Symptom | Check |
|---|---|
| Port already in use | Stop the previous app or set RESOLVE_PORT in a local .env using .env.example. Use that port in the URLs. |
| Startup fails | Run `python3 stack.py logs --fresh` for the isolated demo or omit --fresh for the shared database. Check the build output for model downloads. |
| API responds but search fails | Open [/ready](http://127.0.0.1:8000/ready) and inspect database, embeddings and OCR. [/live](http://127.0.0.1:8000/live) only checks responsiveness. |
| Old login fails | Check the selected database mode. A restart can invalidate browser sessions. Do not remove volumes to fix a login issue. |
| Ollama unavailable | Leave the model option off or use the [native Python instructions](guide.md#alternative-native-python-setup-on-macos) with Ollama on the same host. |
| Requests throttled | Respect Retry-After. The local limiter counts successful sign-ins too. |

Run tests on the isolated demo. Keep the stack running until the benchmark report is copied out.

```bash
python3 stack.py test --fresh
python3 stack.py benchmark --fresh
python3 stack.py down --fresh
```

## GitHub setup

Use the extracted project directory as the repository root so README.md and .github are at the top level. For a new local repository, run the following, then review the staged file list before committing.

```bash
git init -b main
git add .
git diff --cached --name-only
```

Keep credentials, model caches, private evidence, exports and database dumps out of Git. The bundled sample files, screenshots and example results are fictional. After reviewing, commit locally with `git commit -m "Document ResolveAI evidence review and evaluation"`. Select your repository visibility and distribution terms before publishing. No license or remote has been chosen for you.

The [Actions workflow](../.github/workflows/ci.yml) builds an isolated stack, verifies readiness, runs tests and uploads a benchmark on pushes and pull requests. Manual runs can also export a tested image. It does not deploy a live service. The local verification of this release used native PostgreSQL, pgvector and Chromium. Docker and hosted Actions remain unverified.
