# Operate CalendarConcierge on AWS for 6 months, with the architecture security standards

- Prepared: January 1, 2027
- Scenario: two children, two sources each, using the MDI wrestling calendars, in US East (N. Virginia)
- Period: January 1, 2027 through June 30, 2027 (181 days, 4,344 hours)
- Total: $1,692.98 before tax

This estimate prices a deployment that follows the security standards in `docs/architecture.md`, encrypts data at rest and in transit, counts the calendar downloads, and keeps a daily backup in a separate AWS account. The running prototype does not yet implement these controls. Prices were checked on January 1, 2027, against AWS price lists and pricing pages. Free-tier credits are not subtracted, because eligibility is unknown.

The server checks each source every four hours. Each of the four sources is read 1,086 times in 181 days. The first read of each source is the initial ingest. The other 1,085 reads are the update checks.

## Download sizes

These sizes were measured on January 1, 2027. Each source read downloads the Google Sites page and then the calendar file. The byte counts include response headers and bodies.

| Download | Body bytes | Header bytes |
| --- | --- | --- |
| Meets page | 112,601 | 3,355 |
| Meets calendar | 2,083,428 | 3,904 |
| Practices page | 112,650 | 3,360 |
| Practices calendar | 3,340,180 | 3,888 |

One read of all four sources downloads 11,326,732 bytes and sends 1,790 bytes of requests. TLS handshake bytes were not measured.

| Traffic | Bytes | Charge |
| --- | --- | --- |
| Initial ingest, inbound | 11,326,732 | $0. Data transfer in from the internet is $0.00 per GB. |
| Update checks, inbound | 12,289,504,220 | $0 for internet transfer in. |
| Requests sent to Google, all reads | 1,943,940 | $0. This is inside the 100 GB monthly allowance for data transfer out to the internet. |
| NAT gateway processing, initial ingest | 11,328,522 | Less than half a cent, shown as $0.00. The NAT gateway charges $0.045 per GB processed, in either direction. |
| NAT gateway processing, update checks | 12,291,446,370 | $0.52 |

The calendar server sits in a private subnet, so these downloads pass through a NAT gateway. Internet transfer in is free, and the NAT processing charge still applies. One GB is counted as 1,073,741,824 bytes.

## Costs

| Item | Detail | 6-month cost |
| --- | --- | --- |
| Application server | One Linux `t4g.micro` with 1 GiB of memory, at $0.0084 an hour. The earlier Lightsail estimate recorded about 171 MB of memory for the running prototype. | $36.49 |
| Server disk | 20 GB of gp3 storage, at $0.08 per GB-month. Amazon EBS encrypts the volume with AES-256. This estimate uses a customer managed KMS key. | $9.60 |
| Postgres | One RDS for PostgreSQL `db.t4g.micro`, Single-AZ, at $0.016 an hour. Storage encryption uses AES-256 and a customer managed KMS key. RDS for PostgreSQL 16 supports TLS 1.3, and `rds.force_ssl` is on by default for PostgreSQL 15 and later. | $69.50 |
| Database disk | 20 GiB of gp3 storage, the minimum on the RDS for PostgreSQL pricing page, at $0.115 per GB-month. | $13.80 |
| NAT gateway | $0.045 an hour, so the private server can download calendars. | $195.48 |
| NAT gateway processing, initial ingest | The first read of the four sources. | $0.00 |
| NAT gateway processing, update checks | The later reads, 11.45 GB processed. | $0.52 |
| Public IPv4 address | One address on the NAT gateway, at $0.005 an hour. The load balancer is internal, so it has no public IPv4 address. | $21.72 |
| Load balancer | One internal Application Load Balancer, at $0.0225 an hour. The listener uses a TLS 1.3 security policy. | $97.74 |
| CloudFront Business | $200 a month. This plan is the lowest flat-rate plan that includes private origins in a VPC. It also includes the CDN, WAF, DDoS protection, DNS, a TLS certificate, and logging. CloudFront can require TLS 1.3 from viewers, and it supports TLS 1.3 to the origin. | $1,200.00 |
| Key management | Two customer managed KMS keys, one in the application account and one in the backup account, at $1 a month each. AWS KMS uses FIPS 140-3 Level 3 hardware security modules. The first 20,000 KMS requests each month are free. | $12.00 |
| Secrets | Two secrets, for the database password and the application secret, at $0.40 a month each. The public calendars in this prototype have no provider token. | $4.80 |
| Server scanning | Amazon Inspector scans the EC2 instance. The US East (N. Virginia) example price is $1.2528 per instance-month. | $7.52 |
| Code scanning | The repository is 322,441 bytes, under the 10 MB billing unit. This estimate assumes one static scan and one dependency scan each week, 26 weeks, at $0.15 per scan. | $7.80 |
| Domain registration | One year of a standard .com, at $16. CloudFront Business includes DNS. | $16.00 |
| Daily backup in a separate account | One encrypted snapshot copy each day, kept for the 181 days. A same-Region copy to another account has no data transfer charge. The backup account has no database, so its free backup allowance is zero. Backup storage above the free allowance is $0.095 per GB-month. | $0.01 |
| Sign-in | Amazon Cognito Essentials includes passkeys and authenticator-app codes. Essentials includes 10,000 monthly active users at no charge. | $0.00 |
| Account audit trail | CloudTrail delivers the first copy of management events to Amazon S3 at no charge. | $0.00 |
| Internet transfer for calendar reads | Inbound transfer is free. Outbound requests stay inside the free monthly allowance. | $0.00 |
| Google calendar reads | Public pages and public iCal files. | $0.00 |
| Language model, email, text messages, and payments | The running prototype uses none of these. | $0.00 |
| **Total** | | **$1,692.98** |

The local database is 159,744 bytes. The backup line assumes each daily copy stores that full size, and that the copies are kept for the whole period. RDS says a backup follows the data stored, and later backups are incremental, so the real backup size can differ. The source account's automated backups stay inside the free allowance, which equals the 20 GiB of provisioned database storage.

## How this maps to the security standards

| Standard in the architecture | What this estimate pays for |
| --- | --- |
| Passkeys and authenticator-app multifactor authentication | Cognito Essentials |
| Household roles, PostgreSQL row-level security, short-lived sessions, caregiver access | Application work on RDS for PostgreSQL. No separate AWS price. |
| Tamper-evident audit log | Stored in the encrypted database. CloudTrail records AWS account activity. |
| TLS 1.3 for traffic | CloudFront viewer policy, origin TLS 1.3, load balancer TLS 1.3 policy, and RDS for PostgreSQL 16 |
| AES-256, envelope encryption, a data key for each household, HSM-backed KMS | RDS encryption, EBS encryption, and customer managed KMS keys. Household data keys are application work. KMS charges for the API calls, and the monthly free tier covers 20,000 requests. |
| Field-level encryption for sensitive fields | Application work using those KMS keys. No separate AWS price. |
| Secrets manager and rotation | Secrets Manager. Rotation creates a new secret version, and AWS does not charge for creating that version. |
| OWASP ASVS, content security policy, security headers, rate limits | Application work, plus the WAF included in CloudFront Business |
| Private networks and least-privilege permissions | Private subnets, an internal load balancer, and a CloudFront VPC origin |
| Scan code and dependencies, and keep a software bill of materials | Amazon Inspector. The bill of materials can be produced by the build. |
| Encrypted backups in a separate account | Daily snapshot copies into a second account, encrypted with that account's KMS key |
| Data minimization, discreet notifications, revocable calendar links, WCAG 2.2 AA | Application work. No separate AWS price. |

## Standards this price does not fully buy

- Mutual TLS between internal services. CloudFront documents that origin mutual TLS cannot be used with VPC origins. The Application Load Balancer documents mutual TLS for clients that connect to the load balancer. The RDS for PostgreSQL SSL page documents TLS and verification of the database server certificate. This estimate keeps the private-network design and TLS 1.3, and it does not add a private certificate authority. AWS Private CA short-lived mode is $50 a month, plus $0.058 per certificate, if a later design issues internal certificates.
- Independent penetration tests. The architecture asks for them. AWS does not publish a price for that work.
- SOC 2 Type II, ISO/IEC 27001, ISO/IEC 27701, and legal review of GDPR, CCPA/CPRA, COPPA, PCI DSS, CAN-SPAM, and TCPA. The architecture says qualified professionals must confirm compliance. Those fees are not AWS list prices.
- Inbound email checks and attachment malware scanning. The prototype has no inbound email. SPF, DKIM, and DMARC checks have no AWS charge in this estimate. A malware scanner would be a later line, and this estimate does not invent that price.
- Restore tests. The architecture says to test restores. A test starts a temporary database at the same $0.016 hourly rate. The architecture does not say how long a test runs, so that charge is outside the total.
- Load balancer capacity units. The price is $0.008 per capacity-unit hour. Parent page views were not measured, so this usage charge is outside the total.
- Secrets Manager API calls, at $0.05 per 10,000 calls. The call count was not measured.
- CloudFront Business includes 10 million requests and 50 TB of transfer each month. This household's page views were not measured. The plan price does not change inside that allowance.

## Reliability items outside the security total

The architecture's reliability section also asks for deployment across availability zones and a standby region. Those are separate from the security section.

- RDS `db.t4g.micro` Multi-AZ is $0.032 an hour, and Multi-AZ gp3 storage is $0.23 per GB-month. For 6 months that is $139.01 for the instance and $27.60 for 20 GiB, which is $83.31 more than the Single-AZ database lines above.
- A standby Region with its own Single-AZ `db.t4g.micro` and 20 GiB would add $83.30, plus cross-Region snapshot transfer. The price list charges $0.01 per GB from US East (N. Virginia) to US East (Ohio). This household's backup volume makes that transfer charge less than one cent.

## Sources

- EC2, EBS, NAT gateway, load balancer, and public IPv4 prices: AWS price lists for US East (N. Virginia), and the VPC pricing page
- RDS instance, storage, and backup prices: the RDS price list, the RDS for PostgreSQL pricing page, and the RDS backup documentation
- Data transfer in and out: the AWS Data Transfer price list for US East (N. Virginia), and the EC2 pricing page statement that 100 GB of internet transfer out is free each month
- CloudFront Business: the CloudFront pricing page
- KMS, Secrets Manager, Cognito, Inspector, Private CA, and CloudTrail: the pricing pages for those services
- Domain registration: the Route 53 domain registration price list, .com at $16.00 per year
- Snapshot copy to another account: the RDS documentation for copying a DB snapshot
