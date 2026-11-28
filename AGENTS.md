# Football Ops — agent instructions

Product working name: ไอ้ลัค. Repository: `tdoublee2002/football-ops`.
The repository is a Next.js + FastAPI monorepo. The human owner and ChatGPT define requirements, design and infrastructure; Codex implements approved slices.

## Read before editing
1. `docs/README.md` — document index and status conventions.
2. `docs/requirements/PRODUCT_REQUIREMENTS.md` and `BUSINESS_RULES.md`.
3. `docs/architecture/ARCHITECTURE.md`, `STATE_MACHINES.md`, `DATABASE_DESIGN.md`, `API_CONTRACTS.md`.
4. `docs/design/DESIGN_SYSTEM.md`, `SCREEN_SPECIFICATIONS.md`, and `docs/design/references/README.md`.
5. `docs/implementation/DECISIONS.md`, `IMPLEMENTATION_PLAN.md`.
For frontend work also follow `frontend/AGENTS.md`, including the instruction to inspect the local installed Next.js documentation. Keep its generated block intact.

## Rules
- Implement only the requested, approved milestone; do not silently expand scope, add services or redesign UI.
- Confirmed product rules take precedence over proposed technical details. If documents conflict, report the conflict. Never invent a business rule to resolve ambiguity. Ask the owner before implementing a blocked decision; independent work may continue.
- Keep scheduling and domain rules in FastAPI, not SQL cron or frontend. The frontend never accesses application tables directly. Venue calls are human actions; do not automatically place/change/cancel bookings.
- A proposed slot is not a confirmed booking. Never overwrite a confirmed booking based on scraped availability or an unconfirmed phone request.
- Enforce JWT validation, current membership/role authorization and resource ownership on the backend. Never trust client-supplied user IDs, roles or editable auth metadata for authorization.
- Do not print, read unnecessarily, commit, or copy secrets into prompts/docs. Do not use production secrets or production DB for automated tests. No production schema migrations, cloud setting changes, live job activation, or deployment without owner approval.
- Keep UTC-aware timestamps, explicit Asia/Bangkok business calendar, and GMT cron expressions. Use DB transactions/constraints for capacity and concurrent state changes; do not implement critical operations only in the client.
- Use existing package managers and lockfiles. No new runtime dependencies without a documented need. Keep UI consistent with Electric Club; avoid default component themes, new accent colors, and grass-green brand styling.
- Write tests for business rules, failure cases, authorization and concurrency as applicable. No network calls to the venue in automated tests. Use fixtures/mocks.
- Run `make check` before handoff; once frontend tests exist, run them too. Report actual commands/results, skipped checks, migrations, remaining assumptions, screenshots for UI changes and changed files. Do not claim a test passed if not run.
- Keep changes small and reviewable. Do not push/merge/deploy automatically. Update specs only when the owner approves a decision.

## Visual fidelity gate (frontend only)
- The reference pack is a specification, not inspiration. Open `docs/design/references/01-matchday-a1.png` before home work and the matching reference PNG before each screen/state. Use `22-component-materials.png` for components. V2 supersedes the old simplified reference.
- Do not turn A1 into generic cards, bento, template dashboard, random gradients or a new color palette. Preserve the accepted hero, pitch graphic, curved white panel, avatar stack, primary CTA and floating pill navigation. Never render the entire mockup as the UI or imitate OS status chrome.
- Implement A1 as a real responsive screen first, capture an actual screenshot at 390×844 and narrow widths, compare with PNG, report visible discrepancies and get owner review before spreading the design. Other screen images are supporting targets; requirements govern behavior and missing states. Document accessibility/responsive deviations instead of silently redesigning. See the reference index for detailed visual QA.
