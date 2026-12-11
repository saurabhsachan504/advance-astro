# Advance Astro

Privacy-first, self-hosted astrology application starter. It combines deterministic Vedic chart calculation with optional, consent-based visual-symbolic palm/face analysis. See [ARCHITECTURE.md](./ARCHITECTURE.md) for the design and product boundaries.

## What this repository includes

- Next.js dashboard with birth-details form, chart facts, dual-insight workflow, and privacy controls.
- FastAPI backend with versioned routes, Pydantic validation, chart calculation, encrypted-field helpers, image lifecycle endpoints, and structured-report interface.
- PostgreSQL, Redis, Qdrant and an optional local model server via Docker Compose.
- Database initialization, local-only environment template, and a test suite for deterministic calculations.

## What you must provide before production

1. A `.env` created from `.env.example`, with strong unique secrets.
2. Swiss Ephemeris files in `data/ephemeris/` (or an explicitly documented package/data source).
3. A knowledge corpus that you wrote, are licensed to use, or whose exact edition has a verified public-domain record; do not ingest copyrighted texts without permission.
4. Validated palm/face models, an S3-compatible object-storage deployment, and a privacy/legal review. The supplied vision worker intentionally only performs image-quality and hand/face-presence checks; it does **not** claim to predict a future or recognise people.
5. Authentication provider, HTTPS reverse proxy, backups, monitoring, and a security review.

## Local start

```powershell
Copy-Item .env.example .env
# edit .env: replace every CHANGE_ME value
docker compose up --build
```

Open `http://localhost:3000` from the server. The web port is loopback-only; configure aaPanel/Caddy/Nginx as the public HTTPS reverse proxy. The API is intentionally private and is reached by the web app through its same-origin `/api` proxy; it is not published on a host port.

For frontend-only iteration:

```powershell
cd apps/web
npm install
npm run dev
```

For backend tests:

```powershell
cd services/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

## Continuous integration and browser checks

Every push and pull request to `main` runs the GitHub Actions workflow in
`.github/workflows/ci.yml`. It runs the FastAPI test suite (including the
Alembic migration check), the Next.js typecheck and production build, then a
small Chromium E2E suite. Browser tests mock the same-origin API responses;
they never use a real Google account or production birth-profile data.

To run the frontend checks locally:

```powershell
cd apps/web
npm ci
npx playwright install chromium
npm run typecheck
npm run e2e
```

## Database migrations

The API-owned PostgreSQL schema is versioned with Alembic. This covers the
current SQLAlchemy tables for forecast feedback, evidence memory, Google
accounts/sessions, encrypted profiles, and admin audit logs. The older
bootstrap tables in `infra/postgres/init.sql` remain outside this migration
chain and are never modified by it.

For a **new database**, the API container runs `alembic upgrade head` before
starting, so the baseline schema is created automatically. For a code change
that changes a model, create and review a migration locally before deployment:

```powershell
cd services/api
alembic revision --autogenerate -m "describe the schema change"
# Review migrations/versions/<new_revision> manually, then:
alembic upgrade head
pytest tests/test_migrations.py -q
```

For an **existing production database created before this migration setup**,
do not run `upgrade head` first: those tables already exist. First build the
new API image, back up PostgreSQL, run the read-only schema check, and then
stamp the baseline exactly once. The deployment commands are documented in the
server checklist below. After that one-time stamp, normal API starts apply only
later reviewed migrations and do not recreate existing tables.

## Safety and privacy

The system separates deterministic astronomical facts from optional interpretations. Do not market visual analysis as medical, scientific, identity, personality, financial, legal, or guaranteed-future assessment. Raw images are designed to be deletable immediately after analysis. Never expose PostgreSQL, Redis, Qdrant, object storage, or model-serving ports to the public internet.

## Optional: local visual analysis and feedback memory

The dashboard includes a consent-gated Palm/Face upload flow and a forecast-feedback workflow. Both are inactive until configured.

- Run a local OpenAI-compatible vision endpoint (for example, a Qwen-VL/LLaVA serving stack) on the private Docker network and set `VISION_LLM_BASE_URL` plus `VISION_LLM_MODEL` in `.env`.
- The API checks image quality, submits the image only to that configured local endpoint, and does not write the raw image to disk in this MVP. It never performs face recognition, identity matching, medical/demographic inference, or guaranteed predictions.
- Forecast feedback is stored as rule-level evidence (`yes`, `no`, or `unsure`); it does not retrain mathematical chart calculations or justify accuracy guarantees.
- To enable the optional Twilio WhatsApp dispatch worker, set all `TWILIO_*` values and `FEEDBACK_WORKER_SECRET`. Keep the dispatch endpoint private and invoke it from a trusted scheduler only.

## Multi-system engine

`POST /v1/charts/multi` calculates the same birth data through four transparent systems in one local request:

- Vedic / Parashari: sidereal Lahiri planets, ascendant, signs and nakshatras.
- KP: sidereal Placidus cusps and Vimshottari star-lord/sub-lord divisions.
- Numerology: life-path, birthday and attitude numbers.
- Western: tropical Placidus positions and major aspects.

The dashboard uses this route. These are calculations and interpretive frameworks, not evidence of guaranteed outcomes.

## Advanced deterministic tools

The local API also includes these no-LLM routes, and the web interface is available at `/advanced`:

- `POST /v1/dasha/vimshottari` — Vimshottari Mahadasha and Antardasha timeline.
- `POST /v1/kundli/interactive` — D1 whole-sign houses plus harmonic D9 and D10 data for North/South Indian UI layouts.
- `POST /v1/matchmaking/analyse` — transparent baseline Ashtakoota, Manglik flags, Moon star/sub-lord comparison, and tropical synastry aspects.
- `POST /v1/calendar/panchang` — Panchang facts, sunrise/sunset, Rahu Kaal, Choghadiya and next global eclipse events.
- `POST /v1/muhurat/plan` — event-specific Panchang-screened windows: declared weekday, tithi and Nakshatra rules, event-favourable Choghadiya, and Rahu Kaal exclusion, for a maximum 31-day range.

These calculations expose their rule assumptions. Local tradition, regional Panchang conventions, exceptions, and professional interpretation need additional rule packs before being used for consequential decisions.

## Extended advanced toolkit

The `Advanced` navbar control opens `/advanced/pro`, which additionally exposes:

- `POST /v1/gochar/live` for sidereal current transits, retrograde state, configured transit-to-natal aspects, and a Sade Sati phase indicator.
- `POST /v1/strengths/calculate` for deterministic Bhinna Ashtakavarga, Sarvashtakavarga house bindus, and transparent Uchcha/Kendra/Dig/motion/Naisargika strength components. Kala, Drik and tradition-specific Shadbala variants remain selectable-rule-pack work rather than hidden assumptions.
- `POST /v1/prashna/calculate` for question-time chart facts and Panchang context.
- `POST /v1/reports/chart.pdf` for a private, factual PDF of chart positions. It contains no AI interpretation.

### Advanced explanatory packs

The Kundli, KP, Jaimini, Ashtakavarga, and Muhurat responses include an
`explanatory_pack` (or `explanatory_packs` for the D-charts). These are
original bilingual VEDA Astro editorial guides: they state the intended scope,
reading order, calculated context, birth-time sensitivity, excluded rules, and
limitations. They explain deterministic facts without copying a translation,
creating event dates, or claiming guaranteed outcomes.

## Private RAG knowledge base

RAG is included as a private Qdrant-backed retrieval layer. It requires a local OpenAI-compatible embedding server; it never needs a public AI API.

1. Set `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL`, and a strong `KNOWLEDGE_ADMIN_SECRET` in `.env`.
2. Ingest only text that you wrote, own, are licensed to use, or whose exact edition has verified public-domain status. Original editorial chunks can use `POST /v1/knowledge/chunks` with `X-Knowledge-Secret`.
3. Retrieve supporting passages with `POST /v1/knowledge/search`.

### Curated starter knowledge and source review

The API ships with original bilingual editorial knowledge packs. They cover
foundations plus Gochar, Nakshatra, Bhava, Graha, Yoga, marriage, career,
wealth, remedies, timing, and safe chart-reading boundaries—without reproducing
any commercial translation. After setting the embedding variables, seed or
update the collection idempotently:

```bash
docker exec advance-astro-api-1 python -c "import os,httpx; r=httpx.post('http://127.0.0.1:8000/v1/knowledge/seed',headers={'X-Knowledge-Secret':os.environ['KNOWLEDGE_ADMIN_SECRET']}); print(r.status_code,r.json())"
```

Every custom chunk can include `topic`, `language`, `source_url`, and
`editorial_status`. Retrieval ignores weak matches below `KNOWLEDGE_MIN_SCORE`
(default `0.52`). Review the source, licence, and content rules in
[docs/rag/approved-sources.md](./docs/rag/approved-sources.md) before expanding
the collection.

### Reviewed public-domain book workflow

The restricted `/admin` dashboard has a separate **Public-domain source
intake** area. It keeps source PDFs in `data/knowledge/` (mounted into the API
but ignored by Git), and has this enforced lifecycle:

`Registered → Downloaded → Text-quality check → (English OCR when required) → Draft chunks → Human-approved chunks → Indexed`

The preconfigured sources are *The Brihat Jataka of Varaha Mihira*, N.
Chidambaram Iyer, 1885 Foster Press edition; *The Brihat Samhita of Varaha
Mihira*, N. Chidambaram Iyer, 1884 South Indian Press edition; and
*Jatakachundrika, or Moonlight to Astrology*, Venkatesha Pandita with the
English translation credited to B. Suryanarain Row, 1900 edition. Their source
records point to the respective Wikimedia Commons Public Domain Mark pages and
their specified scan files. An admin must still download the exact file, inspect each
extracted page passage, and approve it before it can be searched by chat. The
stored citation includes the edition, page, source URL, licence reference,
reviewer, and review date.

The initial migration creates `knowledge_sources` and
`knowledge_source_chunks`; normal API startup runs it with `alembic upgrade
head`. A quality check blocks damaged native PDF text (for example, joined
words or decoding errors) before it creates any review drafts. For a verified
English source, an admin can run **English OCR**: it starts as a private
server-side job, so browser/proxy request timeouts cannot interrupt a long
scan. The OCR PDF is stored privately alongside, never instead of, the
original PDF. OCR uses a space-conscious optimizer and its private derivative
has a separate 768 MiB limit (`KNOWLEDGE_MAX_OCR_BYTES`), so it does not share
the smaller downloaded-PDF limit. It must pass the same quality check and still be approved page by
page. Sanskrit or Marathi scans
remain blocked at `needs_ocr` until their language-specific OCR is implemented
and reviewed.

The admin clean-review workspace preserves the raw OCR separately, applies only
mechanical character and line-break repairs to editable review text, and renders
the matching original PDF page privately for comparison. It automatically rejects
known cover/introduction/glossary/index material for the registered Brihat Jataka
edition; only a reviewed corrected page can be approved and indexed.

### Chat quality evaluation

Run the complete 36-question Hindi, Hinglish, and English suite inside the API
container after the local LLM, embedding service, and knowledge packs are
available:

```bash
docker exec advance-astro-api-1 python -m app.quality_eval
```

The report checks response language, Latin-script leakage in Hindi responses,
RAG usage, live Gochar facts where required, markdown leakage, and unsafe
certainty claims. Use `--max-cases 3` for a quick smoke test or `--strict` to
return a non-zero exit status when any check fails.

### Marriage matching quality evaluation

Run the deterministic matching audit after changing Ashtakoota tables,
matchmaking evidence, or its user-facing interpretation:

```bash
docker compose exec api python -m app.matchmaking_eval --report /tmp/matchmaking-quality-report.json --strict
docker compose exec api python -c "import json; r=json.load(open('/tmp/matchmaking-quality-report.json')); print('Chart pairs:', r['chart_pair_total']); print('Passed:', r['passed']); print('Failed:', r['failed'])"
```

It checks 60 synthetic chart-pairs in both declared score orders, validates
all eight Koota totals and Nadi/Bhakoot/Manglik review flags, confirms that
exception candidates never alter a declared score automatically, and verifies
that every displayed interpretation is grounded in the calculated evidence.

## Local Astro AI chat

The profile chat uses a local OpenAI-compatible vLLM endpoint. It sends the selected profile's deterministic Swiss Ephemeris chart facts, the current Vimshottari period, relevant Gochar facts when asked, and up to four approved RAG passages to the local model. The system prompt matches English, Hinglish, or Hindi to the visitor's latest question and prevents certainty or high-stakes claims.

1. Set `LLM_BASE_URL`, `LLM_MODEL`, and, if your vLLM server requires it, `LLM_API_KEY` in `.env`. The URL must end with `/v1`, for example `http://vllm:8000/v1`.
2. Keep `EMBEDDING_BASE_URL` and `EMBEDDING_MODEL` configured and ingest approved knowledge chunks to enable RAG. Chat still works from calculated chart facts while the knowledge base is empty or unavailable.
3. Keep vLLM, Qdrant, the embedding server, and the API on the private network; expose only the web service through the reverse proxy.

The chat is spiritual guidance, not a guarantee or medical, legal, financial, or emergency advice.

## Google-only sign-in

The workspace has one account option: **Continue with Google**. The first
verified Google sign-in creates a minimal account; later sign-ins use the same
account. The API never stores a Google access token, refresh token, or a user
password. It stores the Google subject identifier, verified email, optional
display/avatar details, and only a SHA-256 digest of an opaque, revocable
session cookie.

Before enabling it in production:

1. In Google Cloud Console, create an OAuth 2.0 **Web application** client and
   add the exact authorised redirect URI:
   `https://YOUR_DOMAIN/api/v1/auth/google/callback`.
2. Add these values to the server `.env`; do not put them in the frontend or
   commit them:

   ```env
   GOOGLE_OAUTH_CLIENT_ID=...
   GOOGLE_OAUTH_CLIENT_SECRET=...
   GOOGLE_OAUTH_REDIRECT_URI=https://YOUR_DOMAIN/api/v1/auth/google/callback
   AUTH_SESSION_SECRET=use_a_separate_random_value_of_at_least_32_characters
   AUTH_COOKIE_SECURE=true
   ```

3. Deploy the API and web services behind HTTPS. The callback uses the web
   app's same-origin `/api` proxy, so PostgreSQL and the API remain private.
4. For local HTTP-only testing, use a Google localhost redirect URI and set
   `AUTH_COOKIE_SECURE=false` locally only.

`GET /v1/auth/me` exposes the current minimal account to the same-origin web
app; `POST /v1/auth/logout` revokes the current server session. Birth profiles
are now account-linked: their personal chart payload is encrypted with
`FIELD_ENCRYPTION_KEY` before it reaches PostgreSQL, and every read, edit,
delete, chat-memory reference, and browser-local import is ownership-checked.
Existing browser-local profiles are never uploaded automatically; after sign-in
the visitor must explicitly choose **Import securely**. Generate and set a
Fernet key before deployment, for example:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### User data export and account deletion

Every signed-in user can open **Privacy** in the workspace header to download a
portable JSON export or permanently delete their account. The export includes
the account's display details, decrypted profiles, voluntary forecast feedback,
and calculated profile evidence. It intentionally excludes Google subject IDs,
session credentials/token digests, encrypted database ciphertext, and internal
admin audit records.

Deletion requires a final browser confirmation. The client sends the signed-in
account identity and a fixed server-side confirmation value; users do not need
to type either value manually. It removes the VEDA Astro account, all active
sessions, encrypted profiles, related forecast feedback, and profile evidence
in one server-side transaction, then clears the current browser's local profile
cache. It does not delete the user's Google account. This action cannot be
undone. Existing admin audit events never contain birth data; references to the
removed target account/profile are anonymised.

## Restricted admin dashboard

`/admin` is a support-only dashboard. It can reveal encrypted birth-profile
fields only after the visitor has authenticated with Google **and** their
verified email exactly matches the server-only `ADMIN_GOOGLE_EMAILS` allow-list.
There is no UI toggle or database role that can grant this access. Every user
directory view and decrypted profile view is written to `admin_audit_logs`
without copying birth details into the audit record.

Before deploying, add only the operator accounts you trust to the server `.env`:

```env
ADMIN_GOOGLE_EMAILS=you@example.com,second-authorised-admin@example.com
```

Keep this list private. Admin access should be used only for support, security,
or a user-approved service request; birth information is sensitive personal data.

### One-time migration baseline for an existing production database

Run these commands from the project directory on the server **after pulling the
migration release**. They do not delete or alter profile data. The first command
makes a timestamped SQL backup; keep it somewhere access-controlled.

```bash
docker compose build api
mkdir -p backups
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "backups/pre-alembic-$(date +%F-%H%M%S).sql"
docker compose run --rm --no-deps --entrypoint python api -m app.migration_safety
docker compose run --rm --no-deps --entrypoint alembic api stamp 20261207_0001
docker compose run --rm --no-deps --entrypoint alembic api current
docker compose up -d api web
```

Only continue to `stamp` if the schema check reports that all API-managed
tables, columns, indexes, and relational constraints are present. `stamp`
records the baseline version without running its `CREATE TABLE` statements.
For future releases, create/review the new migration in source control, back
up the database, deploy, and the API entrypoint will run `alembic upgrade head`
automatically. Never use an unreviewed `downgrade` on production.

## Private PostgreSQL viewer (Adminer)

Adminer is included only for an operator to inspect the VEDA Astro database.
It binds to `127.0.0.1:8082`, never to the public network. Start it only when
needed:

```bash
docker compose up -d adminer
```

From a trusted computer, create an SSH tunnel before opening
`http://localhost:8082` in a browser:

```bash
ssh -L 8082:127.0.0.1:8082 USER@SERVER_IP
```

On the Adminer login screen use `PostgreSQL`, server `postgres`, and the
`POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` values from the
server's `.env`. Do not expose Adminer through aaPanel/Caddy/Nginx or a public
port. Profile birth data is intentionally stored as encrypted payloads.

