# Themis API (FastAPI)

Backend for the Themis / Huquqiy Yordam platform. It implements the domain already defined by the Next.js app and `supabase/migrations/001_initial_schema.sql`. See [PLAN.md](PLAN.md) for the design decisions.

## Run

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # Windows;  Linux/macOS: .venv/bin/pip
cp .env.example .env                                  # then edit
.venv/Scripts/python -m app.seed                      # tables + categories + demo data (dev only)
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

- Interactive docs: http://localhost:8000/docs (disabled when `ENVIRONMENT=production`)
- Health: `GET /health`
- API root: `/api/v1`
- Demo logins after seeding (password `Demo12345!`): `admin@themis.uz`, `mijoz@themis.uz`, `azizbek.r@themis.uz`, plus the other seeded specialists.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite runs against a temporary SQLite file. It covers auth, onboarding and verification, catalog filters, booking and slot conflicts, escrow, cancellation and refunds, disputes, reviews and rating recompute, chat (REST and WebSocket), AI (including OpenAI failure fallback), complaints, notifications and admin.

## Endpoints (`/api/v1`)

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/change-password`; `GET/PATCH /auth/me` |
| Reference | `GET /categories`, `/regions`, `/days` |
| Public catalog | `GET /specialists` (q, category, region, is_online, min_rating, min_price, max_price, sort, page), `GET /specialists/{id}`, `GET /specialists/{id}/reviews` |
| Specialist portal | `/specialist/profile` (GET, PATCH), `PUT /specialist/categories`, `POST /specialist/submit`, `PATCH /specialist/online`, `/specialist/credentials`, `/specialist/services`, `/specialist/availability`, `GET /specialist/dashboard`, `/specialist/earnings`, `/specialist/transactions` |
| Consultations | `POST/GET /consultations`, `GET /consultations/{id}`, `POST .../accept`, `reject`, `cancel`, `pay`, `start`, `complete`, `dispute`, `review`, `PATCH .../notes` |
| Chat | `GET/POST /consultations/{id}/messages`, `POST .../messages/read`, WebSocket `/api/v1/ws/consultations/{id}/chat?token=<access>` |
| Reviews | `GET /reviews/received`, `POST /reviews/{id}/reply` |
| Notifications | `GET /notifications`, `/notifications/unread-count`, `POST /notifications/read-all`, `/notifications/{id}/read` |
| Complaints | `POST/GET /complaints` |
| AI | `POST /ai/chat` (same contract as the Next.js route, plus `engine` and `persisted`), `GET/PATCH/DELETE /ai/conversations[/{id}]` |
| Admin | `/admin/stats`, `/admin/users`, `/admin/specialists`, `POST /admin/specialists/{id}/decision`, `/admin/credentials/{id}`, `/admin/consultations`, `POST /admin/consultations/{id}/resolve`, `/admin/transactions`, `POST /admin/transactions/{id}/refund`, `/admin/reviews`, `/admin/complaints`, `/admin/audit-logs` |

Errors are `{"error": "<message>", "code": "<machine code>"}` (validation errors add `details`).

## Rules enforced server-side

- Roles come from the database. Self-registration can only create `user` or `specialist` accounts. Admins are created through `ADMIN_EMAIL` / `ADMIN_PASSWORD` or by another admin.
- A specialist is public only when `approved`. Approval requires a verified license credential. License fields lock after approval.
- Booking needs an active service, an approved specialist, a future time (at least 30 minutes ahead, within 90 days), a slot inside the weekly schedule (Tashkent time, `day_of_week` 0 = Sunday), and no overlap with other live bookings.
- Money is integer UZS. Commission is `PLATFORM_COMMISSION_PERCENT`, rounded half-up, and fee plus payout always equals the price.
- A session can start only with a held payment. Completing it releases the escrow. A specialist or admin cancellation refunds in full. A client cancellation more than 2 hours ahead refunds in full, and later ones go to `refund_pending` for an admin.
- One review per completed consultation. Ratings are recomputed from active reviews on every create or moderation.
- Admins cannot read private consultation chats.

## Not implemented (honest limits)

- **Payments are a mock.** `/pay` marks the escrow as held without charging anyone. A real Payme/Click integration needs merchant credentials and webhooks, so with `PAYMENT_MODE` set to anything other than `mock` the endpoint returns 501.
- **No schema migrations.** Tables are created with `create_all`. Add Alembic before changing a deployed schema.
- **Single-process state.** The rate limiter and the WebSocket room registry live in memory. Use Redis if you run more than one worker.
- **No file uploads.** Credential documents and chat attachments are URLs.
- **Verified on SQLite only.** PostgreSQL is supported by design (portable types) but was not run here.
- **The Next.js frontend is not wired to this API yet.** It still uses Supabase and localStorage.
