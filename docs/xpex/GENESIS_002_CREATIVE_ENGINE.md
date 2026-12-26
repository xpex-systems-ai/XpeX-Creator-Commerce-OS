# GENESIS 002 — Creative Engine (local-first)
Base: GENESIS 001-C commit 026a110838cd780967bc40dcad0187e8e0fcb318. Branch only; do not merge into production or alter the live Render service.
Route: /xpex-commerce/studio in a build of this branch. Existing proxy and route-level explicit preview policy protect it. CSP denies outbound connections, remote code and framing; no credentials, backend requests, posting or billing resources. There are no new dependencies.
 
## Capabilities
- Multiple local projects, editable title/caption, ordered scenes (1–60 total seconds, 12 scenes max).
- Local IndexedDB media library, allowlisted media MIME types, up to 25 MiB per file and 100 MiB total. Image, audio and video playback/import/download; only images can be composed into video. No cloud sync or tenant isolation. Use non-sensitive owned assets only; clear-site-data/browser eviction can remove them.
- Local Canvas 720×1280 PNG cover; WebM video composed from image/text scenes, silent, gentle movement, duration based on foreground rendering, browser capability detected. Not 3D animation, MP4 export, voice synchronization or generative AI.
- Portuguese speech preview only if a local installed voice exists. Does not record speech or contact a remote provider.
- SRT and TXT exports, manual editorial calendar, explicit human review and JSON manifest; changes invalidate approval. Manifest excludes media binaries. Approval does not publish. There are no social calls or scheduler.
- External creative connectors remain blocked (unknown account-level cost/eligibility). No new provider account or service.
 
## Validation
In this execution: 11 automated checks passed using Node and a native Canvas implementation, including actual 720×1280 PNG generation, precise 54-second SRT, syntax, CSP hash, project validation and no external API clients. Run from repository root:
```sh
node --test scripts/xpex-genesis-002.test.cjs
```
Browser harness: `scripts/xpex-genesis-002-browser.cjs` (requires already installed Playwright and Chromium; optional CHROMIUM_PATH). It serves the exact document/CSP locally, not the Next application. The isolated execution environment had Playwright but no Chromium executable; the browser harness was blocked before page load. End-to-end IndexedDB, WebM, speech, controls and mobile visual checks remain pending. Full Next build has not been run for this branch. Do not claim production readiness or live deployment.
 
## Rollback and release
Keep branch preview/xpex-genesis-001c-render and its live service unchanged. Review this branch and test a full Next build plus browser harness before considering any separate protected deployment; verify free account eligibility and billing at that time. No merge or publication authorized by this work.
