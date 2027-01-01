# Publish CalendarConcierge in Grok for 30 days

- Prepared: December 31, 2026
- Scenario: publish the prototype as-is, retaining SQLite, with two children and two sources each
- Period: 30 days

Publishing CalendarConcierge for 30 days has no separately listed operating charge beyond the plan that is allowed to host an app. Premium lists code and app hosting at $30 a month, before tax. If you already have Premium, Super, Ultra, or another paid plan with cloud agents, the official pages list no extra charge for this 30-day run.

The prototype cannot keep SQLite after it is published. The published app refuses to start unless a database address is set, and the current files declare Postgres, so a publish as-is stores the data in Postgres. Official pages list no separate price for that database. Anything the published app writes to disk is also lost when its server restarts.

## Costs

| Item | Detail | 30-day cost |
| --- | --- | --- |
| Plan that can host an app | Premium is $30 for one month, or $300 a year. Super is $100 a month and Ultra is $200 a month. Plus does not include cloud agents. | $30 if Premium is the plan needed |
| App hosting | One published app for 30 days. No separate hosting fee is listed. | No extra amount published |
| SQLite | Public domain. The published host will not keep this database. | $0 |
| Postgres, if the current files are published as they stand | The host provisions Postgres because the project declares a database. No separate database price is listed. | No extra amount published |
| Google calendar and Google Sites reads | The app downloads public pages and public iCal files. It does not call the Google Calendar API. Google's calendar help pages list no fee for a public iCal address. | No fee listed |
| Language model | The running prototype makes no model calls, so operating it does not use model credits. | $0 |
| Email, text messages, and payments | The prototype uses none of these. | $0 |
| Sign-in | A private or team app uses Grok Build sign-in. No separate price is listed. | No extra amount published |

## Volume

Each of the four sources is read once an hour, which is 2,880 checks and 5,760 downloads in 30 days. Measured on December 31, 2026, those downloads are about 8.13 GB, and reading plus parsing them takes about 5.8 hours of work across the month. Smaller calendars would download less. No published price depends on that volume.

Building the app with an agent is separate from operating it, and this estimate leaves that development usage out.
