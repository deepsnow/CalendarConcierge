# Cost estimates

These are the operating-cost estimates prepared for CalendarConcierge. Each estimate assumes two children with two sources each, using the MDI wrestling calendars already in the prototype. Prices exclude tax.

| Estimate | Scenario | Total |
| --- | --- | --- |
| [Publish in Grok for 30 days](01-grok-publish-30-days.md) | Publish the prototype as-is, keep SQLite, Premium or another plan with cloud agents | No separate hosting fee listed. Premium is $30 a month if that plan is needed. |
| [AWS for 6 months, SQLite](02-aws-6-months-sqlite.md) | Own AWS account, SQLite on the server, domain and hosting | $58 |
| [AWS for 6 months, Postgres](03-aws-6-months-postgres.md) | Same AWS deployment, data stored in Postgres | $148 |
| [Publish in Grok on Pro](04-grok-publish-pro.md) | Same 30-day Grok publish, on a legacy Pro account | $20 for the Pro plan. No extra hosting fee listed. |
| [AWS for 6 months, security standards](05-aws-6-months-security.md) | AWS deployment with calendar transfer, encryption, the architecture security standards, and daily backup in a separate account | $1,692.98 |

The first four estimates were checked on December 31, 2026. The security estimate was checked on January 1, 2027.

The Pro estimate replaces the Premium plan line in the first Grok estimate. The Postgres estimate replaces the SQLite database line in the first AWS estimate. The security estimate is a separate AWS deployment.

The first four estimates assumed the earlier schedule, which checked each source once an hour. CalendarConcierge now checks each source every four hours. The published prices in those four estimates do not depend on how often a source is checked. The security estimate uses the four-hour schedule, because its transfer lines depend on the download count.
