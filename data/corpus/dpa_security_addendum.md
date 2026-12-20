# Data Processing and Security Addendum (DPA-2026)

## DPA-3.2 Data Residency and Regional Pinning
Under DPA-3.2, Enterprise customers may pin primary data storage and inference processing to either the US (us-central1) or EU (europe-west4) regions. Cross-region transfer of customer document payloads is disabled by default unless the tenant explicitly enables global failover in the admin console.

## DPA-5.1 Security Breach Notification Timeline
Under DPA-5.1, Northstar will notify affected customers of any confirmed personal data breach without undue delay and no later than 48 hours after confirmation by the Security Incident Response Team (SIRT). Notifications include affected dataset categories, timeline of unauthorized access, and containment actions taken.

## DPA-6.4 Subprocessor Change Notice
Under DPA-6.4, Northstar maintains a public list of authorized subprocessors and provides at least 30 calendar days advance written notice before onboarding a new subprocessor that handles customer data. Customers may object on reasonable data-protection grounds within 15 calendar days of notice.

## SEC-KEY-02 Encryption Standards and Customer-Managed Keys
Control SEC-KEY-02 mandates TLS 1.3 for all external traffic in transit and AES-256-GCM encryption for stored indices, backups, and object payloads. Enterprise customers on the Regulated add-on may configure Customer-Managed Encryption Keys (CMEK) via Cloud KMS or Azure Key Vault, with automatic key rotation every 90 days.

## SEC-RET-09 Data Retention and Post-Termination Deletion
Control SEC-RET-09 guarantees that upon contract termination, Customer may export all indexed documents and evaluation logs for 30 calendar days. After the 30-day export window, production databases are cryptographically purged within 15 calendar days, and encrypted backups expire automatically within 35 calendar days.
