# Notifications, sharing and device operations

## Recipient policy

Every row in this matrix requires current approved membership. An Admin who also qualifies as an assignee receives one inbox item per source. Push is limited to eligible, explicitly bound installations at event time. A user who opts in later starts with future events.

| Business event | Personal inbox | Push |
| --- | --- | --- |
| Registration opens with proposed slot | All approved members | None |
| Venue confirms booking, changes it, or confirms cancellation | All approved members | None |
| Existing waitlisted participant gains a seat | Responsible member, including a guest's sponsor | None |
| New membership request or task awaiting assignment | Admins | Opted-in Admins |
| Assignment or reassignment | Current assigned member | Opted-in assignee |
| In-progress contact needs review | Admins and assigned member | Eligible opted-in recipients |
| Alternative or separately reported confirmed offer | Admins | Opted-in Admins |
| Wednesday decision | Admins | Opted-in Admins |
| Wednesday 22:00 Bangkok cancellation requirement | Admins and current assignee, if present | Eligible opted-in recipients |
| Wednesday 22:15 reminder | Admins | Opted-in Admins |
| Wednesday 23:00 urgent and 23:45 final escalation | Admins and relevant assignee | Eligible opted-in recipients |
| Thursday 00:00 missed cutoff | Admins and relevant assignee | Eligible opted-in recipients |

New notifications start with M5 business transactions. There is no historical broadcast on migration. Existing operational work remains on the Action Center. Review any outstanding manual work during a future rollout. Booking changes list the previous and new slots in Bangkok time. Participants retain their registration. Messenger sharing requires an explicit copy or native share action and reads the authorized session again when opening the sheet.

## Delivery and recovery

The business write, unique receipt, personal inbox rows and eligible per-device queue rows commit together. A rolled-back writer leaves none of them behind. The queue uses row locks, skip-locked selection, a one-minute lease and a bounded external request. An interrupted attempt counts towards the budget and is recorded as unknown when recovered. A late worker cannot overwrite a newer attempt. The browser tag is stable per notification. The provider and PostgreSQL cannot commit atomically.

Standard operational messages have a 24-hour delivery horizon, bounded by session kickoff and current action state. Pre-cutoff escalations also expire at the next escalation stage. Catch-up materializes only the current actionable stage even when the M4 audit records earlier deadlines. Evaluate membership, assignment, resolution, session and cutoff again on claim and again on display/open. Failed delivery leaves the business task open.

A transient network or server error and HTTP 429 are eligible for retry at offsets of 1, 5 and 15 minutes from the initial attempt, with four attempts total. Respect a later Retry-After within the lifetime. After a delayed run, allow at least another minute before retrying an already elapsed offset. HTTP 404/410 retire that device. HTTP 401/403 and other permanent errors require operator investigation. A successful 2xx records provider acceptance only.

The independent GMT minute tick and daily cleanup schedules are in [the read-only schedule inventory](../../backend/ops/notification-schedules.sql). Run that file to inspect the expressions. It creates no Cron jobs. Both POST endpoints use the existing X-Cron-Secret authentication. The delivery worker defaults to disabled. After separate owner approval, use the Vault-backed HTTPS invocation pattern in [M4 operations](M4_OPERATIONS.md). Never put VAPID secrets in Cron SQL. Allow an additional invocation to drain a backlog. Worker locks permit overlap. Check the earliest due row, oldest sending lease, exhausted attempts, per-attempt HTTP outcomes and invalid subscriptions. Never copy endpoint URLs, encryption keys or bearer tokens into logs or tickets.

For a missed human deadline, the Admin opens the session-specific Action Center, confirms who owns the call and verifies the actual venue outcome. An accepted push, a read inbox item and a timely job receipt each record a different fact. Only the human task outcome changes the booking.

## VAPID and account lifecycle

Set NEXT_PUBLIC_VAPID_PUBLIC_KEY in the frontend. Set VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY and VAPID_SUBJECT in the backend. Use separate keys per environment. The implementation checks matching P-256 public/private material, supports the deployed local DER encoding, and signs scoped ES256 VAPID assertions. pywebpush encrypts the payload locally. The HTTP transport pins a validated public address for a supported provider, uses its original TLS server name, and issues one POST. Redirect responses are permanent failures. Enable PUSH_DELIVERY_ENABLED only in a separately authorized environment.

The supported subscription services are Google FCM, Mozilla Autopush and Apple Web Push. Other service hosts require a reviewed allowlist change. Each installation has a random identifier and each opt-in a binding. Permissions are requested only by an explicit Profile action. On sign-out the app clears the local marker, closes accessible notifications, attempts unsubscribe and deactivates the binding. The server also uses a binding cookie and the current verified account. A pending revocation can be retried by that installation. Opening another account requires fresh opt-in. A disconnected phone can miss a push because a fresh authorization check requires connectivity. Already displayed or externally queued notifications cannot reliably be recalled. Lock-screen text contains no names, times, roster, booking instructions or roles.

## Installation and controlled phone acceptance

Serve the non-production app over HTTPS with its own authentication, database, VAPID pair and exact callback. Open Profile and install from the platform prompt when available. On iOS/iPadOS 16.4 or later, add the app to the Home Screen, launch it there, then opt in. The worker takes over on update and offers to reload an existing window. Authenticated pages and API responses are network-only. The sole Cache Storage entry is the opaque installation binding. Offline navigation displays a connection message. There is no offline mutation queue. [WebKit platform requirements](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/) · [Chromium installation guidance](https://web.dev/learn/pwa/installation-prompt)

1. Use one designated organizer account and one phone. Confirm this test database has only the intended active subscription. Keep all scheduled jobs off. Note phone model, OS/browser, standalone state and time.
2. Create an awaiting-assignment task through the normal test app. Record its personal inbox ID. Manually invoke the authenticated delivery endpoint once. Record provider status and attempt time separately.
3. Repeat with a fresh event for foreground, background, closed app and locked phone. Have the tester observe the generic alert and tap it. Record actual display and the authorized destination. Preserve the task until the tester records its real test outcome.
4. Resolve a task before retry. Verify silence on that device while its inbox history remains. Disable permissions, sign out and switch accounts on the same installation. Confirm the previous alert cannot open protected content and a second installation retains its own binding.
5. Revoke the test installation, turn delivery off and record results per device. Physical display and user-open evidence require observation on the actual phone. Production activation also requires venue permission/terms, verified live adapter, approved migrations and deployments, tested missed-deadline recovery, a human escalation procedure, and explicit owner authorization.
