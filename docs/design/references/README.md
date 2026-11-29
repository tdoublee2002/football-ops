# Electric Club — high-fidelity reference pack V2

This pack replaces the simplified V1 visual reference. It is a visual specification, not app source code and not permission to implement new business behavior.

## Priority
1. **`01-matchday-a1.png` is the canonical visual target for S03.** Its companion SVG is reconstructed directly from the selected Round 8 A1 mockup, keeping its 320 × 625 coordinate system and composition, with `ไอ้ลัค.` replacing the temporary wordmark. `matchday.svg` is a compatibility alias of this file, not an alternative design.
2. `22-component-materials.png` defines the common visual language; use `DESIGN_SYSTEM.md` for token values and accessibility.
3. Other numbered PNGs are supporting references for each role or state. Use their associated SVG for inspection of layout/geometry. They are refinements/extensions of the accepted style, not independently owner-approved screenshots.
4. Product requirements, state machines and screen specifications govern behavior. If a mockup omits an action, edge case or actual result field, implement the approved behavior without inventing business rules. Never interpret sample names/dates/counts as real values.

Use PNG as the stable visual baseline (rendered in Chromium; no need to depend on the agent's SVG viewer). SVG includes editable vectors, text, exact coordinates and color values. The mockups are not assets to place as a whole image into the application. Implement accessible real React components. Device chrome (clock, island, battery and gesture bar) is presentation only: do NOT implement it in the app. The main home surface's decorative handle was in the approved mockup; omit it if the surface is not interactive, as noted in the design system. Modal sheets may use a real handle when their behavior supports it.

## Reference index
| File (PNG / SVG) | Screen | State or view | Notes |
|---|---|---|---|
| [01-matchday-a1.png](01-matchday-a1.png) · [SVG](01-matchday-a1.svg) | S03 | Approved A1 — booked, joinable | Primary home composition; reproduce this before other screens. |
| [02-matchday-open.png](02-matchday-open.png) · [SVG](02-matchday-open.svg) | S03 | Registration open | Candidate slot, not a confirmed booking. |
| [03-matchday-joined.png](03-matchday-joined.png) · [SVG](03-matchday-joined.svg) | S03 | Joined | Confirmed self participation; explicit withdrawal entry. |
| [04-matchday-full.png](04-matchday-full.png) · [SVG](04-matchday-full.svg) | S03 | Full / waiting list | 21/21 confirmed; separate waiting count; join waitlist. |
| [05-matchday-searching.png](05-matchday-searching.png) · [SVG](05-matchday-searching.svg) | S03 | Searching | No invented time or venue; no join before candidate. |
| [06-matchday-cancelled.png](06-matchday-cancelled.png) · [SVG](06-matchday-cancelled.svg) | S03 | Cancelled | Example cancellation reason only; use actual reason. |
| [07-player-roster.png](07-player-roster.png) · [SVG](07-player-roster.svg) | S03 subview | Player list | Confirmed roster excerpt; implement separate FIFO waitlist and own-guest actions. |
| [08-add-guest.png](08-add-guest.png) · [SVG](08-add-guest.svg) | S03 sheet | Add guest | Modal sheet over the existing home; input and sponsor note. |
| [09-withdraw.png](09-withdraw.png) · [SVG](09-withdraw.svg) | S03 sheet | Withdraw | Self selected; choose sponsored guests individually. |
| [10-login.png](10-login.png) · [SVG](10-login.svg) | S01 | Facebook login | Original surface and hierarchy reference. The approved Ego Awakening copy, shared pitch and motion are specified in S01. |
| [11-membership-pending.png](11-membership-pending.png) · [SVG](11-membership-pending.svg) | S02 | Pending approval | No protected app data before approval. |
| [12-notifications.png](12-notifications.png) · [SVG](12-notifications.svg) | S04 | Notifications | Unread highlight, clear visual hierarchy. |
| [13-profile.png](13-profile.png) · [SVG](13-profile.svg) | S05 | Profile (Avatar example) | Push toggle only for eligible Admin/Avatar; other profile states follow specification. |
| [14-admin-action-center.png](14-admin-action-center.png) · [SVG](14-admin-action-center.svg) | S06 | Action Center | Actionable tasks before dense metrics. |
| [15-admin-booking.png](15-admin-booking.png) · [SVG](15-admin-booking.svg) | S07 | Booking management | Separate confirmed booking from candidates; selecting does not reserve. |
| [16-admin-task-assignment.png](16-admin-task-assignment.png) · [SVG](16-admin-task-assignment.svg) | S08 | Task assignment | Actual vs desired time; assignee selection. |
| [17-admin-members.png](17-admin-members.png) · [SVG](17-admin-members.svg) | S09 | Member management | Approve/reject; avatar status controls. |
| [18-avatar-task.png](18-avatar-task.png) · [SVG](18-avatar-task.svg) | S10 | Assigned task | Human contact instructions; current vs requested. |
| [19-avatar-result.png](19-avatar-result.png) · [SVG](19-avatar-result.svg) | S10 | Task result | Outcome, optional note; confirmation of actual booking facts may need additional fields. |
| [20-matchday-time-changed.png](20-matchday-time-changed.png) · [SVG](20-matchday-time-changed.svg) | S03 detail | Confirmed time changed | No forced acknowledgment or re-registration; return or withdraw. |
| [21-messenger-share.png](21-messenger-share.png) · [SVG](21-messenger-share.svg) | S03 subview | Messenger share | Copy manually; real app includes current URL. |
| [22-component-materials.png](22-component-materials.png) · [SVG](22-component-materials.svg) | Shared | Component & material board | Shape, colors, typography, buttons, avatars, navigation. |

## Fidelity constraints
- Match the home reference first, not a generic shadcn dashboard. Bright flat electric-blue hero, tilted football pitch line art, large `Matchday.`, overlapping curved white panel, single primary action, compact avatar stack, floating pill navigation. Avoid arbitrary gradients, oversized whitespace, tiny text, unnecessary cards, added decorative illustrations, and extra colors.
- Player navigation follows the accepted three destinations: Home, Profile, Notifications; roster is reachable from Home. Admin navigation can be separate (Action Center, Booking, Tasks, Members). Avatar may enter My Tasks from the role-aware experience; exact route behavior is specified separately. Provide a route back to player mode. Do not add a fourth player tab just because a draft showed one. Keep accessible labels on icon-only controls.
- Approximate proportions at 320 × 625: blue hero ends at y≈242; white sheet starts at y≈216; hero display baseline y≈155; date baseline y≈291; capacity baseline y≈390; CTA y≈495–547; floating nav y≈563–610. These are comparison anchors, not fixed pixel layout or device requirements. Preserve hierarchy on actual 360–430px phones, with content scroll and safe-area handling. Adapt for long Thai labels and larger text. Do not fake OS chrome or force the canvas height.
- Actual LINE Seed Sans EN/TH must be sourced and integrated legitimately. These renders use available fallback fonts, not the final licensed font. Use the approved typography scale and preserve Thai marks/line height. Static glass effects approximate the intended material; CSS backdrop-filter and shadows must be tested on mobile Safari, with a readable solid fallback. Green/red/amber are semantic only.
- All controls in these reference images are static. No behavior, endpoint, actual identity, live booking or visual browser test of the eventual app is implied. For missing states (loading/error, zero roster, waitlist detail, completed/in-progress, rejected/suspended, admin all-clear, empty tasks, task failure and role switching), use SCREEN_SPECIFICATIONS and the same system; do not invent a new visual direction.

## Visual acceptance gate (for Codex)
1. Before implementing any frontend screen, open the PNG for that exact screen/state and the component board. Read the design system and screen specifications. Follow `frontend/AGENTS.md` for installed Next.js docs.
2. Start with A1 booked home as a real responsive React screen using deterministic fixture data (not production). Capture screenshot at 390 × 844 CSS px plus narrow 320/360 widths. Keep hero, sheet, content hierarchy and floating nav recognizably aligned to 01; no fake device frame. Review before expanding to all screens.
3. Compare the captured screenshot side-by-side with the reference PNG. For changes report specific differences in hero proportions, text scale, spacing, card radius, shadow, controls, status/capacity, and navigation. Make corrections before claiming visual completion; if a change is required for accessibility/responsiveness, explain it. Do not claim pixel-perfect match or screenshot test if not run.
4. Check actual Thai font, keyboard/focus, ≥44px touch targets, contrast, reduced motion, safe area, long names, narrow viewport, and real mobile Safari/PWA before acceptance. Capture relevant states as part of each milestone and wait for owner review. Do not redesign based on agent preference.

For each implemented membership screen, compare its browser capture with its own numbered reference before handoff. Login uses 10 with the S01 Ego Awakening revision, membership approval uses 11, profile uses 13 and member management uses 17. Keep reference actions tied to implemented functionality. The login privacy link opens the public policy at `/privacy`, with instructions at `/data-deletion`.
