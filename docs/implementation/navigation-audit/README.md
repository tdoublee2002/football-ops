# Navigation performance audit

Review of the current working tree, including the M4 operator views, on 2026-11-29. The main cost is the number of serial database round trips on a remote connection. The existing navigation keeps the previous screen visible during most of this wait.

**Result.** After two small changes the warm production build gave visible feedback in 13 ms median and at most 18 ms in the delayed profile. With local PostgreSQL the destination shell arrived in 39 ms median and within 50 ms across the warm production samples. With 240 ms of added DB RTT the same shells took approximately 1.0–5.7 s. The 100 ms feedback target passed in both profiles. The 300 ms shell target remains open on a distant database.

**Data freshness check.** After committing a display-name change directly to the isolated fixture while Matchday was open, the first Profile revisit showed the updated name within 104 ms on loopback (100 ms polling resolution). The six-route timings below independently measure when the data-backed destination became available. This freshness check covers Profile. It does not establish a propagation SLA for all data on production.

## What was measured

- Chrome at 390 × 844, using the application's links. Four cycles of Matchday → Profile → Action Center → Booking → Tasks → Members → Matchday in a fresh authenticated browser profile for each configuration. 192 clicks in total across baseline/patched, development/production build, and two database network profiles. Each first visit is one sample. Each warm result is the median of the following three visits.
- Next.js, FastAPI and isolated PostgreSQL 17 ran locally. The fixture used the real SSR PKCE callback, a local identity provider and JWKS, an approved Admin, and a seeded session. In the delayed profile a TCP relay added 120 ms per direction between FastAPI and PostgreSQL after sign-in. This models the cost of serial calls. It does not reproduce packet loss, production traffic, token refresh or Vercel invocation latency. Zero added delay uses the same relay.
- Chrome recorded RSC and Server Action request starts, first bytes and completion. The next animation frame with a pending indicator or destination content counted as interaction feedback. Destination heading/loading shell and destination data were timed separately. For operator screens the content and heading arrive together. On Matchday, data-ready requires the actual roster count. Frame observations approximate what can be painted.
- Server-side spans measured proxy claims, session lookup, HTTP to FastAPI and SQL cursor round trips. They use a shared machine clock. No production account was used for these tests. The first destination visit starts after login with the server running. Separately, the first unauthenticated dev root request took 926 ms, including 799 ms attributed to Next.js, versus 55 ms on its next request. Serverless cold starts and live signed-in end-user timings were outside this sample.
- [Per-click measurements](navigation-samples.csv) · [Sanitized Chrome/Perfetto timeline](navigation-trace.json.gz) · [Pending feedback on mobile](navigation-pending.png). Each trace scenario starts at its own time zero. The timeline contains request types, endpoint names, durations and SQL operation types. Cookies, headers, payloads, SQL text and user identities are omitted.

### Browser timings

All values are milliseconds. Arrows show baseline → patched. Warm cells are per-destination medians of three revisits. First visits appear separately below.

| Destination, production build, +240 ms DB RTT | Visible feedback | Destination shell | Current content | RSC response complete |
| --- | --- | --- | --- | --- |
| Matchday | 1253 → 17 | 1253 → 1002 | 4452 → 3966 | 1244 → 1002 |
| Profile | 1247 → 13 | 1247 → 1012 | 1247 → 1012 | 1245 → 1000 |
| Action Center | 6180 → 13 | 6180 → 5684 | 6180 → 5684 | 6164 → 5678 |
| Booking | 5946 → 12 | 5946 → 5440 | 5946 → 5440 | 5921 → 5439 |
| Tasks | 5932 → 17 | 5932 → 5449 | 5932 → 5449 | 5926 → 5435 |
| Members | 3961 → 12 | 3961 → 3479 | 3961 → 3479 | 3952 → 3466 |

### Development, production build and first visits

Each pair is baseline → patched click-to-current-content. The CSV also contains first-visit feedback, shell, RSC first byte, RSC completion and subsequent Server Action duration.

**Added DB RTT of 0 ms**

| Destination | Dev first | Dev warm | Prod first | Prod warm |
| --- | --- | --- | --- | --- |
| Matchday | 66 → 67 | 50 → 66 | 66 → 50 | 50 → 50 |
| Profile | 64 → 64 | 31 → 31 | 41 → 47 | 29 → 30 |
| Action Center | 52 → 52 | 65 → 47 | 71 → 66 | 47 → 46 |
| Booking | 54 → 67 | 64 → 65 | 50 → 32 | 48 → 44 |
| Tasks | 50 → 64 | 49 → 49 | 50 → 49 | 50 → 49 |
| Members | 50 → 50 | 48 → 48 | 50 → 50 | 46 → 45 |

**Added DB RTT of 240 ms**

| Destination | Dev first | Dev warm | Prod first | Prod warm |
| --- | --- | --- | --- | --- |
| Matchday | 4486 → 3989 | 4486 → 4001 | 4467 → 3983 | 4452 → 3966 |
| Profile | 1267 → 1029 | 1278 → 1032 | 1245 → 1017 | 1247 → 1012 |
| Action Center | 6191 → 5715 | 6200 → 5715 | 6185 → 5685 | 6180 → 5684 |
| Booking | 5983 → 5483 | 5965 → 5463 | 5933 → 5438 | 5946 → 5440 |
| Tasks | 5966 → 5453 | 5966 → 5466 | 5916 → 5433 | 5932 → 5449 |
| Members | 3987 → 3501 | 3963 → 3498 | 3960 → 3466 | 3961 → 3479 |

### API breakdown

Production build, warm, +240 ms DB RTT. SQL cursor times include transport and exclude transaction setup/teardown and pool checkout. Endpoint duration includes those costs. Counts are statements per HTTP request. The two booking rows distinguish lookup by current session from an explicit session ID.

| Version | FastAPI endpoint | Statements | Handler p50 (ms) | Summed cursor spans p50 (ms) |
| --- | --- | --- | --- | --- |
| after | /api/v1/admin/members | 4 | 2461 | 1474 |
| after | /api/v1/booking/current | 12 | 4432 | 3435 |
| after | /api/v1/booking/current | 13 | 4675 | 3681 |
| after | /api/v1/me | 1 | 984 | 490 |
| after | /api/v1/sessions/current | 6 | 2950 | 1959 |
| baseline | /api/v1/admin/members | 5 | 2704 | 1717 |
| baseline | /api/v1/booking/current | 13 | 4675 | 3680 |
| baseline | /api/v1/booking/current | 14 | 4916 | 3924 |
| baseline | /api/v1/me | 2 | 1230 | 736 |
| baseline | /api/v1/sessions/current | 7 | 3200 | 2210 |


## What causes the delay

1. **Proximity to PostgreSQL matters even in local development.** The configured development API is on localhost, but the configured PostgreSQL pooler hostname is in `ap-southeast-2` (Sydney). Five TCP handshakes from the development machine had a median of 244 ms. The live local API answered `/health` in 0.17–0.95 ms and `/ready` in 1.11–1.40 s in four probes. Railway answered the same endpoints in 38–639 ms and 0.87–1.18 s. Readiness includes pool checkout, pre-ping, a trivial query and connection return. These probes do not isolate database CPU time. The management API did not grant access to independently verify the project's primary DB region. [Readiness and engine configuration](../../../backend/app/main.py)
2. **Every screen waits for a fresh membership response.** The root waits for request context, resolves the selected view and fetches `me`. Profile can render then. Members and the three operator views start another authenticated request afterwards. Center, Booking and Tasks all fetch `booking/current`, with some links selecting the session explicitly. The handler gathers tasks, sessions, alerts, confirmed booking, counts, candidates and assignees sequentially. Matchday starts a separate Server Action after its RSC shell mounts. Its warm delayed response took 3,209 ms before and 2,960 ms after the patch. Baseline RSC first byte across destinations was 10 ms median. A quick streaming first byte is therefore a poor indicator of when the new page is usable. [Root screen](../../../frontend/src/app/page.tsx) · [Operator screen](../../../frontend/src/app/booking-center.tsx) · [Workspace queries](../../../backend/app/bookings.py) · [Matchday reads](../../../frontend/src/app/registration-actions.ts)
3. **Warm navigation still requests the same data.** The recorded click sequence issued one dynamic RSC request per click, with an additional Server Action on each Matchday revisit. No complete prefetched authenticated destination served any of these clicks. Cache Components and partial prefetching are enabled. Two links explicitly disable prefetching. The Matchday QueryClient initializer ran five times in each production-build profile, for the initial visit and four returns. Development ran it ten times with Strict Mode. The 30-second Matchday polling interval does not preserve the cache across unmounts. In the patched Chrome run, Booking → Tasks retained the same main and dock DOM nodes even though it fetched the workspace again. Returning to Matchday replaced both and created a new QueryClient. [Next configuration](../../../frontend/next.config.ts) · [Matchday provider and query](../../../frontend/src/app/matchday.tsx)
4. **Session verification was inexpensive with a valid warm token.** Baseline medians for proxy claims and session lookup were 0.99 ms and 0.40 ms, respectively. A separate direct measurement of FastAPI JWT validation took 6.17 ms for the first local JWKS fetch and 0.063 ms median for 100 warm verifications. No provider HTTP requests occurred during the warm delayed production-build samples. Claims are still checked in the proxy, and FastAPI still verifies each JWT. A local provider does not predict a real refresh or signing-key rotation. Membership data is explicitly fetched with `no-store`. [Proxy](../../../frontend/src/proxy.ts) · [API client](../../../frontend/src/lib/membership.ts) · [JWT validation](../../../backend/app/identity.py)
5. **Production adds a separate geographic hop.** The active Vercel production deployment reported function region `iad1`. An uncached GET to the dynamic auth callback without a code returned 307 with a `sin1::iad1::…` request ID, confirming Singapore ingress and US East execution for that invocation. The home document's cache HIT only identified ingress. The active Railway deployment reported Singapore (`asia-southeast1-eqsg3a`). These are runtime observations. Exact signed-in production latency and Railway-to-primary-DB RTT were not measured. [Vercel response headers](https://vercel.com/docs/headers/response-headers)

## Fixes and next decisions

| Priority | Change | Impact and effort | Correctness and trade-off |
| --- | --- | --- | --- |
| Applied locally | Show the router's real pending state on the activated link. | High perceived impact, small change. Feedback is visible while the destination is waiting. | Retains native link navigation, semantics, prefetch settings and focus. A short Thai status is available to assistive technology. [Link component](../../../frontend/src/app/navigation-link.tsx) |
| Applied locally | Look up an existing application member before attempting first-time insertion. | Removes one SQL statement per protected API call for existing members. | Reads current role and status on every request. New members incur a lookup, use the existing unique key and conflict handling, then read the canonical row. Simultaneous first logins are covered in the membership test. [Provisioning](../../../backend/app/membership.py) · [Regression](../../../backend/tests/test_membership.py) |
| 1 | Use an isolated local database for development. For production, confirm the DB primary, then trial a Singapore Vercel Function alongside the Singapore API and compare authenticated route timings. | High potential, low code effort. Direct database placement has the largest measured multiplier. | Region selection needs owner review and a new deployment. A frontend region change removes only the web-to-API detour. A DB move has different operational cost and needs separate evidence. |
| 2 | Reduce serial work in the operator read path. Fetch the fields needed per view, or group related reads within the authorized transaction. Return the presentation identity with an already-authorized response where that can remove the separate `me` round trip. | High impact on real data completion, medium implementation effort. | Keep role/ownership filters, transaction locks and session selection. Running queries concurrently on one transaction connection is unsuitable. Parallel HTTP requests can waste pool capacity and perform unwanted work before membership is known. |
| 3 | Render a non-sensitive destination shell immediately and stream protected content into it. Start with operator views and keep navigation mounted if that improves repeat transitions. | High impact on time to the destination shell, moderate effort. | A neutral shell can be shown while verifying membership. Names, roster, alerts, admin controls and counts require a current authorization decision. |
| 4 | Evaluate a persistent, in-memory QueryClient for return visits and background revalidation. Prefetch lightweight shells or on intent, then measure request volume. | Medium impact on revisits, medium effort. Full eager prefetch can multiply expensive workspace requests. | Include user and session in keys, clear on logout/account switch/authorization failure, gate private views, invalidate after mutations, recheck registration revisions and capacity on submit. Retain backend authorization and concurrency checks. |

**Route decision.** Keep `/?view=…` for the next iteration. Both development and the production build can complete the exact same route and authorization sequence in tens of milliseconds with local PostgreSQL. Changing URLs alone leaves all expensive remote calls on the critical path. Separate routes and shared layouts become worthwhile if measured shell latency or preserving navigation state is still a problem after the smaller changes.

**Verification.** `make check` passed lint, formatting, type checks, 27 backend tests and the frontend production build. Its 33 DB-dependent tests skipped in the default environment. `make test-postgres` passed all 35 tests selected by the isolated PostgreSQL suite, including concurrent first provisioning, membership changes, registration and booking concurrency. The frontend has no standalone test script. The browser runs exercised all six screens of the current working tree. No migration, production setting, push or deployment was part of this audit.
