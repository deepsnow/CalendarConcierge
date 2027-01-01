# Operate CalendarConcierge on AWS for 6 months, with Postgres

- Prepared: December 31, 2026
- Scenario: the AWS deployment above, with the data stored in Postgres
- Period: 6 months
- Total: $148 before tax

That is the earlier $58 for the server and the domain, plus $90 for a Lightsail managed PostgreSQL database at $15 a month for 6 months. The local database on December 31, 2026 was 159,744 bytes, so the $15 plan, with 1 GB of memory and 40 GB of disk, holds this household's data. The app already uses Postgres when `DATABASE_URL` is set.

## Costs

| Item | Detail | 6-month cost |
| --- | --- | --- |
| Hosting | The same $7 Lightsail Linux server, for 6 months. | $42 |
| Postgres | One Lightsail managed PostgreSQL database on the standard plan, with 1 GB of memory, 1 core, 40 GB of SSD, and 100 GB of transfer, at $15 a month. | $90 |
| Domain registration | One year of a standard .com. | $16 |
| DNS | Lightsail DNS management is free. | $0 |
| HTTPS certificate | Lightsail certificates are free. | $0 |
| Public IPv4 address | No charge while it stays attached to the server. | $0 |
| Data transfer | Calendar downloads stay inside the server allowance. Lightsail says transfer between a Lightsail instance and a Lightsail managed database is free when private addresses are used. | $0 |
| Database backups | Lightsail automatic backups are free and keep the last 7 days. | $0 |
| Google calendar reads | Public pages and public iCal files. | $0 |
| Language model, email, text messages, and payments | The running prototype uses none of these. | $0 |

## Outside the $148

- The Lightsail pricing page labels the $15 plan as having no data encryption, and labels the $30 plan as data encrypted. The database FAQ says Lightsail encrypts data at rest and in motion. Using the $30 plan would add $90, and the 6-month total would be $238.
- The high availability plan for the 1 GB database is $30 a month. That would also make the total $238.
- If the domain's DNS stays on Route 53, the total would be $151.
- Manual database snapshots cost $0.05 per GB-month, and only matter if a backup must last longer than 7 days.
- Sign-in is still the prototype's Grok Build sign-in. Cognito is not in the app today.
- Free-tier credits are not subtracted, because eligibility is unknown.
