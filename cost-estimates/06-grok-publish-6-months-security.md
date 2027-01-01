# Publish CalendarConcierge in Grok for 6 months, with the architecture security standards

- Prepared: January 1, 2027
- Scenario: publish the prototype on the legacy Pro account, with two children and two sources each, using the MDI wrestling calendars
- Period: January 1, 2027 through June 30, 2027
- Total: $120 for the Pro plan, before tax. No extra hosting, transfer, encryption, or backup fee is listed.

This estimate prices 6 months of operating CalendarConcierge after it is published in Grok. It uses the Pro account named earlier for the Grok estimates. Legacy Pro is $20 a month. Six months is $120. Prices were checked on January 1, 2027.

The official pages list no separate fee for hosting a published app, for its Postgres database, for data transfer, for encryption, or for backups. The items below that the architecture requires are included in the estimate as requirements. Where Grok publishes no price, the line says so.

The server checks each source every four hours. Each of the four sources is read 1,086 times in 181 days. The first read of each source is the initial ingest. The other 1,085 reads are the update checks.

The published app refuses to start unless a database address is set, and the project declares Postgres, so a publish stores the data in Postgres. Anything the published app writes to disk is lost when its server restarts.

## Download sizes

These sizes were measured on January 1, 2027, for this estimate. Each source read downloads the Google Sites page and then the calendar file. The byte counts include response headers and bodies.

| Download | Body bytes | Header bytes |
| --- | --- | --- |
| Meets page | 112,631 | 3,362 |
| Meets calendar | 2,083,428 | 3,904 |
| Practices page | 112,687 | 3,369 |
| Practices calendar | 3,340,180 | 3,914 |

One read of all four sources downloads 11,326,950 bytes and sends 1,790 bytes of requests. TLS handshake bytes were not measured.

| Traffic | Bytes | 6-month cost |
| --- | --- | --- |
| Initial ingest | 11,326,950 inbound, and 1,790 outbound | No transfer price is listed |
| Update checks | 12,289,740,750 inbound, and 1,942,150 outbound | No transfer price is listed |
| All calendar reads | 12,301,067,700 inbound, and 1,943,940 outbound | No transfer price is listed |

Google's calendar help pages list no fee for a public iCal address. The app downloads public pages and public iCal files.

## Costs

| Item | Detail | 6-month cost |
| --- | --- | --- |
| Legacy Pro plan | $20 a month for 6 months. Pro includes Cloud Agents. Apps are available on paid plans that include Cloud Agents. | $120 |
| App hosting | One published app for 6 months. No separate hosting fee is listed. | No extra amount published |
| Postgres | The host provisions Postgres because the project declares a database. No separate database price is listed. | No extra amount published |
| Initial ingest transfer | 11,326,950 bytes downloaded, and 1,790 bytes sent. | No transfer price is listed |
| Update-check transfer | 12,289,740,750 bytes downloaded, and 1,942,150 bytes sent. | No transfer price is listed |
| Encryption in transit | Grok Build says it encrypts data for all infrastructure with TLS 1.2 or higher. No separate price is listed. | No extra amount published |
| Encryption at rest | Grok Build says it encrypts data for all infrastructure with AES-256. No separate price is listed. | No extra amount published |
| Daily backup to separate storage | The Apps pages do not describe a daily backup of a published app's database, or a copy the owner can keep in separate storage. No backup price is listed. | No backup price is listed |
| Google calendar reads | Public pages and public iCal files. | No fee listed |
| Language model while the app runs | The running prototype makes no model calls. | $0 |
| Email, text messages, and payments | The prototype uses none of these. | $0 |
| Sign-in | A private or team app uses Grok Build sign-in. No separate price is listed. | No extra amount published |
| **Total** | The only published operating price for this 6-month run is the Pro plan. | **$120** |

## Security standards

The architecture's security standards are in `docs/architecture.md`. Publishing in Grok supplies hosting, Postgres, secrets, and sign-in for a private or team app. The published pages do not describe the rest of those standards as controls the owner can turn on. The running prototype does not implement them either. No separate price is listed for adding them.

| Standard in the architecture | What the published pages say |
| --- | --- |
| Passkeys and authenticator-app multifactor authentication | A private or team app uses Grok Build sign-in. The Apps pages do not describe passkeys or authenticator-app codes for the published app. |
| Short-lived sessions, household roles, and PostgreSQL row-level security | These are application controls. The Apps pages do not describe them. |
| Tamper-evident audit log for parents | Team setting changes are recorded in a team audit log. The Apps pages do not describe an audit log that parents can review. |
| TLS 1.3 and mutual TLS between internal services | Grok Build documents TLS 1.2 or higher. The Apps pages do not document TLS 1.3 or mutual TLS for a published app. |
| AES-256, a data key for each household, and an HSM-backed key service | Grok Build documents AES-256 at rest, with keys managed by Grok Build. Customer-managed keys are an Enterprise feature, and the encryption page describes them for Cloud Agent data. |
| Field-level encryption | Application work. No published price. |
| Secrets manager and rotation | Published apps can use secrets from the Apps dashboard. The agent never sees the values. The Apps pages do not describe rotation. |
| Private networks | Each app runs in a dedicated hosting account, isolated from other teams and users. The Apps pages do not give the owner a private network to configure. |
| Code scanning, a software bill of materials, and penetration tests | Each publish runs secret checks and an AI security review. The Cloud Agent security page says Grok Build commits to at-least-annual penetration testing. That is Grok Build's own testing, and no price is listed for a CalendarConcierge penetration test. |
| Encrypted backups in a separate account, with restore tests | The Apps pages say an unpublished app's database is deleted after 7 days, and that an unpublished app's secrets and database cannot be recovered after the Enterprise inactivity period. They do not describe a daily backup of the app database. |
| Compliance targets | The Cloud Agent security page says Grok Build is SOC 2 Type 2 compliant. The architecture still says qualified professionals must confirm compliance before launch. Those review fees are not published prices. |

## Outside the $120

- Premium lists code and app hosting and is $30 a month, or $180 for 6 months. Super is $100 a month and Ultra is $200 a month. Plus does not include Cloud Agents.
- Building or republishing the app with an agent draws from the Pro usage pools. The official pages do not publish a dollar amount for those pools, and this estimate leaves that development usage out.
- On-demand usage on Pro is off until it is turned on. This estimate assumes it stays off.
- A custom domain is not part of this estimate. The published app uses the address chosen at publish.
- The Grok Bot data page says the production control plane is backed up daily, encrypted, to a separate recovery facility. That sentence is about Grok Bot's control plane. The Apps pages do not say that backup covers a published app's database.
- US-only data residency is an Enterprise feature. It adds 10% to model pricing. The running prototype makes no model calls, and this estimate does not use Enterprise.

## Sources

- Legacy Pro price and Cloud Agents: the Grok pricing help page and the legacy Grok Build plans page
- Premium, Super, Ultra, and Plus: the Grok pricing page
- Hosting, Postgres, secrets, sign-in, publish checks, and database deletion: the Grok Build Apps page
- TLS 1.2 or higher and AES-256: the Grok Build privacy and data governance page, and the network configuration page
- Customer-managed keys: the privacy and data governance page
- SOC 2 Type 2 and penetration testing: the Cloud Agent security overview
- Control-plane backup: the Grok Bot data and privacy page
