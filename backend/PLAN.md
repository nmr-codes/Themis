# Themis backend (FastAPI): plan

## What the project already defines (source of truth)
- **Schema:** `supabase/migrations/001_initial_schema.sql` has 16 tables, the RLS rules, and three triggers: profile on signup, rating recompute on review, consultation_count on completion.
- **Types and enums:** `src/lib/types.ts` (roles `user|specialist|admin`, consultation / transaction / verification statuses).
- **Domain rules:** 15% platform commission (`PLATFORM_COMMISSION_PERCENT`), escrow (pay, hold, release on completion, refund on cancel), admin verifies specialist credentials, one review per consultation, specialist can reply to a review.
- **AI contract:** `POST /api/ai/chat` takes `{message, conversation_id, history, region}` and returns `{conversation_id, response:{content, category, sources, needs_specialist, recommended_specialists, structured_sections}}`. Errors are `{error: string}`. OpenAI first, then a rule engine (`src/lib/triage.ts`) as fallback.
- **Reference data:** 10 legal categories, 14 regions, day_of_week 0 = Sunday (JS convention, `constants.ts`).
- **Gaps the frontend currently fills with localStorage or mock data:** consultations, reviews, schedule, online flag, demo personas. The backend owns all of these.

## Decisions
| Topic | Decision | Reason |
|---|---|---|
| ORM / DB | SQLAlchemy 2.0 (sync, run in FastAPI's threadpool), SQLite by default, PostgreSQL via `DATABASE_URL` | Runs with zero setup; schema stays portable (string UUIDs, JSON columns instead of PG arrays) |
| Auth | Own JWT (access + refresh), scrypt password hashes (stdlib), `users` + `profiles` tables mirroring `auth.users` + `profiles` | Supabase is not required to run the API; roles come from the DB, never from the client |
| Money | Integer UZS (no minor units); fee = round-half-up(amount × pct / 100) | The schema has `numeric(12,2)`, but UZS prices in the app are whole numbers, and integers avoid float/Decimal drift |
| Payments | `PAYMENT_MODE=mock` only; any other mode returns 501 | No Payme/Click credentials exist, so the API does not pretend to charge anyone |
| Business rules | In a service layer (`services/`), not in routers | One place for the consultation state machine, escrow and ratings |
| Errors | `{error, code}` shape, matching the frontend's `{error}` convention | Frontend compatibility |
| Migrations | `create_all` at startup for now | Alembic is a documented next step |

## Layout
```
backend/app/
  main.py            app factory, CORS, error handlers, router wiring, lifespan (tables, categories, admin bootstrap)
  core/              config, security (JWT, scrypt), errors, deps (auth/role guards), ratelimit, utils (pagination, time)
  db/                engine/session, UTCDateTime type
  models.py          17 tables
  schemas/           Pydantic v2 request/response models
  services/          fees, consultations (state machine + escrow), ratings, notifications, audit, triage, ai, availability
  routers/           auth, reference, specialists (public), specialist_portal, consultations, chat (REST + WebSocket),
                     reviews, notifications, complaints, ai, admin, health
  data/              triage_data.json, seed_specialists.json, reference.json (exported from the TS sources)
  seed.py            demo data (refuses to run in production)
backend/tests/       pytest, in-memory SQLite, covers auth, onboarding, booking, escrow, reviews, admin, AI, chat
```

## Consultation state machine
```
pending ──accept──> scheduled ──start──> in_progress ──complete──> completed
   │ reject/cancel      │ cancel                │ dispute                │ dispute (7 days)
   v                    v                       v                        v
cancelled           cancelled                disputed <────────────── disputed
                                              │ admin resolve(release) -> completed, funds released
                                              │ admin resolve(refund)  -> cancelled, refunded
```
Transaction: `pending → held (pay) → completed (complete) | refunded | refund_pending (late user cancel) | disputed`.
`start` requires a held payment. Cancelling a scheduled, paid session refunds in full if the specialist or an admin cancels, or if the user cancels at least `CANCEL_FREE_HOURS` (2) before the start. Otherwise it goes to `refund_pending` for admin review.

## Build order
1. core + db + models, 2. auth, 3. reference + public catalog, 4. specialist portal, 5. consultations + escrow + chat,
6. reviews + notifications + complaints, 7. AI, 8. admin, 9. seed, 10. tests, 11. run server and smoke test.

## Known limits (stated up front)
- Payments are mock. Chat attachments are URL strings only, with no file upload. Rate limiting is in-process (single instance). The WebSocket fan-out is in-process (swap for Redis pub/sub when scaling out). No Alembic migrations yet.
