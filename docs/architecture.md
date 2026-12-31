# Recommended architecture

## Overview

Build a distributed, event-driven web application. Parents use a responsive website from any browser. Behind it, independently scaled services collect schedule messages, interpret them, keep each household's calendar current, and notify the right people when something changes.

The design rests on five choices:

1. **Collect only what the parent chooses to share.** Each source is connected through an official integration or a forwarding address, and is limited to the senders the parent names.
2. **Treat every incoming message as untrusted.** Messages are validated, and uncertain interpretations wait for a parent's approval.
3. **Isolate each household.** Data is separated by household in the database and encrypted with a key unique to that household.
4. **Keep card data out of the system.** A certified payment processor handles payments on its own hosted pages.
5. **Meet each household where its calendar already is.** A household can keep using its existing online family calendar, and CalendarConcierge provides a calendar only when the household needs one.
6. **Earn trust through testing.** Quality, reliability, and uptime come from rigorous testing: manual testing by people, a deterministic automated suite that runs from the command line and in CI/CD, and testing by GenAI agents.

```mermaid
flowchart LR
  Browser[Parent's browser] --> Edge[CDN and web firewall]
  Edge --> Web[Web app and API]
  Web --> IdP[Identity provider]
  Web --> DB[(PostgreSQL)]
  Web --> Pay[Payment processor]

  Sources[Email, texts, calendar feeds, shared calendars, partner apps, uploads] --> Ingest[Ingestion connectors]
  Ingest --> Raw[(Encrypted raw messages)]
  Ingest --> Queue[[Message queue]]
  Queue --> Extract[Schedule extraction workers]
  Extract --> Reconcile[Reconciliation service]
  Reconcile --> DB
  Reconcile --> CalSync[Calendar sync]
  CalSync --> External[(Household's own calendar, such as Google or Outlook)]
  Reconcile --> Notify[Notification service]
  Notify --> Browser
```

## Components

| Component | Responsibility | Suggested technology |
| --- | --- | --- |
| Web client | Sign-up, household setup, calendar, change inbox, source settings | Next.js and TypeScript, installable as a progressive web app |
| Edge | TLS termination, caching of static assets, bot and attack filtering | CDN with a web application firewall and DDoS protection |
| Identity | Accounts, passkeys, multifactor authentication, sessions | Managed identity provider such as Auth0, Clerk, or Amazon Cognito |
| Core API | Households, children, activities, sources, permissions, events | TypeScript service organized into modules |
| Ingestion connectors | Receive or fetch messages from each kind of source | Small workers, one per source type |
| Message queue | Buffer incoming work and retry failures | Managed queue such as Amazon SQS or Google Pub/Sub |
| Extraction workers | Turn messages into structured schedule updates | Rules and calendar parsers first, then a language model |
| Reconciliation | Match updates to existing events and decide whether to apply or ask | Deterministic service logic |
| Calendar sync | Keep the household's chosen calendar and CalendarConcierge's records consistent | Google Calendar API and Microsoft Graph connectors |
| Notifications | Deliver change alerts and daily summaries | Web push, email, and SMS providers |
| Data stores | Structured records and encrypted attachments | PostgreSQL and object storage |
| Payments | Subscriptions and invoices | Stripe or Adyen hosted checkout |

Start with the core API as one well-modularized service and run ingestion, extraction, and notifications as separate workers. Those workers have different scaling and security needs. Split further services out only when load or team size calls for it.

## How a schedule change flows

1. A coach emails that soccer practice has moved from Tuesday at 5:00 to Wednesday at 6:00 because of rain.
2. The email connector receives the message, checks that the sender is one the parent approved, and stores the original in encrypted storage.
3. A queue entry carries only an identifier. The message content stays out of the queue and out of logs.
4. An extraction worker identifies the activity, the original event, and the new day, time, and venue.
5. Reconciliation finds the matching event on the child's calendar and computes the difference.
6. A high-confidence change from a trusted source is applied, and the parent can undo it. Anything ambiguous goes to a review inbox.
7. The notification service alerts the parents and updates the household's calendar.

## Household calendars

Each household chooses where its family calendar lives.

- **Use an existing calendar.** A household that already keeps a primary, central family calendar in an online service can name it as its calendar of record. The service must offer a secure API that CalendarConcierge can reach over the internet with the household's authorization. Examples include Google Calendar and Microsoft 365 Outlook Calendar. The household does not need to migrate to a new calendar unless it wants to.
- **Use the CalendarConcierge calendar.** A household without a primary, central, online-accessible calendar gets one from CalendarConcierge. The app's calendar view, change history, and notifications work the same way in either case.

### Connecting an existing calendar

- The household owner signs in to the calendar provider and grants access through its standard authorization flow, such as OAuth. CalendarConcierge never asks for the provider's password.
- The owner picks the specific calendar to use, such as a shared "Family" calendar, and chooses whether CalendarConcierge may create and update events on it or only read it.
- Request only the calendar permissions the household's choice requires.
- Store the provider's access and refresh tokens encrypted in the secrets manager, and let the owner disconnect the calendar at any time, which revokes the tokens.

### Keeping calendars in sync

- CalendarConcierge keeps its own record of each activity event, with its change history and the message that caused each change. That record is what reconciliation and review use.
- When a change is applied, calendar sync writes it to the household's calendar. Each event carries a stable identifier so an update changes the existing entry and never creates a duplicate.
- Calendar sync also reads the household's calendar, using the provider's change notifications where available, so edits a parent makes directly in Google or Outlook are picked up and reflected in CalendarConcierge.
- If both sides changed the same event, the more recent edit wins when the two edits do not conflict. Otherwise the event goes to the review inbox for a parent to resolve.
- If the provider is unavailable or authorization expires, changes queue until the connection recovers, and the household owner is notified.
- Other household members can keep subscribing to the calendar through their provider's normal sharing, so they do not need CalendarConcierge accounts to see the schedule.

## Connecting sources

Each channel has different technical limits, so the app should offer the most reliable official route for each one.

| Source | Recommended connection | Notes |
| --- | --- | --- |
| Email | A private forwarding address for each household, or an optional Gmail or Outlook connection filtered to chosen senders | Gmail read access is a restricted scope and requires Google's security assessment. Forwarding is the simpler starting point. |
| Text messages | A dedicated inbound number to which parents forward texts, plus a share action from the phone | A website cannot read a phone's text inbox. Automated forwarding depends on the phone's operating system. |
| Facebook | Facebook's email notifications forwarded to the app, or pasted and shared posts | Meta has sharply limited third-party access to Groups. Do not scrape Facebook or ask for Facebook passwords. |
| Team and activity apps such as GameChanger, TeamSnap, and SportsEngine | Official APIs or partnerships, calendar subscription feeds, and the app's own email notifications | Calendar feeds are widely available and structured. Never store a parent's password for another service. |
| Shared external calendars, such as a public school's calendar of practice, competition, and performance schedules | The calendar's public subscription address, usually an iCalendar or webcal link, or its calendar API when one is offered | The parent pastes the link and links it to a child and activity. CalendarConcierge checks the calendar on a schedule and treats each added, changed, or removed event as a schedule update. |
| Anything else | Paste text, upload a screenshot or PDF, or enter an event by hand | Covers flyers, printed schedules, and services with no integration. |

Each source record stores the channel, the approved senders or calendar link, the child and activity it belongs to, and whether changes may be applied automatically.

### Shared external calendars

A shared external calendar is a calendar that an organization publishes for many families, such as a public school's athletics or performing arts calendar. It is a source of schedule information, separate from the household's own calendar of record.

- The parent supplies the calendar's subscription link and chooses which child and activity it belongs to. A filter, such as keywords for a team or grade, limits updates to the relevant events.
- A connector fetches the calendar at a regular interval and compares it with the previous copy. New, moved, canceled, and relocated events become schedule updates that flow through extraction, reconciliation, and review like any other source.
- Because the calendar is published by the organization itself, changes from it can be treated as trusted and applied automatically, with the parent able to undo them.
- The connector accepts only secure `https` or `webcal` links, refuses links that point to private or internal network addresses, and limits the size of each download.
- If a calendar stops responding or changes format, the household is notified so the parent knows updates from that source have paused.

## Interpreting messages

- Parse structured data such as iCalendar feeds directly.
- Use a language model for free-form text and images. Require output in a fixed schema with dates, times, time zones, venues, and a confidence score.
- Give the model no ability to change data or call other systems. Reconciliation validates its output and makes the change.
- Send the model only the text it needs, and remove unrelated personal details first.
- Use a model provider under a contract that prohibits training on customer data and limits retention, or run the model inside the app's own cloud account.
- Resolve relative dates such as "tomorrow" against the time the message was sent and the household's time zone.
- Keep a history of every event revision so parents can see what changed, why, and which message caused it.

## Data model

- **User**: a parent or other adult account holder.
- **Household**: the unit of sharing and billing.
- **CalendarConnection**: the household's calendar of record, either a connected external calendar or the CalendarConcierge calendar, with the chosen calendar, permissions, and encrypted provider tokens.
- **Membership**: a user's role in a household, such as owner, co-parent, caregiver, or viewer.
- **Child**: a nickname or first name and an optional age range. Full birth dates, school names, and photos are not required.
- **Activity**: a team, class, or group linked to a child.
- **Source**: a monitored channel and its approved senders.
- **InboundMessage**: the encrypted original and its processing status.
- **Event** and **EventRevision**: the current schedule and its change history.
- **ChangeProposal**: an update waiting for review.
- **NotificationPreference**: how and when each user is alerted.
- **Subscription**: the payment processor's customer and subscription identifiers.
- **AuditEvent**: a record of security-relevant actions.

## Security and privacy

### Identity and access

- Offer passkeys as the default sign-in and support authenticator-app multifactor authentication.
- Use short-lived sessions in secure, HttpOnly cookies, and require re-authentication for sensitive actions such as exporting data or changing household members.
- Enforce household roles on every request, and back that up with PostgreSQL row-level security.
- Give caregivers limited, optionally time-bound access, and let owners revoke access immediately.
- Record sign-ins, permission changes, exports, and deletions in a tamper-evident audit log that parents can review.

### Encryption and key management

- Use TLS 1.3 for all traffic and mutual TLS between internal services.
- Encrypt stored data with AES-256. Use envelope encryption with a separate data key for each household, protected by a cloud key management service backed by hardware security modules.
- Apply additional field-level encryption to the most sensitive fields, such as children's names, venues, and message bodies.
- Store integration tokens, including calendar provider tokens, in a secrets manager and rotate them.
- Destroying a household's key on account deletion makes remaining encrypted copies unreadable.

### Data minimization and retention

- Collect the least information needed to run the calendar.
- Delete raw messages after a short, configurable period and keep only the resulting schedule data.
- Let parents view, export, correct, and delete their data from the app.
- Do not sell data or use children's information for advertising.
- Offer discreet notifications that hide names and locations on lock screens.
- Use revocable, unguessable links for external calendar subscriptions.

### Application and infrastructure security

- Follow OWASP ASVS and protect against injection, cross-site scripting, and cross-site request forgery.
- Set a strict content security policy and security headers.
- Rate-limit sign-in, API calls, and inbound message addresses.
- Verify SPF, DKIM, and DMARC on inbound email and scan attachments for malware.
- Run services in private networks with least-privilege permissions.
- Keep personal data out of logs, metrics, and error reports.
- Scan code and dependencies continuously, maintain a software bill of materials, and commission regular independent penetration tests.
- Keep encrypted backups in a separate account and test restores.
- Maintain an incident response plan with breach notification procedures.

## Compliance targets

| Area | Standard | How the design addresses it |
| --- | --- | --- |
| Privacy | GDPR and UK GDPR | Lawful basis, consent records, data subject rights, data processing agreements, and privacy impact assessments |
| US privacy | CCPA/CPRA and other state privacy laws | Notice, access, deletion, correction, and opt-out controls |
| Children's privacy | COPPA and state children's privacy and age-appropriate design laws | Accounts are for adults. Children's data is treated as sensitive, and child-facing access is deferred until reviewed by counsel. |
| Payments | PCI DSS 4.0.1 | Hosted checkout keeps card numbers off the app's servers, aiming for the SAQ A scope |
| Security assurance | SOC 2 Type II, ISO/IEC 27001, ISO/IEC 27701 | Documented controls, monitoring, vendor management, and independent audits |
| Risk management | NIST Cybersecurity Framework 2.0 and NIST Privacy Framework | Structured governance and risk assessment |
| Application security | OWASP ASVS | Verification requirements for design, code, and testing |
| Messaging | CAN-SPAM and TCPA | Consent and opt-out for email and text notifications |
| Accessibility | WCAG 2.2 AA | Usable across devices and assistive technologies |

If the app later partners with schools or handles medical information, FERPA or HIPAA may apply and would need a separate review. Compliance should be confirmed by qualified legal and audit professionals before launch.

## Quality, reliability, and uptime

Parents rely on CalendarConcierge to tell them when a practice moves or a recital is canceled. A missed or wrong update can leave a child waiting at the wrong field. Quality, reliability, and uptime are therefore product requirements, and rigorous testing is how the team meets them. Testing combines three complementary approaches.

### Manual testing

- Testers and product staff follow written test scripts for each release, covering sign-up, adding children and sources, reviewing changes, and notifications.
- Exploratory sessions look for problems that scripts miss, using real devices: Windows and Mac computers, iPhones, Android phones, and tablets, in current and recent browsers.
- Usability sessions with parents check that schedules, changes, and alerts are easy to understand under time pressure.
- Accessibility checks with keyboard navigation and screen readers confirm WCAG 2.2 AA.
- Each release has a checklist, and a person signs off on the results before the release goes out.

### Automated testing

A deterministic test automation suite runs the same way every time. Developers invoke it from the command line with one command, and the CI/CD pipeline runs it on every change.

| Level | What it checks |
| --- | --- |
| Unit tests | Date, time zone, and recurrence handling; keyword filters; schedule-change interpretation rules; permission checks |
| Connector tests | Reading each source type, including shared Google calendars, calendar feeds, email, and texts, using recorded sample messages and calendars |
| Integration tests | The database, queues, and calendar sync against real services in a test environment, including Google and Outlook test calendars |
| End-to-end tests | A browser drives the main flows on desktop and mobile screen sizes, from sign-in through a schedule change appearing on the calendar |
| Security tests | Household separation, authorization, input validation, and protection against server-side request forgery when fetching calendar links |
| Performance tests | Response times and queue handling under load, such as many cancellations during a storm |
| Resilience tests | Behavior when Google, Outlook, email, or notification providers are slow, unavailable, or return errors |

Rules for the suite:

- Tests are deterministic. They use fixed clocks, fixed sample data, and controlled stand-ins for outside services, so a failure always means a real problem.
- The pipeline blocks a merge or deployment when any test fails.
- Every fixed defect gets a regression test that reproduces it.
- The pipeline also runs linting, type checks, dependency and secret scanning, and builds the deployable release.
- Code coverage is tracked, with higher expectations for schedule interpretation, reconciliation, and access control.

### GenAI agent testing

GenAI agents add testing that fixed scripts cannot easily provide.

- Agents explore the app in a browser the way a parent would, trying unusual paths and reporting what breaks, with screenshots and steps to reproduce.
- Agents generate varied, realistic schedule messages, such as weather cancellations, venue changes, and vague texts, to test how well updates are interpreted.
- Agents review code changes and test results for gaps, risky edits, and missing tests.
- Agents check each page on desktop and mobile layouts after a change and flag visual or accessibility regressions.

Agent findings are leads for people to confirm. A confirmed defect becomes a deterministic automated test, so the suite keeps the fix in place. Agents test against sample data in test environments and never use real families' data.

### Release and operations

- Changes move through development, staging, and production. Staging mirrors production and runs the full automated suite before a release.
- Releases roll out gradually, with automatic rollback when error rates or failed health checks rise.
- Monitoring tracks uptime, latency, error rates, queue depth, and whether each source type is still delivering updates. Alerts reach the on-call team.
- Synthetic checks sign in, load the calendar, and read a test source every few minutes from several regions.
- Uptime targets and error budgets guide how quickly the team ships changes versus fixes reliability problems.
- After an incident, a blameless review produces fixes and new tests.

## Reliability and scale

- Deploy across multiple availability zones, with a standby region for disaster recovery.
- Scale stateless services horizontally and let queues absorb bursts, such as many cancellations during a storm.
- Make every worker idempotent so a retried message cannot create duplicate events.
- Send repeatedly failing messages to a dead-letter queue and alert operators.
- Monitor latency, error rates, and queue depth, and alert when a source stops delivering expected updates.
- Offer regional data residency for customers who need it.

## Suggested build order

1. Accounts, households, children, activities, and the CalendarConcierge calendar.
2. Email forwarding, calendar feeds, shared external calendars, and manual uploads, with parent review of extracted changes.
3. Notifications, change history, and connections to existing Google and Outlook family calendars.
4. Text forwarding, mailbox connections, and partner integrations.
5. Subscriptions and billing.
6. Formal compliance audits and broader availability.

From the first prototype onward, every step includes automated tests in CI/CD, manual test passes, and GenAI agent testing before release.
