# GENESIS 001 — Production Recovery

Base: 276e9882a43319f8725840a1fb9bed2a0e672fbe. Historical Phase 16 guides remain historical; this document supersedes their public-by-default policy.

## Preview only
- Reuse project xpe-x-creator-commerce-os-j35b; no production alias promotion, no additional projects.
- Root: apps/frontend; install: pnpm install --frozen-lockfile; build: pnpm run build; Node 22.x, pnpm 10.6.1; output: Next.js default.
- Vercel Authentication must remain enabled; set XPEX_COMMERCE_PUBLIC_PREVIEW_ENABLED=true only for Preview; NEXT_PUBLIC_XPEX_COMMERCE_BACKEND_ENABLED=false. No real data or external tokens.
- Production and unknown environments are closed. XPEX_COMMERCE_REQUIRE_AUTH=true also closes a preview. Local development demo requires explicit opt-in.
- Private XpeX pages verify the Postiz session with GET /user/self, including an organization ID, and deny on failure. Existing Postiz APIs are not modified. Backend authentication and tenancy remain to be independently tested before production.
- Do not enter customer data into localStorage. The demo is not production-ready and does not publish.

## Database safety
PM2 startup no longer executes schema push or deletes all processes. Schema push requires NODE_ENV=development and XPEX_ALLOW_DEV_SCHEMA_PUSH=true and refuses deployment environments; no --accept-data-loss. Reset is blocked. Production migration plan, backup and restore rehearsal are prerequisites; no database operation in GENESIS 001.

## Verification
Run node --test scripts/xpex-genesis-001.test.mjs from root (Node 22.12+ with --experimental-strip-types if needed). Then verify actual Vercel preview and routes, authenticated backend and tenant boundaries separately. No merge, billing upgrade, social publishing or external tokens.
