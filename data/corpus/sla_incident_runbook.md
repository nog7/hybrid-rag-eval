# Production SLA and Incident Response Runbook

## SLA-T1 Enterprise Tier Availability Target
Under SLA-T1, Northstar commits to 99.95% monthly uptime for core ingestion and query endpoints across multi-zone deployments. Planned maintenance windows scheduled on Sundays between 02:00 and 04:00 UTC with 72 hours advance notice are excluded from downtime calculations.

## SLA-T2 Growth Tier Availability Target
Under SLA-T2, Growth plan tenants receive a 99.50% monthly uptime commitment with business-hours support Monday through Friday from 08:00 to 20:00 UTC. Dedicated incident bridges are reserved for Enterprise SLA-T1 accounts.

## SEV-1 Critical Production Outage Protocol
Severity SEV-1 covers complete unavailability of core APIs, confirmed data corruption, or active multi-tenant security incidents. First response time is 15 minutes 24x7, an Incident Commander must be assigned within 20 minutes, and external status page updates must be published every 30 minutes until resolution. A written root cause analysis (RCA) is delivered within 5 business days.

## SEV-2 Degraded Performance or Partial Outage
Severity SEV-2 covers elevated error rates above 2% or p95 latency exceeding 3,000 milliseconds for more than 10 consecutive minutes without total service loss. First response time is 1 hour, and status updates are issued every 2 hours until metrics return within SLO thresholds.

## RUN-ESC-04 On-Call Escalation Matrix
Runbook RUN-ESC-04 requires primary on-call engineers to acknowledge PagerDuty alerts within 10 minutes. Unacknowledged alerts automatically escalate to the secondary on-call engineer at minute 10 and to the Engineering Manager at minute 20. For SEV-1 outages lasting over 2 hours, the VP of Engineering and Customer Success Lead must join the bridge.

## RUN-DR-08 Disaster Recovery Objectives
Runbook RUN-DR-08 defines a Recovery Time Objective (RTO) of 4 hours and a Recovery Point Objective (RPO) of 15 minutes for regional failovers. Cross-region PostgreSQL snapshots and object storage replication are validated quarterly through automated game-day drills.
