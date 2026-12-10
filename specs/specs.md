# Approved Specifications: RE-001

Authoritative specs are written under /workspace/openspec/ in OpenSpec format: capability specs in openspec/specs/<capability>/spec.md (requirements + scenarios) and the implementation checklist in openspec/changes/<change>/tasks.md. A JSON copy is at /workspace/specs/spec_project.json. Implement ONLY the approved items below and satisfy every acceptance scenario.

If you build a runnable web app, serve it on 0.0.0.0:8080 so it can be opened in the Live Preview (the platform proxies that port).

## Build protocol
- Maintain a machine-readable build report at /workspace/specs/build_report.json with this exact shape: {"tasks": [{"id": "task-…", "status": "done", "files": ["path/to/file", "…"]}]}. Update it EVERY time you finish a task: set its status to "done" and list every file you created or modified for it (repo-relative paths). The platform reads this file back to mark tasks done and to link the produced code into the traceability graph.
- When delegating to sub-agents, include the task id (task-…) and its acceptance scenarios verbatim in the delegation message, and record the files they report back in the build report.

## Items marked “needs a look”
The BRD covers these only loosely, so the spec writer had to interpret them. For each one, decide the interpretation you build, record it in the build report as an "assumptions" list next to "tasks" — [{"id": "<node id>", "assumption": "…"}] — and state it in your final message so the reviewer can check it.
- Spec `spec-VwOVGVtLp8s`: Invite sending and limits — BRD says 20 addresses a day; assumed a per-user count of addresses over the calendar day in UTC.
- Task `task-b5H1xhhj9R8`: Enforce daily invite limit — Day boundary and whether duplicates count toward the limit are not stated; assumed UTC day and all submitted addresses count.
- Spec `spec-VGfziI90dog`: Self-referral rules — BRD gives the rules but not name-matching tolerance or when the payment method is known; assumed case-insensitive exact name match and a re-check when a payment method is added.
- Task `task-ZIdF1kGsClM`: Flag self-referral — Timing of the payment-method check is assumed.
- Spec `spec-0tI0or35ENs`: Qualification check — The source of paid-plan data and the handling of a lapse in the paid period are not described; assumed a billing read and that a lapse resets the 30-day count.
- Task `task-BC39O8kcYSc`: Detect qualifying referrals — Paid-status source and the lapse rule are assumed.
- Spec `spec-34_0YPUvA6M`: Annual reward cap — Calendar year timezone and which date counts (qualification date assumed, UTC) are not stated.
- Task `task-aowj03ZUFus`: Enforce annual cap — Year boundary basis assumed to be qualification date in UTC.
- Story `story-AYoB5aarH1I`: Reward rules and monthly reporting — BRD names these users' needs but gives no screens or report format.
- Spec `spec--G6zV_WWwoo`: Reward configuration — BRD says the growth manager configures the reward but not how or whether changes are retroactive; assumed an admin setting that is not retroactive.
- Task `task-VuN0OiZWlY4`: Manage reward configuration — Interface type (admin screen or config) is assumed.
- Spec `spec-vGFB7YfCd-Q`: Fraud flagging rules — The disposable domain list source and the IP daily window are not specified; assumed a maintained blocklist and a UTC day.
- Task `task-yNsWHe9W6vU`: Flag disposable emails — List source and upkeep are not specified.

## Epic: Referral link and invites
Permanent personal referral codes and links, copy and email sharing, and tracking of Invited and Clicked states.
### Story: Personal referral link
_As a referrer, I want a permanent personal referral link, so that I can share it and be credited for sign-ups._
#### Spec: Referral code generation
Generate one permanent 8-character code per user from an unambiguous alphabet using a CSPRNG, unique-indexed, with no derivation from user id.
- **Task** (`task-22zWGrim6ls`): Generate referral code
  - Create a unique, random 8-character code from an unambiguous alphabet for each user and persist it permanently.
  - [ ] WHEN a code is generated for a user THEN it is exactly 8 characters and uses only characters from the unambiguous alphabet
  - [ ] WHEN codes are generated for sequential user ids THEN no code can be derived from or ordered by the user id
  - [ ] WHEN a user's code is requested repeatedly THEN the same code is returned and no two users share a code
- **Task** (`task-e7yufaACzKM`): Build referral link
  - Build the shareable link from the user's code and expose it in the app with a copy action.
  - [ ] WHEN a signed-in user opens the referral screen THEN a link built from their code is shown
  - [ ] WHEN the user clicks copy THEN the link is placed on the clipboard
### Story: Email invites
_As a referrer, I want to email my link to friends from within the app, so that I can invite them easily._
#### Spec: Invite sending and limits
Send invite emails with a rolling per-user daily cap of 20 addresses and record each as Invited.
- **Task** (`task-uiJLnQpoO-4`): Send invite emails
  - Accept email addresses, send invitations containing the referral link, and record each as an Invited referral with a timestamp.
  - [ ] WHEN a referrer submits a valid address THEN an email with their link is sent and the referral is recorded as Invited
- **Task** (`task-b5H1xhhj9R8`): Enforce daily invite limit
  - Reject invite addresses beyond 20 per user per day.
  - [ ] WHEN a user submits a 21st address in one day THEN it is not sent or recorded and the user sees a limit message
#### Spec: Click tracking
Mark a referral Clicked when a link visit begins signup.
- **Task** (`task-RxBCZ_az3jM`): Record link click
  - On a referral link visit that starts signup, set the matching referral status to Clicked.
  - [ ] WHEN a visitor opens a valid referral link and starts signup THEN the referral status becomes Clicked with a date

## Epic: Attribution
Attribute new sign-ups to a referrer via cookie or email invite, with precedence and self-referral detection.
### Story: Attribute sign-ups
_As a referrer, I want sign-ups from my link or invite attributed to me, so that I get credit._
#### Spec: Cookie and invite attribution
Set a 30-day cookie on link visit; at account creation resolve the referrer from cookie first, then from an invite under 30 days old for the same email. Keep the added latency under 20 ms using indexed lookups.
- **Task** (`task-xbhgXq3tCnU`): Set referral cookie
  - Store the referral code in a cookie valid for 30 days on link visit.
  - [ ] WHEN a visitor opens a referral link THEN a cookie with the code is set expiring in 30 days
- **Task** (`task-vwOQlGbdHwA`): Resolve referrer at signup
  - At account creation, attribute using the cookie; otherwise use an invite matching the email that is under 30 days old; the cookie wins if both exist and differ.
  - [ ] WHEN an account is created with a valid cookie THEN it is attributed to the cookie's referrer
  - [ ] WHEN an account is created without a cookie using an email invited less than 30 days ago THEN it is attributed to the inviting referrer
  - [ ] WHEN the invite is 30 days old or older and there is no cookie THEN no attribution is made
  - [ ] WHEN cookie and invite referrers differ THEN the cookie referrer is credited
- **Task** (`task-MO2AAmgjgXM`): Meet attribution latency budget
  - Ensure attribution lookups use indexes so signup is slowed by no more than 20 ms.
  - [ ] WHEN attribution runs during signup under a representative load test THEN added latency is no more than 20 ms
### Story: Self-referral detection
_As a growth manager, I want self-referrals detected, so that rewards are only for genuine accounts._
#### Spec: Self-referral rules
Flag an attributed signup as self-referral on matching email domain plus name, or matching payment method.
- **Task** (`task-ZIdF1kGsClM`): Flag self-referral
  - Evaluate self-referral rules at attribution and when a payment method is added; mark matches Flagged and hold them.
  - [ ] WHEN referred and referrer share email domain and name THEN the referral is flagged as self-referral
  - [ ] WHEN referred and referrer use the same payment method THEN the referral is flagged as self-referral

## Epic: Qualification and reward
Qualify referrals after 30 paid days, issue idempotent ledger rewards for both sides, enforce the annual cap, and manage reward configuration.
### Story: Qualify referrals
_As a referrer, I want a referral to qualify after the new workspace pays for 30 days, so that only real customers earn rewards._
#### Spec: Qualification check
A scheduled job detects referred workspaces with 30 consecutive paid days and sets the referral to Qualified.
- **Task** (`task-BC39O8kcYSc`): Detect qualifying referrals
  - Run a daily job that finds signed-up referrals whose workspace has held a paid plan 30 consecutive days and marks them Qualified.
  - [ ] WHEN a referred workspace completes 30 consecutive paid days THEN the referral becomes Qualified
  - [ ] WHEN a workspace has fewer than 30 paid days or an interrupted paid period THEN the referral stays unqualified
### Story: Issue rewards
_As a referrer or referred user, I want a credit when the referral qualifies, so that I am thanked._
#### Spec: Append-only reward ledger
Ledger table with a unique key on (referral, side), append-only permissions, read by billing. Rewards use the configured amount, default 20.00 credit each.
- **Task** (`task-KanToa-4zS4`): Create reward ledger
  - Create an append-only ledger with a unique key per referral and side that blocks updates and deletes.
  - [ ] WHEN a second row for the same referral and side is inserted THEN the insert fails and only one row exists
  - [ ] WHEN an update or delete is attempted on a ledger row THEN the operation is refused
- **Task** (`task-JoOvQmexTaA`): Issue rewards on qualification
  - On Qualified, write two ledger rows (referrer and referred) with the configured amount, defaulting to 20.00 credit, idempotently.
  - [ ] WHEN a link sign-up has 30 paid days THEN exactly two ledger rows exist with the configured amount
  - [ ] WHEN the job re-runs for an already rewarded referral THEN no additional ledger rows are written
  - [ ] WHEN a referral is held for fraud review THEN no ledger rows are written
#### Spec: Annual reward cap
Count a referrer's rewards per calendar year and record further qualified referrals as Qualified, cap reached.
- **Task** (`task-aowj03ZUFus`): Enforce annual cap
  - Before issuing, count the referrer's rewarded referrals in the calendar year; at 10, set Cap reached and write no ledger rows.
  - [ ] WHEN an 11th referral qualifies in the same calendar year THEN it shows Cap reached and no ledger row is written
  - [ ] WHEN a 10th referral qualifies THEN both ledger rows are written
### Story: Reward rules and monthly reporting
_As a growth manager or finance user, I want to configure rewards and read issued rewards for the month, so that the programme is controlled and reconciled._
#### Spec: Reward configuration
Store reward amount settings editable by growth managers, applied to referrals qualifying after the change.
- **Task** (`task-VuN0OiZWlY4`): Manage reward configuration
  - Provide a growth-manager-only setting for the reward amount, defaulting to 20.00 credit.
  - [ ] WHEN no amount has been configured THEN rewards use 20.00 account credit each
  - [ ] WHEN a non-growth-manager tries to change the amount THEN the change is denied
#### Spec: Monthly rewards read access
Give finance a read-only monthly view of issued ledger rows, delivered as a read-only SQL view on the ledger.
- **Task** (`task-IeB3P-pgI88`): Provide monthly rewards read
  - Expose ledger rows filtered by month and read-only for finance via a read-only SQL view on the ledger.
  - [ ] WHEN finance requests a given month THEN only rewards issued in that month are returned and none can be modified

## Epic: Referrer view
A view showing each invite with status and dates.
### Story: Track invites
_As a referrer, I want to see the status of every invite, so that I know how my referrals are progressing._
#### Spec: Invite status list
List the referrer's referrals with a status from Invited, Clicked, Signed up, Qualified, Rewarded, Cap reached, Rejected, with dates; rejections show a generic reason only.
- **Task** (`task-0JBz5JMwIlE`): Referrer status API
  - Return the signed-in referrer's referrals with status, dates and a generic reason for Rejected ones, scoped to that referrer.
  - [ ] WHEN a referrer requests their list THEN only their referrals are returned with status and dates
  - [ ] WHEN a referral is Rejected THEN only a generic reason is shown, with no fraud rule details
- **Task** (`task-ET4HqZYUkvQ`): Referrer status screen
  - Show the referral list in the app with status labels and dates.
  - [ ] WHEN a referrer opens the screen THEN each invite is shown with its status and date

## Epic: Fraud review
Flag suspicious referrals, hold them, and let the growth manager approve or reject each.
### Story: Hold flagged referrals
_As a growth manager, I want suspicious referrals held, so that nothing fraudulent is rewarded._
#### Spec: Fraud flagging rules
Flag referrals for self-referral, more than 5 sign-ups from one IP in a day, or a disposable email domain, and hold them with no reward.
- **Task** (`task-nlkyJdnxfxA`): Flag IP velocity
  - When more than 5 sign-ups arrive from one IP in a day, hold all of them, including the earlier ones.
  - [ ] WHEN six sign-ups come from one IP in a day THEN all six are held for review
  - [ ] WHEN only five sign-ups come from one IP in a day THEN none is flagged for this rule
- **Task** (`task-yNsWHe9W6vU`): Flag disposable emails
  - Hold referrals whose email domain is on a disposable-domain list.
  - [ ] WHEN a referred user signs up with a disposable email domain THEN the referral is held and not rewarded
- **Task** (`task-5VTCLbPGD4U`): Hold flagged referrals
  - Put any flagged referral, including self-referral, into a held state that blocks reward issue.
  - [ ] WHEN a held referral reaches 30 paid days THEN no ledger row is written
### Story: Review flagged referrals
_As a growth manager, I want to approve or reject each held referral, so that genuine ones are rewarded._
#### Spec: Review queue
Queue of held referrals with per-item approve and reject actions, restricted to growth managers.
- **Task** (`task-sHDUstALHpM`): Approve or reject referral
  - Per-item decision: approve releases the referral to normal qualification; reject sets Rejected.
  - [ ] WHEN the manager approves one of six held referrals THEN only that referral is released and the other five stay held
  - [ ] WHEN the manager rejects a referral THEN its status is Rejected and it is never rewarded
- **Task** (`task-J47OZZjS1u0`): Review queue screen
  - Growth-manager-only screen listing held referrals with approve and reject buttons.
  - [ ] WHEN a growth manager opens the queue THEN all held referrals are listed with actions
  - [ ] WHEN any other user opens the queue THEN access is denied
