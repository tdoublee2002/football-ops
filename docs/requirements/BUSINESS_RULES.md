# Business rules — booking lifecycle

All times in this document are Asia/Bangkok (UTC+7). `Wednesday review` is 22:00 Wednesday; actual venue cancellation cutoff is midnight at the end of Wednesday (Thursday 00:00). There is a two-hour operational buffer. The review time and venue cutoff are distinct. Treat exact times inclusively at the start of the late phase. Never assume a cancellation succeeded until the venue confirms it.

## Shared rules (confirmed)
- Confirmed headcount N excludes waitlisted and withdrawn people, includes guests. Minimum 12; maximum 21.
- 12–17: two teams, minimum 1h, target 1.5h. 18–21: three teams, minimum 1.5h, target 2.5h.
- Preferred slot search: Saturday 12:00–18:00, Sunday fallback (working assumption to reconfirm, including ordering vs duration and week identity). Venue: Polo Football Park, POLO 1–4.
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

30-minute booking increments are a proposed interpretation, not independently verified with venue. Source data is 15-minute cells. Do not round up beyond actual availability. Confirm allowed increments and tie-breaking for fractional durations before production activation.

## Process A — pre-booking (no confirmed booking)
1. Search availability before opening registration. If no suitable candidate, remain SEARCHING; notify/open registration only when a suitable slot is found.
2. Sunday through strictly before Wednesday 22:00: seek a three-team duration regardless of current headcount. Request human phone booking promptly for suitable available 1.5–2.5h (use matrix). If below target, keep looking for a better option. Equal candidates go to Admin selection. Do not assume a candidate is booked.
3. From Wednesday 22:00 through Friday: N 0–11 → wait; N 12–17 → Admin/human decides whether to proceed with two-team booking, Avatar performs assigned booking; N 18–21 → request three-team booking (Avatar or Admin). Apply corresponding duration matrix. The Wednesday 22:00–midnight period uses these late rules even though venue cancellation remains possible until midnight.
4. No confirmed booking when phone attempt fails: keep the unbooked state and notify/re-evaluate; candidate may be stale, re-check as needed. No phantom booking.
5. Saturday/Sunday last-minute booking rules outside specified windows, booking permission and search ordering are open; do not invent rules or activate this automation until approved.

## Process B — post-booking optimization
Triggered daily and by headcount/availability changes, independently of Wednesday Review. Work against confirmed actual duration and dynamic headcount targets.
- N 0–11 before Wednesday 22:00: wait; can seek a better slot, no automatic cancellation from this process. After Wednesday review time, request human decision for insufficient count (do not duplicate Process C cancellation task). After midnight, do not assume penalty-free cancellation.
- N 12–17: target 1.5h; N 18–21: target 2.5h.
- Actual shorter than target: attempt extension with human assistance; if unavailable, search better candidate; keep old confirmed booking until replacement is explicitly confirmed.
- Actual longer than target before Wednesday 22:00: assess; avoid repeated calls to shorten while headcount may change. At Wednesday review, Admin decides reduce/keep for 12–17 when excess. After review time, request reduction when appropriate, honoring explicit keep decision (persistence/reset semantics open).
- Actual equals target: stop active optimization but keep monitoring. Resume when confirmed count or relevant availability changes. Happy Case A = 12–17 & 1.5h; B = 18–21 & 2.5h. No need to force three teams if two-team booking fits. UI wording: `จำนวนคนและเวลาจองลงตัว`, never expose “Happy Case”.
- Any failed change/extension/reduction leaves old confirmed booking unchanged; inform Admin. A replacement may be committed only after venue confirms it; coordinate old-slot release with venue to avoid double bookings. If slot changes, send notification with old/new details; participants remain registered until they choose to withdraw.

## Process C — Wednesday review (independent critical gate)
Run every Wednesday at 22:00 even if optimization previously reached Happy Case. Applies to an existing confirmed booking.
- 0–11: create urgent cancellation action, contact venue before midnight; no automated cancellation. Actual booking remains confirmed until result recorded. Escalate unassigned/failed/time-sensitive task; exact retry/escalation interval open.
- 12–17: if excess duration, ask human reduce or keep; otherwise retain and continue regular optimization if shorter. Do not automatically cancel.
- 18–21: keep booking, continue post-booking optimization if necessary.
- If no confirmed booking: use late pre-booking rules, not cancellation.
- Separate review deadline from actual cutoff. After cutoff, human decision; never present late cancellation as free or guaranteed.

## Scheduled triggers (proposed schedule, GMT verified by owner)
Job | Bangkok | GMT cron
---|---|---
Weekly initialization | Sun 09:00 | `0 2 * * 0`
Availability check | every 15m | `*/15 * * * *`
Daily review | daily 09:00 | `0 2 * * *`
Wednesday review | Wed 22:00 | `0 15 * * 3`

Every trigger is idempotent. Backend checks actual state before external requests. Weekly and daily jobs coincide Sunday 09:00; design ordering or make both safe to run concurrently. Sunday fallback session must not be overwritten by next-week initialization. Weekly identity/rollover is open. Recover missed critical jobs without silently bypassing deadline. No production cron jobs enabled yet. Test fixture for every boundary, duration row, failed action, stale candidate, duplicate trigger, count change and Wednesday review even in matched state.
