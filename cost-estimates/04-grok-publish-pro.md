# Publish CalendarConcierge in Grok for 30 days, on a Pro account

- Prepared: December 31, 2026
- Scenario: the 30-day Grok publish, assuming a legacy Pro account rather than Premium
- Period: 30 days
- Total: $20 for the Pro plan, before tax. No extra hosting fee is listed.

On a Pro account, publishing CalendarConcierge in Grok for 30 days adds no separately listed operating charge. Legacy Pro is $20 a month. A 30-day run fits in one monthly billing period.

Pro is a legacy Grok Build plan. It includes Cloud Agents, and Apps are available on paid plans that include Cloud Agents. The official pages list no separate fee for hosting a published app. Premium is not required for this.

The prototype still cannot keep SQLite after it is published. The published app refuses to start unless a database address is set, and the current files declare Postgres, so a publish as-is stores the data in Postgres. Official pages list no separate price for that database. Anything the published app writes to disk is also lost when its server restarts.

## Costs

| Item | Detail | 30-day cost |
| --- | --- | --- |
| Legacy Pro plan | $20 for one month. | $20 |
| App hosting | One published app for 30 days. No separate hosting fee is listed. | No extra amount published |
| SQLite | Public domain. The published host will not keep this database. | $0 |
| Postgres, if the current files are published as they stand | No separate database price is listed. | No extra amount published |
| Google calendar and Google Sites reads | Public pages and public iCal files. The app does not call the Google Calendar API. | No fee listed |
| Language model while the app runs | The running prototype makes no model calls. | $0 |
| Email, text messages, and payments | The prototype uses none of these. | $0 |
| Sign-in | A private or team app uses Grok Build sign-in. No separate price is listed. | No extra amount published |

## Volume

The volume is the same as the first Grok estimate. Each of the four sources is read once an hour, and those downloads were about 8.13 GB in 30 days. No published price depends on that volume.

Building or republishing the app with an agent draws from the Pro usage pools. The official pages do not publish a dollar amount for those pools, and this estimate leaves that development usage out.
