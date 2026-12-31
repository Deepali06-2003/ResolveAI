# Hosted trial

The [public walkthrough](https://resolveai-case-review.singh-7695.chatgpt.site) remains independent of the server. The Render blueprint runs the Docker dashboard, API, OCR, local embedding and inference models, and PostgreSQL with pgvector. The optional Ollama service is excluded.

Use only trusted testers and fictional documents. Records are stored on the server. The trial has no managed backup plan or isolated document processing service. Keep public registration closed. Free Render Postgres expires after 30 days. Check the [free service limits](https://render.com/docs/free) before creating resources.

## Setup

1. Use a Render Blueprint from the repository's main branch with render.yaml. Review the two free resources and Singapore region. Stop if the preview requires a paid resource.
2. The database accepts internal connections only. Render generates the signing secret and the separate RESOLVE_INVITE value. Keep both out of Git, logs and screenshots. Only share the invite privately with trusted testers.
3. Confirm /ready returns HTTP 200 with all three checks true. Create a test account with the invite, then sign in without the invite. Use fictional samples to test OCR, retrieval, review and PDF export. Monitor memory during inference and confirm a second account cannot see the first account's cases.
4. Rotate RESOLVE_INVITE after onboarding. Rotation blocks reuse of the old code but existing accounts retain access. Updates require a manual deploy after CI passes.
5. End the trial by removing test data and decommissioning the resources once no longer needed. Keep real personal and financial records out of this environment.
