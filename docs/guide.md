# ResolveAI user guide
Local English evidence extraction for saved cases. Use fictional, trusted files only. Keep the API bound to localhost. This demo has no malware scanning, hardened parser sandbox, upload gateway or production storage quota.

## Phase 18 · Sessions and request controls

Follow the upgrade instructions below. After signing in, open Sessions in the header. Sign in from another browser window using the same fictional account and reopen Sessions. Sign out other sessions revokes the other database sessions. The current session stays signed in. Revoked sessions lose access on the next authenticated request. Already displayed pages and downloaded files remain visible. Session entries expire after 30 minutes and can outlast a closed window or an API restart.

### Local defaults

- The API accepts 240 requests per peer address per rolling minute. Health endpoints are exempt. Login and registration share a 20-request limit per peer. Each normalized username has five login attempts per minute including successful logins. HTTP 429 includes Retry-After in seconds. A shared Docker gateway may group clients under one address.
- The limiter stores up to 4096 keys in memory. Restarting resets the counters. Separate workers have independent counters. These limits are for the single-process demo.
- POST, PUT, PATCH and DELETE bodies are buffered up to 64 KiB, or 6 MiB for an evidence upload including multipart overhead. The individual file limit remains 5 MiB. The guard checks the actual received byte count, including streamed requests.
- Uploads must match the extension, supported declared media type and file signature. Missing and generic binary declarations are accepted if the other checks pass. Existing parser checks still apply. Only upload trusted fictional samples. This demo has no malware scanner or hardened parser sandbox.
- Look for security_event in the JSON request logs to review sign-ins, sign-outs, access denials, throttling and rejected uploads. The event labels omit submitted credentials, file names and request bodies. No separate durable security log is configured.

Use python -m unittest -v tests.test_guard in a configured native test environment or python3 stack.py test --fresh in a running isolated demo. Test fixtures reset request counters between independent cases. The integration tests cover a 429 response, expiry of the rolling window, streamed and declared sizes, mismatched file metadata, security response headers and revocation.

## Performance and feedback

Use the upgrade instructions below and keep the existing database. Startup adds an evaluations table and owner index. There is no backfill. Open a case with samples/invoice.pdf and start a new review for order 1024. Under the planner, rate the recommendation. Saving another rating replaces the first one. Feedback is separate from workflow approval and does not train or alter the model.

Ask “How much did I pay?” and “What is the warranty period?” Open Performance and select Evidence gaps. The second question may retrieve a passage even though the answer is unsupported. Expand a row to see the original request outcome. Open current case loads the latest saved state if the case is in the recent 50. Refresh updates the dashboard.

The dashboard summarizes up to 200 recent question and workflow start events combined, newest first. Latency covers server-side handler execution including retrieval and database work, excluding metrics writes, transport and browser rendering. Median and nearest-rank p95 include failed calls. Retrieval counts reflect returned passages, including extra context. Use the labeled Phase 12 benchmark for Precision@K and recall.

Only authenticated requests reaching these two handlers for owned cases are tracked. Ratings apply to the recommendation on a current, unchanged Phase 17 run. History records the start outcome rather than later approval changes. The evaluation table stores IDs, timestamps, durations, counts, labels and ratings without question text, uploaded content or generated answers. The dashboard limit does not delete older rows. Records are removed with their cases. Recording is best effort, so database outages may leave gaps.

## Compare resolution options

Use the upgrade instructions below. Start a new review to enable the planner. Existing saved plans retain their original contents. For a demo, save a fictional case and upload samples/invoice.pdf. Choose order 1024, Damaged product and Declined. Start review. Compare next steps shows missing evidence first and holds the senior review option until the evidence checklist is complete and conflicting or insufficient answers have been addressed.

The new LangGraph node uses deterministic rules. It checks source verification, contradictions, question support, checklist gaps and the seller reply you select. The reply is a user assertion. Waiting and overdue are manual choices. The planner does not calculate legal deadlines, estimate success, schedule reminders or contact a seller. A hold applies to strategy selection only. Existing document types remain available for manual review after approval.

Select an available strategy and approve. Reopen the case to check your selection. The approved option sets the initial document type or request. Choose Case report to download its rationale and follow-up plan. Changing the document request does not change the approved strategy. Review JSON includes the alternatives. Start a new review after adding a reply or changing the category. Save the previous JSON first if needed.

## Prepare an order-specific document

Start a case, save it and upload samples/invoice.pdf. Under Case workflow choose order 1024, start a review and inspect the sources. Approve the plan. In Prepare correspondence select a complaint letter, escalation email or case report. Select the request, review the entire preview, tick the approval box and download. The two messages are editable UTF-8 text files. The PDF contains extracted evidence, source pages, checklist gaps and recommended next steps.

Documents use deterministic templates populated from the approved workflow. No extra model is needed. Approval of the plan is stored. Document confirmation applies to a single download and is not a signature or an audit record. Changing the selection clears the checkbox. The server rechecks ownership, active run, version, approval and preview fingerprint. A saved revision, new upload or changed field snapshot requires a fresh review. No seller is contacted and no documents are attached automatically.

Review every extracted field against the source. Only pages with a unique matching order ID are used. A message may quote a filename. Remove private details and add contact information yourself before sharing. Recommendations are based on the chosen workflow category. If you switch from a general inquiry to a refund and need the refund checklist, start a new workflow with the refund category.

## Dashboard walkthrough

Stop the Phase 19 API with python3 stack.py down in the old folder. Keep the original database and all previous project folders. The new launcher uses the same Compose project names to preserve access. If your old installation used --fresh, stop it with down --fresh, copy the hidden .fresh-password file into the new folder before first startup and continue using --fresh. Keep that file private. For the normal installation use python3 stack.py up in Phase 20. The Phase 12 pointer remains the fallback for finding Phase 6.

1. Sign in. Overview summarizes the latest 50 saved cases ordered by their last saved revision. The counters show cases, documents, pages and workflow runs. Timing findings use the latest saved review. Evidence percentage counts cases with one or more files.
2. Select New case, review the sample dates and save. Attach samples/invoice.pdf under Evidence. Run Start review and open Timeline. The timeline lists uploads and revisions newest first, followed by the steps of the latest workflow in execution order.
3. Choose Overview. Click a finding or With files to narrow the list. Search by case ID or finding. Reset clears both filters. Totals always refer to the entire recent set.
4. Open a row to resume that case. Save changes before switching cases. Reload and sign back in to see changes made in another session. On small screens swipe the navigation bar horizontally for additional sections.

The dashboard uses the signed-in account and includes no fabricated activity. Only use synthetic records for demonstrations.

## Docker Desktop on macOS

Stop the old FastAPI server. Place this folder beside ResolveAI-Phase12 and ResolveAI-Phase6. In the new folder run the following commands with Python 3.11 or 3.12 and Docker Desktop running.

    python3 stack.py up
    python3 stack.py ps
    curl -f http://127.0.0.1:8000/ready

Open http://127.0.0.1:8000 and sign in again. The first build downloads dependencies, English Tesseract and both checksum-verified ONNX models. Standard features run locally. The optional Ollama integration targets loopback and needs the native setup below when Ollama runs on your Mac.

The default command starts the original Phase 6 db service and attaches the new API to its existing Compose network. It reads the Phase 12 .phase6 pointer or looks for the sibling Phase 6 folder. Set PHASE6_DIR to its absolute path for a custom location. Keep the old .env file, volume and directory. Startup initializes the existing schema. Back up important data first. To stop only the new API use python3 stack.py down. To revert, start the native Phase 12 server again.

### Separate demo with a new login

Stop any server using port 8000. With --fresh the application and database run together on a separate network. Keep .fresh-password with this local installation for subsequent starts. A named volume preserves data across down and up. Tests use the separate demo only.

    python3 stack.py up --fresh
    python3 stack.py test --fresh
    python3 stack.py benchmark --fresh
    open results/report.html
    python3 stack.py logs --fresh
    python3 stack.py down --fresh

Use the same mode flag for each command. Avoid removing volumes. Copy .env.example to .env for an optional RESOLVE_PORT or a locally generated RESOLVE_JWT_SECRET of 32 random bytes or more. Without a fixed secret, restart requires signing in again. Keep secrets out of Git and avoid sharing expanded Compose configurations.

### Operations

The API uses a non-root process with a read-only filesystem and temporary storage. The /live endpoint checks process responsiveness. /ready checks the passages table, MiniLM initialization and presence of the Tesseract executable. Missing prerequisites return 503. /health retains the earlier database check. The JSON request logger writes method, route template, status, elapsed time and a generated ID also returned as X-Request-ID. Review diagnostic output before sharing logs. Run python3 stack.py logs to troubleshoot startup.

### GitHub Actions

Commit the full folder contents including .github/workflows/ci.yml at the repository root. Push and pull request runs build the image, launch isolated services, check readiness, run the test suite and upload the benchmark. A manual workflow run also exports the tested image as a short-lived artifact. Download and unpack that artifact and run docker load -i resolveai-image.tar.gz on a compatible Linux Docker host to import it. No registry publishing or automatic cloud deployment is configured. The app is a local portfolio demo for fictional records.

## Alternative native Python setup on macOS
Stop the Phase 19 application with Control+C. Keep the old folders and their hidden configuration files. Keep Docker Desktop running. Place ResolveAI-Phase20 beside ResolveAI-Phase6 and ResolveAI-Phase12. Open the Phase 20 folder in VS Code with Python 3.11 or 3.12. If Tesseract is missing and Homebrew is available, run brew install tesseract. Confirm eng is listed.

    tesseract --list-langs
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python setup_db.py
    python setup_model.py
    python -m unittest -v
    python -m uvicorn app:app --reload --no-access-log --no-proxy-headers

The upgrade uses the original Phase 6 Compose directory, its .env and port 55436. Keep that folder. The script saves the path in .phase6, copies verified cached MiniLM files if present and initializes the existing schema. The two versions share data. Only run one web server at a time. If the previous directory has another name use python setup_db.py "/full/path/to/ResolveAI-Phase6". For an external development installation keep DATABASE_URL pointed to the existing Phase 6 pgvector database. Do not start a second Compose project from the new directory.

## Phase 12 · Reproduce the evaluation

Open example_results/report.html for the included run. To run it again, activate the environment above and install dependencies and MiniLM. The benchmark requires no account, Docker, private case data or Ollama.

    python benchmark.py
    open results/report.html
    python -m unittest -v tests.test_benchmark

Use --out run2 for a separate output directory. The default overwrites results/report.html and results/metrics.json. Use --repeats 10 for more timing samples. The JSON includes raw timings, model identifier, dataset hash, all rankings, answer decisions and expected labels.

### Method

benchmark_cases.json contains three synthetic cases with eight short passages each. Each question lists its relevant passage IDs and expected distinct answer values. Each draft lists the zero-based question index, candidate text and expected support. These are developer-authored regression examples using familiar templates. Use an independently labeled set before claiming generalization.

Both methods embed the same questions with MiniLM. Dense search sorts by dot product of normalized vectors. Hybrid uses the application ranker with lexical matching, reciprocal rank fusion and reranking. Each case is scored separately with stable input-order ties. The report averages over questions, excluding six without a relevant passage from retrieval metrics. Precision divides hits by K. Recall divides hits by the number of relevant passages. MRR averages reciprocal first-hit rank across the entire ranking.

The Phase 11 answer function examines all hybrid-ranked passages as in the app. It can therefore answer correctly even when the first hit is poor. Exact checks require the expected status, all expected values and a relevant source for each. Six abstentions and four conflicts count toward 31 questions. Draft decisions are scored separately. The included run rejected two correct paraphrases. Adding paraphrases to an evaluation set is useful for tracking false rejections.

Timings use warm local CPU inference and precomputed passage embeddings. Each ranker encodes the query independently. Execution order alternates. Median and nearest-rank p95 pool five trials per question. Hybrid response timing includes ranking and rule-based answer extraction. This excludes OCR, database, HTTP, model loading, generation and UI. Machine speed and package versions may change results.

### Interview summary

Built a reproducible evaluation suite for dense and hybrid retrieval across 31 synthetic questions. Hybrid improved Precision@1 from 56% to 64% while Recall@3 fell from 82% to 78%. Evaluated 20 draft decisions and identified two false rejections.

## Phase 11 • Check a draft

1. Log in, save a new fictional case and upload samples/invoice.pdf. Open Ask about this case. Leave Ollama off.
2. Ask “How much did I pay?” and type “You paid INR 2499. The seller approved a refund.” in the optional draft box. Press Ask ResolveAI. The first claim passes and the second fails. Only the extracted amount appears in the answer. Expand invoice.pdf to inspect the quoted line.
3. Remove the second sentence and repeat. Expect Draft matched. Replace INR with USD and expect Draft withheld.
4. Clear the draft. Ask “What is the warranty?” to see Insufficient evidence. Upload samples/conflicting-delivery.pdf and ask “When was it delivered?” to compare the conflicting dates.
5. Start a new Case workflow to include validation in its saved retrieval result and JSON export. Older runs retain their original results. The manual draft box is only for Ask.

### What the check means

POST /cases/{case_id}/ask accepts an optional candidate string of up to 400 characters. Typed text takes precedence over generation. The validation object shows the field, verdict, claim numbers, decisions and supporting sources. Each distinct value keeps its first matching passage. Select a single order first if prompted.

The checker handles one field per question. It uses exact extracted lines and a small set of English templates for amounts, dates, product names, identifiers and reporting windows. Use one sentence per claim. A failed check can mean an unfamiliar paraphrase. A match means agreement with extracted text. OCR, source errors and misleading context can still cause wrong answers. This does not measure real-world accuracy, assess document authenticity or verify arbitrary prose. Source verification in the workflow checks where text came from. Approval is still a human decision.

Run python -m unittest -v tests.test_validation for the focused checks.

## Phase 10 walkthrough
The upgrade creates case_workflows and LangGraph checkpoint tables on your existing pgvector database. The database role needs permission to create tables and indexes. The installer reuses cached files from Phase 6 and Phase 12. For a nonstandard layout, pass the Phase 12 folder with its .phase6 pointer to python setup_db.py. Use Python 3.11 or 3.12 and a dedicated local development database. Only use fictional data. Keep LangSmith tracing disabled. The optional NLI test skips if its model is absent.

1. Sign in at http://127.0.0.1:8000. Save a new case and upload samples/mixed.pdf. Review only pages with one recognized order ID. Pages missing an ID or containing multiple IDs cannot be automatically linked.
2. In Case workflow select 1024. Leave both optional model boxes unchecked. Enter “Why was the replacement rejected?” and start the review. The sample should show 80 points of coverage, a timeline conflict and a payment-proof request. Open a source button and compare the text to the original.
3. Leave the run awaiting review. Stop FastAPI with Control+C, restart with python -m uvicorn app:app --reload --no-access-log --no-proxy-headers and sign in again. Open the saved case. The latest plan should return with the same ID. The login token is separate from the workflow checkpoint.
4. Approve the proposed actions, or add a note and return for revision. Both are local decisions. No complaint is filed and no seller is contacted. Download the JSON to keep a copy. To revise a returned plan, update evidence and start another run.
5. Test staleness by starting another run, then adding samples/payment.pdf before approval. Reload the workflow. The old plan should be marked outdated. Start again to review the INR 200 discrepancy. Adding proof can complete the checklist while leaving two timing and payment concerns.

## Workflow design
LangGraph StateGraph coordinates typed shared state and LangChain tools. The document step selects existing OCR pages. It does not process uploaded files a second time. Extraction, audit, coverage and retrieval are bounded workers. A supervisor orders the audit and checklist tools, and both must run. Verification checks normalized quotes and retrieved text against the selected pages. It does not establish factual truth. The decision gate rejects approval if the reference check fails.

The default path uses rules. With local Ollama enabled, qwen2.5:1.5b can select the first tool and propose an answer with quotes. The two supported first tools are allowlisted. An invalid planner response falls back to a fixed order. Optional NLI is independent. All routes require the same human decision. This is a supervised workflow, with no autonomous submission or external actions.

| Route | Condition |
|---|---|
| Investigate | A rule conflict, NLI contradiction, unsupported or conflicting answer, or failed reference check |
| Collect | No investigation trigger and checklist coverage below 100 |
| Summarize | Neither of the above |

Phase 10 uses uploaded text, including any OCR mistakes. Manual field corrections remain separate. Review notes are stored as local data. The chosen category is specific to this run. Always confirm the order and original pages independently. Turning on optional Ollama sends the question and selected passages to the local Ollama process.

## Authenticated API
- GET /cases/{case_id}/workflows returns selectable orders and the latest run for that case.
- POST /cases/{case_id}/workflows accepts {"order":"1024","question":"How much did I pay?","category":"auto","use_llm":false,"nli":false}.
- POST /cases/{case_id}/workflows/{run_id}/decision accepts {"decision":"approve","note":"Source pages checked"} or {"decision":"return","note":"Please verify the payment receipt"}.

PostgresSaver persists graph state using a server-generated thread ID. The graph pauses with interrupt and resumes via Command. The database transaction commits at the review pause or after a decision. Failure before a pause can require a new run. Each case has one active plan, including multi-order cases. A new run supersedes the old one. Only the latest plan is exposed through the UI. Changing the case revision, evidence set or confirmed field snapshot invalidates pending approval. A case row lock serializes decisions. Duplicate submissions are rejected. Checkpoint tables retain prior run data including excerpts. There is no automatic retention or erasure policy in this local demo. Use development data only.

## Phase 9 walkthrough
The default setup looks for the Phase 12 .phase6 pointer and reuses the original database and verified local model files. Pass your previous directory explicitly if needed, e.g. python setup_db.py "/path/to/ResolveAI-Phase12". The Phase 8 NLI model is optional. Run python setup_nli.py if you want it and the files were not cached. Without it one NLI test is skipped. Ollama is optional.

1. Sign in at http://127.0.0.1:8000, save the sample as a new case and upload samples/mixed.pdf. Choose Check completeness. The automatic damaged-product checklist scores 80 for order 1024. Expand a match to see its source page.
2. Add incomplete-payment.pdf and run again. The receipt lacks a usable amount, so the payment requirement earns 10 of 20 points. Total 90.
3. Add payment.pdf and repeat. The full receipt brings the checklist to 100. The INR 200 discrepancy and the timing conflict remain open. Run Check for contradictions for details. For a separate matching example use matching-payment.pdf instead of payment.pdf in a different case.
4. Upload other-order.pdf. Order 8091 now has its own card, leaving 1024 unchanged. Select one order, switch its complaint type, then download the JSON checklist. The override applies only to that request. Switching orders resets automatic detection. Do not interpret changes between different checklists as improvement.
5. In a separate case try refund-request.pdf. It should identify a refund request. The document omits the invoice and payment proof.

## Scoring and interpretation
GET /cases/{case_id}/coverage?category=auto requires the case owner's bearer token. Optionally add &order=1024. Valid categories are auto, damage, refund, billing, delivery and general. The report is computed from the current uploaded text without writing to the case or changing any Phase 8 findings. Excluded pages are shown at case level even in a single-order report. Store exported files privately.

| Checklist | Demo weights in points |
|---|---|
| Damage | Invoice 25, delivery date 15, dated damage message 25, reporting policy 15, payment receipt 20 |
| Refund | Invoice 15, receipt 25, dated refund request 25, seller response 20, refund policy 15 |
| Billing | Invoice 30, receipt 35, dated billing complaint 20, seller response 15 |
| Delivery | Invoice 20, receipt 15, shipment record 30, dated delivery complaint 20, seller response 15 |
| General | Invoice 25, receipt 25, dated complaint 25, seller response 25 |

Each requirement uses its strongest match only. Present earns its full weight, partial earns half, missing earns zero. A single page can support multiple distinct requirements. Actions prioritize conflicting evidence and the largest remaining point gaps. The weights and partial-credit rule are illustrative engineering choices. They have not been validated against real disputes.

Automatic category selection relies on English keyword patterns. Multiple or absent signals lead to general coverage. Each page must contain one recognized order ID. Pages without one or with multiple IDs are excluded. Relevance means a match to the selected order and a checklist rule. Text flags check sparse, garbled or truncated text. No image forensics, proof of payment verification or authenticity checks are performed. A sequence of numbers on a damaged scan can still be misread. Coverage counts recognized evidence and cannot estimate the probability of success. Use the links to examine source pages. Phase 8 rule conflicts are shown separately. Optional NLI predictions remain in the dedicated contradiction report.

## Phase 8 demo
The setup_nli.py step downloads an optional quantized model and tokenizer (about 84 MB). Skip it for rules only. One live model test then skips. The other checks do not depend on Ollama. For a custom path, pass your existing Phase 6 folder or Phase 7 folder containing its .phase6 pointer to setup_db.py. Do not delete the older Compose project.

1. Open http://127.0.0.1:8000, sign in and save a new fictional case. Upload samples/mixed.pdf, payment.pdf, decision.pdf and other-order.pdf from samples, one at a time.
2. In Check for contradictions enable NLI if installed and click Run evidence checks. Expand a source to compare its quote with the extracted page. Click Download report for a JSON snapshot. The report is computed on request from uploaded text. It does not update the saved review.
3. Order 1024 has a candidate report on 12 December 2026 following delivery on 10 December. The example rule gives an inclusive deadline of 17 December. Confirm the initial report and policy version before acting. The invoice shows INR 2499 and the receipt INR 2699. A difference warrants checking adjustments. Order 8091 is assessed separately.
4. Add conflicting-delivery.pdf last. Run again. The 10 and 11 December dates should cause the deadline to be withheld. If both dates already exist, start with another case for the first demo.
5. In Ask about this case, try “How much did I pay?” With multiple recognized order IDs the assistant requests one. Include the correct order number to restrict retrieval. The original raw semantic search and field review remain case-wide.

## Checks and limits
GET /cases/{case_id}/audit?nli=true requires the account token. Omit the query parameter for rules only. Each finding includes the order, check type, status, message and source records. The JSON export contains evidence extracts. Store it privately. This feature introduces no new database tables.

- Pages require exactly one recognized order ID for the comparison report. Excluded pages are listed. The ID is not proof of identity. Different merchants may reuse numbers. OCR and unrecognized ID formats may affect grouping.
- Dates come from uploaded text. The rules calculate a candidate calendar deadline only for one delivery date, one possible report date and one supported window anchored after delivery. Business days, conflicting dates and missing evidence need review. The rules do not establish legal rights or independently verify policy versions.
- Invoice and receipt roles are inferred from labels, not filenames. Decimal comparison requires a single distinct amount per side with the same recognized currency. Split payments and different currencies require review. A difference does not prove overcharging.
- Optional local natural language inference uses cross-encoder/nli-MiniLM2-L6-H768 via ONNX Runtime. Source: https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768 . The installer checks pinned weights and tokenizer. The app selects sentences mentioning a replacement, refund or exchange decision, then compares same-topic pairs across different documents within one order. At most 24 candidate statements per order and 8 pairs per request are considered. The first statement is the premise. A model score describes the relation between two strings, not the probability that a company acted incorrectly. A later reversal could explain opposite wording.
- Model outputs appear separately from rule conflicts. Unflagged cases may still contain inconsistencies. The example checks are functional tests, not an accuracy benchmark.

## Phase 7 answer checks
Sign in at http://127.0.0.1:8000 and open a case with just samples/mixed.pdf attached. Under Ask about this case, leave Ollama unchecked. Each answer uses document evidence, independent of manually edited review fields.

1. Ask “How much did I pay?” Expect INR 2499. Open source [1] and verify the invoice on page 1.
2. Ask “Why was my replacement rejected?” Expect the seller's late reporting explanation from page 2. This does not decide whether the seller was correct.
3. Ask “What is the warranty period?” Expect insufficient evidence. The seven-day damage reporting policy is a different field.
4. Add samples/conflicting-delivery.pdf to this same fictional case. Ask “When was it delivered?” Expect a conflict between 10 and 11 December. The citations refer to separate files.

## Optional local generation
Install and start Ollama on the same computer as FastAPI. Run ollama pull qwen2.5:1.5b once, then select Use local Ollama to request a draft. Model weights are separate. The application sends your question and one matching passage to the local chat endpoint at http://127.0.0.1:11434/api/chat. Use synthetic files. No token or external chat API is configured. If Ollama is unavailable the answer falls back to local rules. Ask results are transient. Case workflow saves the answer and validation report with its checkpoint.

The model must cite the complete supporting line from the selected passage. Invalid quote IDs, partial lines and unsupported claim forms suppress the draft. Inspect the original document even if the draft passes.

## Hybrid retrieval
POST /cases/{case_id}/ask accepts {"query":"How much did I pay?","limit":5,"use_llm":false}. The original /search route still provides dense retrieval for comparison. The answer route scores all current passages in a single authorized case, suitable for small local demonstrations.

1. MiniLM and pgvector rank by cosine similarity. BM25 uses k1=1.5, b=0.75 and case-local document frequencies. Identifier tokens such as INV-2401 retain their hyphen.
2. Reciprocal rank fusion sums 1/(60 + rank) across the two rankings. Zero keyword matches contribute no lexical vote.
3. A heuristic reranker adds 0.012 times cosine similarity, 0.006 times query term coverage and 0.05 for matching all numeric identifiers when present. These are demo weights. None is a confidence probability.
4. Rules match one question type against the extracted evidence. Values are grouped before display to reveal potential disagreements. The engine moves cited passages first. It can return extra sources to substantiate conflicts or drafts. Bracket labels refer to the cards in the current response. Use Show source page for the full extracted page.
5. For different orders, an incomplete page or an unrecognized question, verify results against originals. Differing values can refer to separate transactions. The system cannot infer all relationships across documents.

### How retrieval works
- setup_model.py downloads a pinned tokenizer and quantized ONNX weights (about 23.5 MB total), verifies their SHA-256 checksums, then runs a local CPU smoke test. The initial download requires internet when the cached files are absent. Re-run it if interrupted. Keep the .models folder. The ZIP contains the downloader only.
- Model source: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 . The app uses ONNX Runtime, the tokenizer, attention-masked mean pooling and L2 normalization. One 384-dimensional vector represents each passage. No third-party API receives queries or documents.
- Each page is split into windows of up to 160 wordpiece tokens, stepping by 128 to retain 32 tokens of overlap. Windows never cross page boundaries. Page numbers start at one. OCR errors and prior truncation can affect matches.
- POST /cases/{case_id}/index optionally precomputes missing passages. POST /cases/{case_id}/search automatically indexes new files and accepts a JSON body like {"query":"How much did I pay?","limit":5}. The limit is 1–10. The search interface returns source text and the exact page for inspection.
- The database uses pgvector cosine distance via <=>. Queries require an authenticated owner and filter by case, owner and model. Ranking is exact within the case. Similarity is 1 minus cosine distance. A weak result can still rank first when nothing is relevant. The dense endpoint returns passages only.
- Embeddings are cached per document and model version. Query vectors are computed on demand. Changing the model or chunking scheme requires a new model key. This small-case demo indexes synchronously.

## Two-minute demo
1. Sign in at http://127.0.0.1:8000 and save the example or open an existing case.
2. Under Evidence choose samples/mixed.pdf. Click Upload and extract text. Page 1 should show invoice INV-2401 from the embedded text. Page 2 should show the support conversation for order 1024 via OCR. Compare every date with the original. The separate invoice.pdf and support.png are also available.
3. Download the original, sign out and sign in again. Reopen the same case. Its attachments are shared across revisions. Each case is independent.
4. Try attaching the identical file again. The API should return 409. A second user should have no access to these records.

## Confirm the extracted values
Open a saved case with samples/mixed.pdf. Under Check extracted fields, expand View source for the first complaint date. The date on page 2 comes from a support message, so verify that this really was the first complaint. Confirm only the values you trust. Clear fields that are uncertain. Use ISO dates, decimal amounts without currency separators and a three-letter currency code.

Confirm selected fields stores a new snapshot in PostgreSQL. Download JSON includes the case ID, timestamp, values, page references and evidence IDs. Corrected values that do not match a suggestion have an empty source list. Copy to review replaces the dates, days and reason in the current form. It clears missing values and retains the counting checkbox. Check the counting rule before clicking Review evidence and Save revision. Closing the tab discards unconfirmed edits.

Try samples/conflicting-delivery.pdf in the same fictional case. The previous confirmation becomes stale. Recheck all fields, including previous corrections, before saving again. Two delivery dates should appear. The application does not decide which is correct. Each confirmation replaces the current selection but previous snapshots remain in the database.

## Field extraction design
GET /cases/{case_id}/fields returns candidates with original snippets, the evidence list and latest snapshot. POST accepts values, document_ids and the previous snapshot ID (null for the first confirmation). Case ownership is verified on both paths. Changed evidence or an outdated snapshot ID returns 409. All field values are strings to preserve leading zeroes and decimal amounts.

backend/entities.py uses English labels and regular expressions for rule-based entity recognition. It handles the supplied templates, dates like 12 December 2026 or 2026-12-12 and selected amounts. Ambiguous numeric dates are skipped. Dollar signs alone do not establish currency. Page text can be wrong. A label or date pattern does not verify a document or prove that it belongs to this order. The case may contain multiple orders. Always reconcile IDs before confirming. A source match only means the value occurs in parsed evidence. No trained NER, external LLM, GPU, or accuracy claim is involved.

## Document design
POST /cases/{case_id}/evidence accepts multipart field file. GET the same path for page text, method and metadata. Append /{document_id}/original to download a file. Authentication and case ownership apply to all three endpoints. Evidence is stored in local PostgreSQL as original bytes and JSONB page records. This version retains uploads until the parent case is removed from the database. There is no delete button.

Files up to 5 MiB are accepted after multipart parsing. PDF limit is 10 pages. PNG/JPEG limit is 16 megapixels. Text extraction is synchronous in a separate process with a 60-second overall timeout. Tesseract handles English images and PDF pages without a text layer. On a single page with both text and images, only embedded text is read. A page with a partial or broken text layer can therefore miss information. Blank results are flagged and page text is capped at 30,000 characters. No automatic updates to dates or findings.

## Existing account workflow
At http://127.0.0.1:8000 create an account. Usernames accept 3–32 ASCII letters, digits or underscores. They are stored lowercase. Choose a unique 12–128 character demo password. Registration signs you in. Save the fictional example, change the date, review and save a revision. Sign out, register a second account, and verify it sees no cases. Sign back into the first account to reopen both revisions. Refresh requires sign-in. Unsaved edits are lost on refresh, sign-out and expiration.

## Legacy ownership
The first startup or test run adds account tables and a nullable owner column. No automatic ownership transfer occurs. In another activated terminal use python assign_legacy.py to count unassigned cases. Only if every unassigned record belongs to the same person, run the following with their registered username substituted for demo_user.

    python assign_legacy.py --to demo_user --confirm-all

This assigns ALL unowned cases in one transaction. Existing owners are unchanged. Sign in again to refresh. Leave mixed or uncertain records unassigned. No administrator action is exposed through HTTP.

## Implementation
![Database diagram](schema.svg)

- backend/auth.py implements Argon2id password hashing, JWT bearer tokens and database sessions. POST /auth/register and /auth/login take JSON with username and password. For /docs, copy access_token from login into Authorize. GET /auth/me checks identity. POST /auth/logout revokes the current session.
- The browser keeps the token in memory for up to 30 minutes. The default signing key is random per server process. Use one worker. A restart requires sign-in. The API does not implement account recovery or production TLS.
- app.py protects POST /review and all /cases routes. GET /health is public. POST /cases creates a saved snapshot. GET /cases returns the latest 50 owned cases. GET /cases/{id} returns history. POST /cases/{id}/reviews appends a new revision.
- backend/db.py filters queries by authenticated owner. Unknown and inaccessible cases both return 404. A parent row lock serializes concurrent revisions. The original result is stored alongside rule version and manual entries.
- tests/ contains 123 tests using disposable accounts on a development database. Do not point this project at production data.

