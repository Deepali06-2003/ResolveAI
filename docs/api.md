# API reference

[Project](../README.md) · [OpenAPI snapshot](openapi.json) · [Local interactive docs](http://127.0.0.1:8000/docs)

The default origin is http://127.0.0.1:8000. Use JSON unless a row specifies multipart. Register a fictional account, log in and use the access_token as a bearer token in Authorize. Tokens expire after 30 minutes. Keep tokens out of screenshots, URLs and Git.

## Route inventory

| Method | Path | Access | Input or purpose | Success |
|---|---|---|---|---|
| POST | `/auth/register` | Public | Create account with username and password | 201 |
| POST | `/auth/login` | Public | Exchange credentials for a token | 200 |
| GET | `/auth/me` | Bearer | Me | 200 |
| POST | `/auth/logout` | Bearer | Logout | 200 |
| GET | `/auth/sessions` | Bearer | Unexpired sessions | 200 |
| POST | `/auth/logout-others` | Bearer | Logout Others | 200 |
| POST | `/cases/{case_id}/evidence` | Bearer | Multipart field file, PDF, JPEG or PNG up to 5 MiB | 201 |
| GET | `/cases/{case_id}/evidence` | Bearer | Documents | 200 |
| GET | `/cases/{case_id}/evidence/{document_id}/original` | Bearer | Original file bytes | 200 |
| GET | `/cases/{case_id}/fields` | Bearer | Get Fields | 200 |
| POST | `/cases/{case_id}/fields` | Bearer | values, document_ids and previous snapshot ID or null | 201 |
| POST | `/cases/{case_id}/index` | Bearer | Index missing passages | 200 |
| POST | `/cases/{case_id}/search` | Bearer | Dense passage search | 200 |
| POST | `/cases/{case_id}/ask` | Bearer | Hybrid answers and optional draft validation | 200 |
| GET | `/cases/{case_id}/audit` | Bearer | Optional nli query flag | 200 |
| GET | `/cases/{case_id}/coverage` | Bearer | Optional category and order query parameters | 200 |
| GET | `/cases/{case_id}/workflows` | Bearer | Current run and eligible orders | 200 |
| POST | `/cases/{case_id}/workflows` | Bearer | Order, category, reply status and optional question | 201 |
| POST | `/cases/{case_id}/workflows/{run}/decision` | Bearer | Approve a strategy or return with a note | 200 |
| GET | `/cases/{case_id}/workflows/{run}/documents` | Bearer | Optional remedy query, returns preview fingerprint | 200 |
| POST | `/cases/{case_id}/workflows/{run}/documents` | Bearer | Confirmed preview, returns PDF or text | 200 |
| PUT | `/cases/{case_id}/workflows/{run}/feedback` | Bearer | Replace the recommendation rating | 200 |
| GET | `/evaluations` | Bearer | Latest 200 account events | 200 |
| POST | `/review` | Bearer | Check timing without saving | 200 |
| GET | `/live` | Public | API responsiveness | 200 |
| GET | `/ready` | Public | Database, embeddings and OCR checks | 200 |
| GET | `/` | Public | Dashboard | 200 |
| GET | `/health` | Public | Database check | 200 |
| GET | `/cases` | Bearer | Latest 50 cases | 200 |
| POST | `/cases` | Bearer | Create Case | 201 |
| POST | `/cases/{case_id}/reviews` | Bearer | Add Review | 201 |
| GET | `/cases/{case_id}` | Bearer | Saved revisions | 200 |

## Walkthrough in the interactive docs

1. Register and log in with the same body. Usernames accept 3–32 letters, digits or underscores. Use a unique demo password of 12–128 characters.
2. Authorize with the returned token. Create a case using the following POST /cases body.

```json
{"delivery":"2026-12-10","complaint":"2026-12-12","days":7,"count_delivery":false,"reason":"late"}
```

3. Use the returned case_id for all remaining case routes. POST the invoice, support screenshot and matching payment from [samples](../samples) separately to the evidence route. For /ask try the following.

```json
{"query":"When was the item delivered?","limit":5,"use_llm":false}
```

4. POST to the workflows route. Inspect the returned sources, checklist, strategies and id. Use that id for the run parameter.

```json
{"order":"1024","category":"damage","reply":"unknown","question":"When was the item delivered?"}
```

5. After checking the evidence, POST a decision. Use an enabled strategy key from the response. Omitting strategy selects the recommendation. A return requires a note.

```json
{"decision":"approve","note":"Checked the sample records."}
```

6. GET the document preview with remedy set to review. Inspect the preview and copy the returned fingerprint. Only after confirmation POST to the same documents route using that actual value.

```json
{"kind":"report","remedy":"review","fingerprint":"REPLACE_WITH_PREVIEW_FINGERPRINT","approved":true}
```

The response is a PDF. Letter and email exports return plain text. Changing evidence, starting another run or changing the remedy can invalidate the preview.

## Error handling

| Status | Typical action |
|---|---|
| 401 | Sign in again. |
| 404 | Check ownership and IDs, including whether the run was superseded. |
| 409 | Refresh after a duplicate, stale revision or approval conflict. |
| 413 / 415 | Check size limits and match the declared type to the file. |
| 422 | Check the input shape, order selection, evidence quality or decision. |
| 429 | Wait for the Retry-After interval. |
| 503 | Inspect readiness and local dependencies. |

The OpenAPI snapshot describes declared routes and request models. Some runtime errors and binary response types are documented here separately.
