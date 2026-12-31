# ResolveAI

**Review a disputed order using the records behind it.** ResolveAI extracts evidence from invoices and support conversations, checks whether the dates agree and prepares a response for human approval.

[Try the interactive demo](https://resolveai-case-review.singh-7695.chatgpt.site/) · [Hosted workspace](https://resolveai-case-review.onrender.com/) · [Offline demo](demo/index.html) · [Release guide](docs/release.md) · [Run locally](#run-locally) · [Architecture](docs/architecture.md) · [API](docs/api.md) · [Sample case report](docs/example-report.pdf) · [User guide](docs/guide.md)

![Case overview with five fictional cases and filters for findings and missing files](docs/images/overview.png)

**No login required** for the interactive demo. Move the complaint date past the deadline and compare the two ways to count delivery day. The walkthrough uses precomputed findings.

**Invited testers** can sign in to the hosted workspace and select **Create sample case**. ResolveAI extracts text from a PDF invoice and a support screenshot. Start a review for order 1024, inspect the cited evidence and approve the plan before exporting a PDF. The free service may take a minute to wake up. Use fictional documents only.

## The case that explains the project

A seller says the buyer reported damage too late. The invoice shows delivery on **10 December**, the first support message is dated **12 December**, and the policy gives the buyer **seven days**. All required records are present, yet the explanation conflicts with the timeline.

ResolveAI flags the discrepancy, points to the source pages and recommends checking the dates before escalating. A reviewer chooses the next step. Nothing is sent automatically.

## Run locally

For a new checkout, install Docker with Compose v2 and Python 3.11 or 3.12. Start Docker, then run these commands from the repository root. The first build downloads the OCR tools and verified model files.

```bash
python3 stack.py up --fresh
python3 stack.py ps --fresh
```

Open [ResolveAI](http://127.0.0.1:8000) and create a demo account. Use fictional documents only. Keep the generated `.fresh-password` private and retain it for the local volume.

**Upgrading from Phase 19?** Follow the [existing installation instructions](docs/deployment.md) to reuse your database.

## Three-minute demo

1. Choose **New case** and save the prefilled example. Attach [invoice.pdf](samples/invoice.pdf), [support.png](samples/support.png) and [matching-payment.pdf](samples/matching-payment.pdf).
2. Ask “When was it delivered?” and open the cited page. Ask “What is the warranty period?” to see how the system handles missing evidence.
3. Start a **Damaged product** workflow for order **1024**. Compare the dates and open the source references. The checklist can reach 100/100 even while the records conflict.
4. Select **Verify the records**, approve the plan and preview the case report. Confirm the download. Attach [conflicting-delivery.pdf](samples/conflicting-delivery.pdf) to see why an old approval cannot be reused.
5. Open **Performance** to inspect request latency, evidence gaps and feedback.

<details><summary>See the strategy comparison and performance dashboard</summary>

![Evidence-based strategy choices](docs/images/strategies.png)

![Question and workflow latency with a filterable request history](docs/images/performance.png)

</details>

## How it works

![ResolveAI system architecture](docs/architecture.svg)

| Component | Implementation |
|---|---|
| Workspace and API | HTML, CSS, JavaScript, Python and FastAPI |
| Evidence | PyMuPDF, Pillow, Tesseract and English field rules |
| Search | MiniLM via ONNX Runtime, pgvector, BM25 and reciprocal rank fusion |
| Decisions | LangChain tools, LangGraph checkpoints, rule-based strategy comparison and human approval |
| Storage and delivery | PostgreSQL, Docker Compose and GitHub Actions |

## What the evaluation showed

On **25 answerable synthetic questions**, hybrid retrieval ranked relevant evidence first 16 times, compared with 14 for dense retrieval. Dense search retrieved a larger share of the relevant passages in its first three results.

| Ranker | Precision@1 | Recall@3 | MRR |
|---|---:|---:|---:|
| Dense | 56% | **82%** | 0.726 |
| Hybrid | **64%** | 78% | **0.756** |

The complete fixture includes six additional questions without answers. Structured checks passed on all 31 examples. The draft checker blocked 10 of 10 unsupported drafts and accepted 8 of 10 supported drafts. Two valid paraphrases were rejected. These are small, developer-authored regression examples. The answer stage sees all eligible passages, so its score does not measure top-three retrieval accuracy.

[Raw measurements](example_results/metrics.json) · [Evaluation method](docs/guide.md#method) · [Labeled examples](benchmark_cases.json)

```bash
python3 stack.py test --fresh
python3 stack.py benchmark --fresh
python3 stack.py down --fresh
```

Open `results/report.html` locally after benchmarking. The included [example report](example_results/report.html) also opens in a browser after download.

## Scope

Portfolio demo for English-language fictional records. OCR can misread dates. Document coverage measures completeness, and a source match cannot establish the truth of a claim. The optional local model is off by default. There is no malware scanner or automatic filing. See [hosted trial limits](docs/hosted-trial.md).
