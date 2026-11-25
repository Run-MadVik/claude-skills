---
name: backend-security
description: Backend security traps and fixes - authz/IDOR, SSRF, injection, deserialization, JWT, CORS, uploads, secrets, rate limits; Django/DRF/FastAPI and Node specifics. Use when "is this secure", "add auth to this endpoint", "fetch a user-supplied URL", "handle file uploads", "review for vulns".
metadata:
  source: https://cheatsheetseries.owasp.org/
  also: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html https://www.rfc-editor.org/rfc/rfc8725 https://docs.python.org/3/library/tarfile.html https://www.django-rest-framework.org/api-guide/permissions/ https://pyjwt.readthedocs.io/en/stable/usage.html https://docs.djangoproject.com/en/5.2/ref/settings/
  verified: 2026-11-25
---

# Backend security traps

For a diff-level review, also run the built-in `/security-review`. This skill gives the rules to apply while writing code.

## Authorization (most real bugs live here)
- **IDOR**: every object lookup is scoped to the caller: `Order.objects.get(id=oid, tenant=request.user.tenant)`, or `WHERE id=? AND owner_id=?`. A plain `get(id=...)` plus a later check is easy to forget on one path. Random UUIDs reduce enumeration but **don't replace the check**.
- Return `404`, not `403`, for objects in another tenant, so existence doesn't leak.
- Check authorization on **every** method and action. Nested routes too: `/orgs/{org}/projects/{p}` must verify that `p` belongs to `org` and that the user belongs to `org`.
- DRF: the default `DEFAULT_PERMISSION_CLASSES` is **AllowAny**. Set `IsAuthenticated` globally. `has_object_permission` runs only when generic views call `get_object()`: list views, create, and custom views/`@action`s that query directly skip it, so filter `get_queryset()` by the user.
- FastAPI: put auth in a dependency on the router (`APIRouter(dependencies=[Depends(auth)])`), not per endpoint, where one route will forget it.
- **Mass assignment**: use explicit input schemas (Pydantic models, DRF `fields = [...]`, never `__all__` on write serializers, never `**request.data` into the ORM). Fields like `is_staff`, `role`, `tenant_id`, `price` must not be bindable.

## Injection
- SQL: parameters only. Django `raw()`/`extra()`/`RawSQL`/`cursor.execute` with f-strings or `%` formatting are injectable. Pass `params=[...]`. Identifiers (column/sort names) can't be parameterized, so map them through an allowlist dict. SQLAlchemy: `text("... :x")` with bound params. Never f-string into `text()`.
- Shell: `subprocess.run([...])` with a list and no `shell=True`. Node: `execFile`/`spawn` with an args array. `child_process.exec` runs a shell, and the Node docs say never to pass it unsanitized input.
- Templates: Django autoescape is on, but `mark_safe`, `|safe` and `format_html` misuse bypass it. Jinja2 outside Flask/Django needs `autoescape=True` (`select_autoescape()`). Never render user input as a template (SSTI).
- LLM output is untrusted input: never `eval` it, put it in SQL or a shell, or use it as a URL/path without the same validation.

## SSRF (any server-side fetch of a user-influenced URL: webhooks, URL previews, image fetch, agent tools)
- Prefer an allowlist of hosts. If you must allow arbitrary hosts:
  - Resolve DNS, reject private, loopback, link-local and metadata ranges (`127.0.0.0/8`, `10/8`, `172.16/12`, `192.168/16`, `169.254.0.0/16` incl. `169.254.169.254`, `::1`, `fc00::/7`, `fe80::/10`, IPv4-mapped IPv6), then **connect to the validated IP**. A second DNS lookup at connect time allows DNS rebinding.
  - **Disable redirects** (`follow_redirects=False` in httpx, `allow_redirects=False` in requests, `redirect: "manual"` in fetch). Otherwise re-validate every hop.
  - Use `ipaddress.ip_address(...).is_private / is_loopback / is_link_local / is_reserved` on the parsed IP, not regexes on the string. Decimal, octal and hex IP encodings bypass string checks.
  - Allow only the `http`/`https` schemes. Set a timeout and a max response size.
- Cloud: enforce IMDSv2 (token required) on AWS so a basic SSRF can't read instance credentials.

## Deserialization and parsing
- Never `pickle.loads`, `jsonpickle.decode`, `yaml.load(Loader=yaml.Loader/UnsafeLoader)` or `yaml.unsafe_load` on untrusted data: they execute code. Use `yaml.safe_load` and JSON. Celery: keep `accept_content=["json"]`.
- Untrusted tar: `tar.extractall(path, filter="data")` (filter added in 3.12, default `data` only from 3.14). Earlier defaults allow path traversal and absolute symlinks. Zip: check that each member's resolved path stays under the destination, and cap the total uncompressed size (zip bombs).
- XML from untrusted sources: use `defusedxml`. Never turn on external-entity or DTD loading in any parser (XXE).
- Node prototype pollution: never deep-merge untrusted JSON into objects. Use `Map` or `Object.create(null)` for user-keyed maps, and reject the keys `__proto__`, `constructor` and `prototype`. Validate request bodies with a schema (zod).

## JWT and sessions
- Always pin algorithms on verify. PyJWT `jwt.decode(token, key, algorithms=["RS256"])` refuses to decode without the `algorithms` argument. Never take the algorithm from the token header. This blocks `alg: none` and RS-to-HS key confusion. Node `jsonwebtoken`: pass `{ algorithms: [...] }`.
- Validate `exp` (small leeway), `iss`, `aud` (pass `audience=`; PyJWT rejects a token whose `aud` is set when you don't pass one), and `typ` if you issue several token kinds (RFC 8725).
- JWTs can't be revoked: use short access-token TTLs (5-15 min) plus rotating refresh tokens stored server-side. For first-party browser apps, server sessions in HttpOnly, Secure, SameSite cookies are simpler and revocable.
- Never store tokens in `localStorage` (any XSS reads them). Never put secrets or PII in JWT claims: they are only base64-encoded.
- Compare secrets, HMACs and API keys with `hmac.compare_digest` / `crypto.timingSafeEqual`, never `==`. Generate them with `secrets.token_urlsafe(32)` / `crypto.randomBytes`, never `random`.
- Passwords: Argon2id first (OWASP). Django's default is PBKDF2: put `Argon2PasswordHasher` first in `PASSWORD_HASHERS` (needs `argon2-cffi`). bcrypt has a 72-byte input limit.

## CORS and browser-facing APIs
- `Access-Control-Allow-Origin: *` cannot be combined with credentials. Echoing back the request `Origin` without an allowlist is the same as `*` with credentials: a full bypass. Starlette `CORSMiddleware` requires explicit `allow_origins`/`allow_methods`/`allow_headers` (no `["*"]`) when `allow_credentials=True`.
- CORS is not authorization. It only stops browsers from reading responses; curl ignores it.
- Cookie-authenticated endpoints need CSRF protection (Django CSRF middleware, SameSite=Lax/Strict). DRF `SessionAuthentication` enforces CSRF only for **authenticated** requests, so a login view needs its own CSRF check.

## File uploads
- Ignore the client `Content-Type` and filename. Check magic bytes against an allowlist of types, generate the stored name (UUID), enforce a size limit **before** reading everything, at the proxy (`client_max_body_size`) or server. Django's `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB) **excludes file upload data**, so check `file.size` too, and store outside the web root or in object storage.
- Serve user files from a separate domain or with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`. SVG and HTML uploads are stored XSS.
- Re-encode images server-side (Pillow) to strip payloads and metadata. Keep image libraries patched: parser exploits are common.

## Secrets and config
- Secrets come from env or a secret manager, never source, images or logs. Fail at startup if they're missing (`os.environ["KEY"]`, not `.get(..., "dev-default")`).
- Django prod: `DEBUG=False`, a real `ALLOWED_HOSTS` (Host-header poisoning in password-reset links), `SECURE_PROXY_SSL_HEADER` **only** behind a proxy that strips and sets that header (wrong use opens CSRF holes), `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE`. Run `manage.py check --deploy`.
- Redact tokens, passwords and `Authorization` headers in logs and error trackers (scrub in Sentry `before_send`).

## Rate limiting and abuse
- Rate limit login, password reset, OTP, signup and any expensive endpoint (LLM calls) per account **and** per IP. Return the same response for "user exists" and "user doesn't exist" on login and reset.
- Behind a proxy, read the client IP only from the trusted hop of `X-Forwarded-For` (rightmost untrusted). The leftmost value is attacker-controlled.
- Set body-size, request-timeout and pagination caps. Unbounded inputs are a DoS vector, e.g. regex backtracking (ReDoS) on user input.
