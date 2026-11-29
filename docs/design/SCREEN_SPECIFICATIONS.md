# Screen specifications — MVP

10 primary screens agreed; player list/guest/withdraw/slot selection/task result can be sheets or subviews. Keep role-based navigation. Admin and Avatar are also members with player capabilities; provide clear route back to player experience. Navigation exact routes proposed, no duplicate player-list screen needed. No user-facing “Happy Case”.

| ID | Screen | Main content and actions |
|---|---|---|
| S01 | Login | Ego Awakening hero with a cropped football pitch and the two-line headline “Awaken / your ego.” The white surface offers username/password sign-in, a three-field signup form and the existing Facebook button. |
| S02 | Membership approval | Pending status and sign out; separate rejected/suspended copy, no access to roster. |
| S03 | Matchday Home | A1: logo/notification, tilted pitch graphic, Matchday., white overlapping panel, status, date, time, field, count, avatar stack, available spaces, one full-width registration CTA, shared floating member navigation. Show proposed vs confirmed facts explicitly. |
| S04 | Notifications | Chronological personal notifications; read/unread/empty; click to relevant authorized screen; mark read/all. |
| S05 | Profile | display name, membership identity, membership, role-specific push opt-in/unsubscribe, sign out. |
| S06 | Admin Action Center | confirmed headcount/booking/tasks/membership, urgent actionable item with reason, actual/target, owner, due time. All-clear empty state. |
| S07 | Booking Management | Actual booking distinct from candidate slots; select equal candidates; review decisions; historical changes/failures; show deadline. |
| S08 | Task Management | status, type, due, assignee, assign/reassign eligible avatars/admin; pending/in-progress/result, obsolete/failed. |
| S09 | Member Management | pending requests approve/reject, approved members, avatar toggle and membership actions, safe role changes. |
| S10 | My Tasks / Detail | assigned jobs only, field, date/time, current vs requested, contact instruction, copy text, start, result success/fail/cannot contact, notes. Admin can handle own assigned tasks. |

## S03 state behavior
- SEARCHING: explain searching, no registration before suitable candidate. Do not fabricate time/field. Show upcoming date only if established.
- REGISTRATION_OPEN: show proposed slot and `รอยืนยันการจอง`; joining enabled.
- BOOKED: show actual confirmed field/time and `จองสนามแล้ว`; show counts and actions while registration allowed.
- Time change event: highlight old/new confirmed details and notify, allow keep/withdraw; no forced re-registration. If change failed, old actual still displayed.
- Full: show 21/21, initial CTA stays `ลงชื่อเตะบอล` and the sheet explains waiting-list placement; waiting count separate. An existing party uses `จัดการการลงชื่อ` and shows waiting positions; explicit withdrawal action; don't label waiting as confirmed. In progress/completed/cancelled: no registration; show factual status/reason; date/time only if known.
- Zero people: clear empty roster rather than fake avatars. Player count is server-authoritative. Handle error/retry and loading; preserve last known facts with stale indicator, don't display stale candidate as confirmed.

## Sheets and subviews
Player list: numbered confirmed vs FIFO waiting sections; sponsor attribution for guests; current user's own/guest actions; no private email. Option D registration opens one bottom sheet for self and guests. Select self initially. Each guest has an independent name field. Show the total and a count-aware confirmation action. After submission the same entry manages participation, including explicit individual withdrawals. Keep notifications in the header. Withdraw: explicit self + checkbox choices for each sponsored guest; remaining stay and sponsor remains responsible. Select slot: compare actual durations and fields, show freshness; equal options; selection does not reserve. Assign: eligible approved avatars/admin; due and reason; result screen captures confirmed actual facts and outcome. Booking review: keep/reduce/proceed based on phase; cancellation deadline prominent. Messenger share: current status/date/time/field/count/link, copy, manual paste; no false confirmed label.

## Member navigation

After sign-in every role sees the same fixed bottom bar, including on membership status and empty Matchday screens. The order is จองสนาม, หน้าหลัก, สมาชิก, โปรไฟล์. Center the Home icon on the viewport midpoint. Highlight the screen actually displayed. Existing authorization and route handling apply. Reserve scroll space below the final action and keep modal sheets above the bar. The signed-out login screen has no dock. [Matchday at 390 × 844](reviews/member-navigation/home-390.png) · [Scrolled Members at 320 × 568](reviews/member-navigation/members-320.png).

## UX constraints
1–2 taps for common player actions, no push prerequisite for player. iOS Home Screen installation and user gesture for push opt-in, explain only to admin/avatar. In-app remains source of truth. Admin mobile Action Center prioritizes actions; desktop may use sidebar/master-detail. Preserve Electric Club branding across roles. Use safe-area and keyboard-aware sheets; accessible dialog focus; no dead controls. Mockup data (5 Dec 2026, 13:00–15:30, 18/21) illustrative, not live state. For visual regression, compare A1 composition against the canonical `references/01-matchday-a1.png` and capture actual browser screenshots; not an exact screenshot export.

## V2 screen references
See [reference index](references/README.md) for 21 screen/state references and the component board. Use the canonical A1 home first with the shared member navigation below. Roster remains a Home subview. The supporting images are illustrative and do not replace approved functionality, role guards, or unpictured states.

M3 internal review implements S06/S07/S08/S10 from the role-aware Profile. Admins open Action Center from Profile and follow active tasks from Action Center or Booking. Assigned avatars open their tasks from Profile. An assigned avatar sees the old and requested slots, contact instructions and explicit outcomes. No completed venue action is inferred from starting contact. Slot alternatives can be entered manually until the availability adapter exists.

M4 augments the existing booking screens with a week selector, decision reason, confirmed headcount, target minutes, observation freshness and critical deadlines. Admin acts on alternative offers and discrepancies. Assigned staff see an obsolete-contact warning and can acknowledge cessation. The work screens refresh while visible and on return to the tab. Existing Matchday and registration composition are preserved.

## S01 · Ego Awakening

Use the wordmark ไอ้ลัค. above the two-line English headline, followed by อย่าฝากชะตาไว้ที่ปลายเท้าของผู้อื่น. The white login surface reads ปลดล็อกอีโก้ของนาย and ยืนยันตัวตนก่อนลงสนาม. The button pairs the Facebook mark with เข้าสู่ระบบด้วย Facebook. The footer reads สำหรับสมาชิกกลุ่มเท่านั้น.

Keep the hero lettering white on Electric Blue in both browser color schemes. Place a thin Light Blue football pitch outline partially beyond the right edge. On desktop the hero sits above the same curved surface, with the heading and action side by side. A single 760 ms entrance staggers the pitch graphic, masked headline lines, subtitle and surface. Reduced motion shows the final composition immediately. The form is interactive throughout.

Visual review: [390 × 844](reviews/ego-login/login-390.png), [360 × 800](reviews/ego-login/login-360.png), [430 × 932](reviews/ego-login/login-430.png), [desktop](reviews/ego-login/login-1440.png), [recorded entrance](reviews/ego-login/entrance-390.mp4).

## M5 communication screens

S03 opens personal notifications through the bell, including when there is no current match. A small unread indicator is also announced in the bell label. S04 uses the shared pitch header, an opaque surface and distinct read/unread rows. Selecting an item marks it read and opens its authorized destination. S03 offers a share sheet with selectable text, copy feedback and native sharing where supported. S05 houses installation guidance and the eligible organizer’s per-device push opt-in. The four-item member dock is shared across these screens.

In the Admin Booking empty state, “เปิดนัดให้ลงชื่อ” expands a form for the field, Bangkok date and start/end times, and venue confirmation status. The initial selection is proposed. Success opens the actual Matchday session. A manually proposed slot displays a separate confirmation action for the exact field and times when no contact task is active.
