---
name: api-design
description: HTTP/JSON API contract rules - RFC 9110 status codes, problem+json errors (RFC 9457), cursor pagination, Idempotency-Key, PATCH semantics, versioning, rate-limit headers. Use when "design this endpoint", "what status code", "add pagination", "make this POST safe to retry", "error response format".
metadata:
  source: https://www.rfc-editor.org/rfc/rfc9110
  also: https://www.rfc-editor.org/rfc/rfc9457 https://www.rfc-editor.org/rfc/rfc7396 https://www.rfc-editor.org/rfc/rfc6585 https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/ https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/ https://www.rfc-editor.org/rfc/rfc6902 https://www.rfc-editor.org/rfc/rfc9745 https://www.rfc-editor.org/rfc/rfc8594
  verified: 2026-11-25
---

# API design (REST/JSON)

Match the existing API's conventions first. These rules are for new endpoints or a new API.

## Status codes (RFC 9110 names)
| Case | Code |
|---|---|
| Created | `201` + `Location` header (+ body) |
| Accepted for async processing | `202` + a status URL |
| Success, no body (DELETE, some PUT) | `204`. Never send a body with it. |
| Malformed syntax, bad JSON, wrong type | `400` |
| Not authenticated (missing/invalid credentials) | `401` + `WWW-Authenticate` |
| Authenticated but not allowed | `403`. Use `404` instead when existence itself is secret (another tenant's object). |
| Method not allowed | `405` + `Allow` |
| State conflict (duplicate unique, version mismatch, concurrent idempotent retry) | `409` |
| `If-Match` precondition failed | `412`. Use `428` (RFC 6585) to **require** `If-Match` on updates. |
| Payload too large | `413` (RFC 9110 name: "Content Too Large") |
| Wrong `Content-Type` | `415` |
| Well-formed but semantically invalid (validation) | `422` ("Unprocessable Content", now in RFC 9110) |
| Rate limited | `429` + `Retry-After` (RFC 6585) |
| Upstream failed / timed out | `502` / `504`. `503` + `Retry-After` for planned overload. |
- Framework defaults: FastAPI returns `422` for body validation, DRF returns `400`. Pick one per API and override the other.
- Never `200` with `{"success": false}`. Clients, proxies and retries key off the status code.

## Errors: RFC 9457 problem details
- `Content-Type: application/problem+json`. Members: `type` (URI, defaults to `about:blank`, the primary machine identifier), `title` (stable per type), `status` (must equal the real HTTP status), `detail` (this occurrence), `instance` (URI of this occurrence). Extension members are allowed, e.g. `errors: [{"pointer": "/email", "detail": "..."}]`, `trace_id`.
- RFC 9457 obsoletes RFC 7807. Cite 9457.
- Clients branch on `type`, never on `detail` text. Never put stack traces, SQL or internal hostnames in `detail`.

## Pagination
- Cursor (keyset) by default: `?limit=50&cursor=<opaque>`, response `{"data": [...], "next_cursor": "..." | null}`.
  - The cursor encodes the last row's sort key **plus a unique tiebreaker** (`created_at, id`). Sorting by a non-unique column alone skips or duplicates rows.
  - Make it opaque (base64 JSON, optionally HMAC-signed) so clients can't build or tamper with it. Bind it to the filter and sort it was issued for.
  - Clamp `limit` server-side (e.g. max 100). Never return unbounded lists.
- Offset only for small admin tables or "jump to page N" UIs. It is O(offset) and shifts under concurrent inserts.
- Avoid an exact `total` on large tables (a COUNT on every request). Offer `has_more` or an estimate.

## Idempotency (safe retries for POST)
- PUT, DELETE and safe methods are idempotent by definition. POST and PATCH are not.
- `Idempotency-Key` header (an IETF httpapi **draft**, but widely used). Server behavior from the draft:
  - Store key + request fingerprint (hash of the body) + the full response, scoped per client/tenant, with a documented expiry (e.g. 24h).
  - Same key + same payload after completion: **replay the stored response** (same status and body), whether success or error.
  - Same key while the original is still running: `409`.
  - Same key + different payload: `422`.
  - Key missing on an endpoint that requires it: `400`.
- Insert the key row **in the same DB transaction** as the side effect (or with a unique constraint claimed first). Check-then-act in two steps races.
- Outbound: generate the key once per logical operation, and reuse it across your own retries (e.g. Stripe, payment APIs).

## PATCH and updates
- Choose one patch format and declare it by `Content-Type`:
  - JSON Merge Patch (`application/merge-patch+json`, RFC 7396): `null` **deletes** the member, and arrays are replaced whole. You can't set a field to JSON `null` with it.
  - JSON Patch (`application/json-patch+json`, RFC 6902): an ordered op list (`add`/`remove`/`replace`/`test`). Use it for array edits or explicit nulls.
- Distinguish "absent" from "null": Pydantic `model.model_dump(exclude_unset=True)`, DRF `partial=True`. Applying a full model dump on PATCH overwrites fields with defaults.
- Lost updates: send an `ETag` on GET and require `If-Match` on PUT/PATCH. Return `412` on mismatch. Alternatively use a `version` field with `409`.
- Mass assignment: accept only an explicit writable-field schema. Never `**request.json` into the ORM.

## Versioning and evolution
- Additive changes need no new version: new optional fields, new endpoints, new enum values (only if clients were told to tolerate unknown values).
- Breaking: removing or renaming fields, changing types or meaning, making optional input required, changing defaults or error codes. These need a new version: `/v2/` path (simplest) or a header. Run both versions in parallel. Announce removal with the `Deprecation` (RFC 9745, `Deprecation: @<unix-ts>`) and `Sunset` (RFC 8594) headers.
- Never reuse a field name with new semantics.
- Money as integer minor units or decimal strings, never floats. Timestamps as RFC 3339 UTC (`2026-11-25T10:00:00Z`). IDs as strings (JS loses precision on int64 above 2^53).

## Rate limiting headers
- Always: `429` + `Retry-After` (seconds or HTTP-date).
- Quota headers: the IETF draft (not yet an RFC) defines `RateLimit-Policy: "default";q=100;w=60` and `RateLimit: "default";r=50;t=30` (remaining `r`, reset in `t` seconds). Many APIs still emit legacy `X-RateLimit-Limit/Remaining/Reset`. Document whichever you emit, and don't mix the two styles.
- Limit per principal (API key/user/tenant) first and per IP second. Behind a proxy, take the client IP only from a trusted `X-Forwarded-For` hop.

## Long-running work
- `202 Accepted` + `Location: /operations/{id}`. Poll it for `{status, result|error}`, or deliver via webhook. Sign webhooks (HMAC + timestamp), retry them with backoff, and make receivers idempotent on an event ID.
