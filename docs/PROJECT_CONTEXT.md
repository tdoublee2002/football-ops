# Football Ops project context

## Objective

ไอ้ลัค helps a private group organize its weekly game at Polo Football Park. The organizer used to check the venue website, post a numbered list in Messenger and track payments by asking players to remove their names after transferring. The first priority is booking and roster coordination. Fee collection can follow later.

## Current production infrastructure

Before starting new work, compare GitHub main with active production releases and reconcile upstream changes while preserving local edits. The owner runs `make dev` from the main project folder and tests the current working tree at http://localhost:3000. Both application servers reload from that tree. Manual testing uses Facebook authentication and the existing Singapore Supabase database via the local API and its restricted runtime role. Local actions affect real records. The development launcher never applies production migrations. Publish the same reviewed changes after tests pass and release gates are approved. Automated tests continue to use isolated fixtures.

The owner approved the booking and notification release on 2026-11-29. The Singapore application schema was backed up before applying the two approved migrations, and its revision was verified at `0006_notifications`. The existing membership UUID and permissions were preserved. There were no sessions, participants, bookings, or tasks at migration. Production Cron has zero active jobs, live venue polling is inactive, and external push delivery is disabled. Facebook sign-in and approved Admin access were verified at the earlier Singapore cutover. The [cutover record](implementation/SUPABASE_REGION_MIGRATION.md) includes measurements, deployment identifiers and recovery instructions.

## Why the current flow looks this way

- Players hesitate to sign up without a day and time. Find a suitable slot first, open registration with the proposed details, and show what the venue has actually confirmed. Admin assigns a human Avatar to call the venue or handles the call personally.
- Holding a slot early can prevent losing it while the group fills up. Repeated calls to shorten a booking strain the relationship with the venue. The independent Wednesday review at 22:00 Bangkok gives the organizer two hours to act before the midnight cutoff. See the [three booking processes and duration matrix](requirements/BUSINESS_RULES.md).
- When the time changes, tell players the old and new details and let each decide whether to withdraw. The group keeps its roster. Guests count individually toward 21 and retain a responsible member. Messenger remains the group's familiar way to share the match link. See [membership and communication](requirements/PRODUCT_REQUIREMENTS.md).
- The owner chose the Electric Club direction in round six and the Matchday First A1 layout in round seven. Round eight supplied the canonical composition. The later simplified SVG lost the chosen proportions and layering, prompting the V2 reference pack. Start UI work from the [reference index and visual review gate](design/references/README.md).
- Keep the booking rules together in FastAPI. Supabase Cron triggers evaluations, and the venue adapter reads availability. Only a recorded human outcome can change a confirmed booking. See [architecture](architecture/ARCHITECTURE.md).

## Historical implementation baseline reviewed on 2026-11-28

The [approved-member Matchday home](../frontend/src/app/matchday.tsx) renders the booked A1 state using illustrative data. The [320px reference comparison](design/reviews/a1/comparison-320.png) and [390px capture](design/reviews/a1/matchday-390.png) are ready for owner review. The root layout self-hosts LINE Seed Sans TH and EN Regular and Bold. Mixed-script rendering was verified through Chrome DevTools. The roster preview is local. Real roster registration, booking and scheduling are pending. M1 implements membership independently of the fixture. M0 now includes [liveness and DB readiness](../backend/app/main.py), exact-origin CORS, a private Alembic baseline and isolated PostgreSQL verification.

Read-only infrastructure check: Vercel project `football-ops` is accessible through its team connection and dashboard. The production overview showed `main/frontend` at `fa30863` and a ready deployment. Railway showed `football-ops-api` in production with a successful deployment and the public health route returned OK. The documented Supabase ref responded at its public signing-key endpoint, but the connected account could not read its project metadata. Access from Railway to the database and end-to-end Facebook sign-in remain unverified.

The owner has designated Codex as the primary development partner. The owner approved the implementation roadmap. The [working agreement](../AGENTS.md) and [decision register](implementation/DECISIONS.md) govern confirmed changes.

## Next work and open decisions

M0 was implemented locally. M1 adds Facebook SSR PKCE, FastAPI ES256/JWKS verification, first-access provisioning, a verified-UUID bootstrap procedure and membership management. The owner confirmed that real Facebook test accounts and an isolated Meta/Supabase environment are unavailable. Local browser verification used two isolated sessions, a loopback OAuth/JWKS fixture with S256 challenge verification, the actual Next.js callback and FastAPI, and disposable PostgreSQL. On 2026-11-29, after the approved Supabase migration to 0002_members, the owner verified that their real authenticated session reached the pending membership screen through the local API. The owner separately verified the UUID and authorized first-admin bootstrap. The database returned ADMIN/APPROVED after commit. Production Railway-to-database access remains unverified. M2 now connects A1 and Option D to persistent, transactionally reconciled registrations. See the [implementation plan](implementation/IMPLEMENTATION_PLAN.md) and [decision register](implementation/DECISIONS.md).

The [original private ChatGPT conversation](https://chatgpt.com/c/6b0a8db0-9360-83ec-8d1e-1f7caad96707) contains the design rounds and alternatives considered. Use it for rationale when accessible and check later owner decisions before treating an early suggestion as a rule.

## Internal Release 0.1 candidate

M0/M1 checkpoint: `bc4bd60`. M2 has been exercised with two approved accounts, local OAuth/JWKS, the production-built frontend and isolated PostgreSQL. Both browsers saw the same full roster after reload, then a withdrawal promoted the waiting member. A second tab submitting an older draft recovered the committed guest-only registration; renaming the guest persisted across refresh. See [390px capture](design/reviews/m2/home-390.png). On 2026-11-29 the owner authorized migration to 0003_matchday on the real Supabase project. The API runtime role read all three empty M2 tables, and the signed-in local Chrome session displayed “ยังไม่มีนัดเตะ”. Creating the first real match is a separate operator action.

## M3 local internal review

The operator selects among proposed slots, creates work and assigns an approved avatar or admin. Only that assignee records the venue response. The current booking survives failed or unanswered calls. The local migration is 0004_booking_tasks. On 2026-11-29 the owner approved production M2–M3 and the hosted revision was verified at 0004_booking_tasks. The API runtime role read all booking tables and the event view. There were zero sessions and bookings at release. Role-specific pages are reachable from Profile. For the browser evidence and remaining gates see the [M3 review](design/reviews/m3/README.md).

## M4 local acceptance scope

M3 checkpoint 2dbc994 was pushed to main and deployed on Railway and Vercel. Production Supabase was verified at 0004_booking_tasks. The M4 handoff's older production assumption is historical. M4 uses local revision 0005_booking_automation, an offline provider, isolated PostgreSQL and local OAuth fixtures. O1–O3 business decisions are recorded in the decisions register. Activation is separate from local acceptance. See the [operations guide](implementation/M4_OPERATIONS.md).

## M5 local handoff

M4 is accepted locally and preserved at f360649 on codex/m4-before-notifications. The Singapore production database was inspected read-only at 0004_booking_tasks with zero active Cron jobs. Vercel’s production alias reported READY at e9f4c5e. The local M5 migration is 0006_notifications. See [M5 acceptance](implementation/M5_ACCEPTANCE.md) and [operations](implementation/M5_OPERATIONS.md) for test evidence and physical-device gates. The owner subsequently approved the schema migration and code release. Physical-device testing and separate approval remain requirements for activating real delivery and scheduling.

## First real match

Admin Booking now provides the manual registration-opening flow from the empty state. The owner chooses the actual details before opening a real session. An approved member can join a proposed or confirmed future match. The next live check needs an actual friend's Facebook account and the owner's intended match details. Meta access for non-testers, real phone delivery and M6 operational checks remain outstanding.

## Public privacy and deletion requests

The signed-out login links to `/privacy`. Both `/privacy` and `/data-deletion` are public, static Thai pages. The owner receives deletion requests by email and verifies the requester before any manual action. Configure Meta with the data deletion **instructions URL**. Business verification is owned by the organizer. Public pages alone do not enable Facebook Login for non-testers.

## Username registration

Username/password registration uses the existing Supabase project and membership approval. The owner checks pending applicants through Messenger. Password signup requires a server-only Supabase secret in FastAPI. The contact email is neither a login nor proof of identity. No database migration or email delivery is required. For a forgotten password, the organizer must verify identity independently before arranging a manual reset for the matching Auth UUID.
