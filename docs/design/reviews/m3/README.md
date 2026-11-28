# M3 manual booking review

[Compare the five references and rendered screens](comparison.png). The top row contains references 14, 15, 16, 18 and 19. The bottom row shows the running Next.js application in Chrome at 390 × 844 CSS pixels.

| Flow | Actual capture |
| --- | --- |
| Admin sees the outstanding call and assigned member | [Action Center](center.png) |
| Admin compares two equal slots, before any venue confirmation | [Booking choices](booking.png) |
| Admin assigns the selected request | [Assignment](assignment.png) |
| Avatar sees previous and requested fields and the contact brief | [390px](avatar.png) · [360px](avatar-360.png) |
| Assigned member records the venue response | [Contact result](result.png) |
| Admin reads back the confirmed booking | [Confirmed booking](confirmed.png) |

The fixture starts with an empty roster. The actual captures show a new booking and a later field change. Unlike the extension example in the references, these tasks have no duration increase to chart. The result form sits inside the task card and assignment uses a native select. The task history and return-to-profile link also take space in the real screens.

The two-account browser run used a local OAuth/JWKS fixture, the production frontend build, FastAPI and disposable PostgreSQL. It selected one of two equal slots, assigned it, started contact as the other account, recorded exact confirmation, and reloaded Booking as Admin. A second field-change task was left assigned to the Avatar for hands-on review. The 360px avatar page had no horizontal overflow.

The preview runs on this Mac at http://127.0.0.1:3711 while the local processes and Docker are running. The login button leads to a local role chooser. Choose Admin, or choose Avatar in a second browser profile. Enter Action Center or งานของฉัน from Profile. Data and venue outcomes in this environment are fixtures.

Only the manual workflow has been exercised. Delivery of per-member notifications, real venue availability, review scheduling and live migration are outside this internal review. Mismatched venue offers and reassignment of an in-progress call require a human policy decision.
