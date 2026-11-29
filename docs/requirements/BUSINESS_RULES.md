# Business rules — booking lifecycle

All times in this document are Asia/Bangkok (UTC+7). `Wednesday review` is 22:00 Wednesday; actual venue cancellation cutoff is midnight at the end of Wednesday (Thursday 00:00). There is a two-hour operational buffer. The review time and venue cutoff are distinct. Treat exact times inclusively at the start of the late phase. Never assume a cancellation succeeded until the venue confirms it.

## Shared rules (confirmed)
- Confirmed headcount N excludes waitlisted and withdrawn people, includes guests. Minimum 12; maximum 21.
- 12–17: two teams, minimum 1h, target 1.5h. 18–21: three teams, minimum 1.5h, target 2.5h.
- Search both Saturday and Sunday 12:00–18:00 Bangkok. Prefer Saturday for equally suitable durations. Venue: Polo Football Park, POLO 1–4.
- Select primarily by suitable duration. Equally suitable slots: show alternatives to Admin, do not arbitrarily book multiple slots.
- Availability is a candidate, not a reservation. Human confirms with the venue. Store actual booking separately from candidate.

### Player registration

An approved member submits their entire desired party, including guest-only parties. Omission withdraws just that entry. Names may match. Keep active identities and ordering when editing. Rejoining after withdrawal creates a new entry. Registration and withdrawal close exactly at the authoritative kickoff. Open unconfirmed sessions use the proposed kickoff; confirmed bookings use the confirmed kickoff. A missing kickoff or closed state blocks changes. Admins have no roster override in M2.

Under the session lock, withdrawals free places first. Fill vacancies from the oldest eligible waiting entries before newcomers. A new party enters in self-then-submitted-guest order. Only confirmed people count towards the booking headcount.

### Duration decision matrix
Available contiguous time | 2 teams | 3 teams
---|---|---
0.5h | no booking | no booking
1h | book 1h | no booking
1.5h | book 1.5h | book 1.5h
2h | book 1.5h | book 2h
2.5h | book 1.5h | book 2.5h
3h or more | book 1.5h | book 2.5h

30-minute booking increments are a proposed interpretation, not independently verified with venue. Source data is 15-minute cells. Do not round up beyond actual availability. Choose the longest permitted increment within the available interval and target. Venue verification remains a live gate.

## Process A — pre-booking (no confirmed booking)
1. Search availability before opening registration. If no suitable candidate, remain SEARCHING; notify/open registration only when a suitable slot is found.
2. Sunday through strictly before Wednesday 22:00: seek a three-team duration regardless of current headcount. Request human phone booking promptly for suitable available 1.5–2.5h (use matrix). If below target, keep looking for a better option. Equal candidates go to Admin selection. Do not assume a candidate is booked.
3. From Wednesday 22:00 through Friday: N 0–11 → wait; N 12–17 → Admin/human decides whether to proceed with two-team booking, Avatar performs assigned booking; N 18–21 → request three-team booking (Avatar or Admin). Apply corresponding duration matrix. The Wednesday 22:00–midnight period uses these late rules even though venue cancellation remains possible until midnight.
4. No confirmed booking when phone attempt fails: keep the unbooked state and notify/re-evaluate; candidate may be stale, re-check as needed. No phantom booking.
5. On the match weekend, wait below 12. At 12–21 an Admin must approve before the contact task is released. Exclude elapsed starts. Production venue permission remains open.

## Process B — post-booking optimization
Triggered daily and by headcount/availability changes, independently of Wednesday Review. Work against confirmed actual duration and dynamic headcount targets.
- N 0–11 before Wednesday 22:00: wait; can seek a better slot, no automatic cancellation from this process. After Wednesday review time, request human decision for insufficient count (do not duplicate Process C cancellation task). After midnight, do not assume penalty-free cancellation.
- N 12–17: target 1.5h; N 18–21: target 2.5h.
- Actual shorter than target: attempt extension with human assistance; if unavailable, search better candidate; keep old confirmed booking until replacement is explicitly confirmed.
- Actual longer than target before Wednesday 22:00: assess; avoid repeated calls to shorten while headcount may change. At Wednesday review, Admin decides reduce/keep for 12–17 when excess. After review time, request reduction when appropriate, honoring explicit keep decision (persist for the same count band and actual booking identity).
- Actual equals target: stop active optimization but keep monitoring. Resume when confirmed count or relevant availability changes. Happy Case A = 12–17 & 1.5h; B = 18–21 & 2.5h. No need to force three teams if two-team booking fits. UI wording: `จำนวนคนและเวลาจองลงตัว`, never expose “Happy Case”.
- Any failed change/extension/reduction leaves old confirmed booking unchanged; inform Admin. A replacement may be committed only after venue confirms it; coordinate old-slot release with venue to avoid double bookings. If slot changes, send notification with old/new details; participants remain registered until they choose to withdraw.

## Process C — Wednesday review (independent critical gate)
Run every Wednesday at 22:00 even if optimization previously reached Happy Case. Applies to an existing confirmed booking.
- 0–11: create urgent cancellation action, contact venue before midnight; no automated cancellation. Actual booking remains confirmed until result recorded. Escalate unassigned/failed/time-sensitive task; remind the Admin at 22:15, escalate to the Admin and assignee at 23:00 and 23:45, and record manual resolution required at midnight.
- 12–17: if excess duration, ask human reduce or keep; otherwise retain and continue regular optimization if shorter. Do not automatically cancel.
- 18–21: keep booking, continue post-booking optimization if necessary.
- If no confirmed booking: use late pre-booking rules, not cancellation.
- Separate review deadline from actual cutoff. After cutoff, human decision; never present late cancellation as free or guaranteed.

## Scheduled triggers (approved GMT schedule, activation pending)
Job | Bangkok | GMT cron
---|---|---
Weekly initialization | Sun 09:00 | `0 2 * * 0`
Availability check | every 15m | `*/15 * * * *`
Daily review | daily 09:00 | `0 2 * * *`
Wednesday review | Wed 22:00 | `0 15 * * 3`

Every trigger is idempotent. Backend checks actual state before external requests. Weekly and daily jobs coincide Sunday 09:00; design ordering or make both safe to run concurrently. Sunday fallback session must not be overwritten by next-week initialization. The week key is the intended Saturday in Bangkok. Sunday 09:00 prepares the next week while an unfinished Sunday game remains current. Recover missed critical jobs without silently bypassing deadline. No production cron jobs enabled yet. Test fixture for every boundary, duration row, failed action, stale candidate, duplicate trigger, count change and Wednesday review even in matched state.

## M4 decision and event contract

Rank by attainable duration, then Saturday over Sunday, then smallest absolute difference from 13:00 Bangkok. Equal best choices require Admin selection. Every venue-derived selection, automatic task creation and contact start takes a new observation. Observation TTL is 15 minutes by default. An unknown provider response authorizes no contact. Existing bookings require Admin approval to move to another day. The entire slot must fit the 12:00–18:00 weekend window. With a zero-minute preparation buffer, kickoff must still be strictly later than the current instant. Recheck eligibility, ranking and O1.3 approval before contact.

Registration opening, changes in confirmed count, contact outcomes, booking changes and the scheduled boundaries feed the same session evaluation. Opening registration prepares the member event with the proposed field, time, duration and unconfirmed status. A confirmed change prepares the previous and new booking details in the same transaction. Existing participants retain their identities and can withdraw before the authoritative kickoff.

At Wednesday review the insufficient-count cancellation takes precedence over the ordinary human-review recommendation, including after a previous KEEP. In-progress calls retain exclusive ownership until the assignee records an outcome or acknowledges stopping. A critical cancellation intent stays visible during that conflict. A late recovery uses actual execution time and transitions to manual resolution after midnight. Real-world alternative offers require Admin disposition. A confirmed discrepancy is recorded and escalated for reconciliation; changing fields or times requires verified old-slot release.

## Confirmed M5 communication rules

The [M5 recipient matrix and escalation policy](../implementation/M5_OPERATIONS.md) govern projections from business events. O7–O9 govern retention, bounded retries and account-specific installation consent. Guest promotions go to their responsible member. Inbox reads, push delivery and manual sharing have no effect on booking or participant state.
