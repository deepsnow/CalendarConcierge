# Operate CalendarConcierge on AWS for 6 months, with SQLite

- Prepared: December 31, 2026
- Scenario: deploy to your own AWS account, keep SQLite, include domain registration and hosting
- Period: 6 months
- Total: $58 before tax

That total is one Lightsail server at $7 a month for 6 months, plus $16 to register one standard .com domain. Domain registration is sold by the year, so the $16 covers these 6 months. The estimate assumes a US region with the full data-transfer allowance, SQLite on that server, and two children with two sources each, using the MDI wrestling calendars. The domain name is not chosen yet, and a premium name can cost more.

## Costs

| Item | Detail | 6-month cost |
| --- | --- | --- |
| Hosting | One Lightsail Linux server with 1 GB of memory, 2 vCPUs, a 40 GB SSD, a public IPv4 address, and 2 TB of transfer, at $7 a month. The running prototype uses about 171 MB of memory, and parsing the practices calendar peaked at about 145 MB, so the $5 plan with 0.5 GB would leave little room for the operating system. | $42 |
| Domain registration | One year of a standard .com. Lightsail says that price includes a DNS zone and privacy protection. | $16 |
| DNS | Lightsail DNS management is free, and 3 million queries a month are included. | $0 |
| HTTPS certificate | Lightsail certificates are free. | $0 |
| Public IPv4 address | No charge while it stays attached to the server. | $0 |
| Data transfer | The same four sources downloaded about 8.13 GB in 30 days, about 49 GB over 6 months, plus page views. That stays inside the 2 TB monthly allowance. Outbound transfer above the allowance is $0.09 per GB in US East. | $0 |
| Database | SQLite is public domain, and the disk is part of the $7 plan. | $0 |
| Google calendar reads | The app downloads public pages and public iCal files. Google's calendar help pages list no fee for a public iCal address. | $0 |
| Language model, email, text messages, and payments | The running prototype uses none of these. | $0 |

## Outside the $58

- If the domain's DNS stays on Route 53, the hosted zone is $0.50 a month, which adds $3 over 6 months. The total would be $61.
- Lightsail snapshots cost $0.05 per GB-month. That charge depends on how much disk the server is using, so it is not in the total.
- The prototype's sign-in expects Grok Build. On a plain AWS server it falls back to the simulated viewer. Amazon Cognito's Lite and Essentials tiers include 10,000 monthly active users at no charge, and Cognito is not in the app today.
- Lightsail says new AWS customers can get up to $200 in free credits. Eligibility is unknown, so the total uses list prices.
