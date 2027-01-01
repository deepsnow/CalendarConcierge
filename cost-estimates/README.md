# Cost estimates

These are the four operating-cost estimates prepared for CalendarConcierge. Prices were checked on December 31, 2026, and exclude tax. Each estimate assumes two children with two sources each, using the MDI wrestling calendars already in the prototype.

| Estimate | Scenario | Total |
| --- | --- | --- |
| [Publish in Grok for 30 days](01-grok-publish-30-days.md) | Publish the prototype as-is, keep SQLite, Premium or another plan with cloud agents | No separate hosting fee listed. Premium is $30 a month if that plan is needed. |
| [AWS for 6 months, SQLite](02-aws-6-months-sqlite.md) | Own AWS account, SQLite on the server, domain and hosting | $58 |
| [AWS for 6 months, Postgres](03-aws-6-months-postgres.md) | Same AWS deployment, data stored in Postgres | $148 |
| [Publish in Grok on Pro](04-grok-publish-pro.md) | Same 30-day Grok publish, on a legacy Pro account | $20 for the Pro plan. No extra hosting fee listed. |

The Pro estimate replaces the Premium plan line in the first Grok estimate. The Postgres estimate replaces the SQLite database line in the first AWS estimate.

These estimates assumed the earlier schedule, which checked each source once an hour. CalendarConcierge now checks each source every four hours. The published prices in these estimates do not depend on how often a source is checked.
