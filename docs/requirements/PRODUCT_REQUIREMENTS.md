# Product requirements

## Goal (confirmed)
A private web application for a group of friends who play football weekly at Polo Football Park. Reduce manual venue availability checks, registration coordination, and booking follow-ups. Replace manual roster editing in Facebook Messenger with a trustworthy shared session state. Payments, bank QR verification, and fee collection are future scope, not MVP.

## Actors
- Player: approved member; view weekly session, confirmed roster and FIFO waiting list; join, add guests, withdraw, read in-app notifications, edit own display name.
- Admin: approved member with ADMIN role; manage membership, avatar assignments, booking candidates, decisions and tasks; can perform booking actions personally.
- Avatar: a human member (not an AI agent), designated by Admin via `is_avatar`; contacts venue and records outcomes. Avatar can still act as a player. Admin selects assignee. Avatar sees own assigned tasks; Admin sees all.
- Scheduler: internal machine actor; triggers business evaluations, not phone bookings.

## Access
Use Supabase Auth for username/password or Facebook OAuth. Username registration collects a separate unverified contact email. Do not use it for login, account linking or recovery. New auth users are PENDING until approved. Membership states PENDING/APPROVED/REJECTED/SUSPENDED; roles PLAYER/ADMIN. Authenticated does not imply approved. Enforce server-side role and membership on every relevant action. FastAPI provisions PLAYER/PENDING on first authenticated access. Bootstrap the first approved admin manually by verified Supabase UUID. Preserve at least one approved admin when editing membership.

## Registration (confirmed)
Registration opens only after a suitable proposed pitch/time is found. Distinguish proposed time from venue-confirmed time. Capacity is 21 people, including guests; count confirmed participants only for decision rules. Each approved member may have one active self entry per session and may register just their guests. A withdrawn member can rejoin with a fresh FIFO position before kickoff. Guest has no account, is entered by a sponsor and counts as one participant. Sponsor remains responsible for each guest. A player withdrawing chooses which sponsored guests also withdraw; remaining guests stay registered with the same sponsor. Guests can be withdrawn separately by their responsible member. Waitlist is FIFO, automatic promotion when a confirmed spot becomes available; apply all changes transactionally. No extra entry when duplicate requests are retried. Waiting players are not included in confirmed count. No forced re-registration after a booking time change; notify and let each person decide whether to remain or withdraw.

## Communication
In-app notifications for all approved members. Web Push only Admin and Avatar, opt-in on supported devices. Messenger: generate latest shareable text and app link; manual sharing, no Messenger API integration. Do not automate phone calls; a human contacts venue and records confirmed outcomes. In-app notifications remain useful even if push fails.

## Out of scope
Payments and bank API/slip verification; public multi-club marketplace; team formation/league tables; autonomous booking or cancellation; native mobile applications; chat integration; additional authentication providers. Do not expand schema for these without owner approval.

## Product success
Members can understand confirmed/proposed date/time, venue, roster and own registration at a glance. Admin sees actionable exceptions and their reasons, not generic analytics. Avatar knows exactly what to request and can record the result. Scheduler prevents unnecessary manual availability checks without hiding booking uncertainty or missing the Wednesday deadline.

M4 adds session-specific automated recommendations, independent Wednesday review and critical alerts on the Admin/Avatar work screens. Admins may prepare a future week while an unfinished Sunday match remains the player home. The assigned human reports different terms offered or already confirmed by the venue. Admin resolves these exceptions. Real notification delivery and production venue access require separate activation.
