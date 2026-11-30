**17 — BACKUP, RESTORE &  
DISASTER RECOVERY**

**v0.1**

Operational specification for backup architecture, restore procedures, disaster recovery, verification and recovery objectives.

<img src="assets/17/media/image1.png" style="width:6.9in;height:2.99in" />

**Status: DESIGN BASELINE • System: Course Administration Platform**

# 1. Purpose and scope

This document defines how production data, generated documents, configuration and recovery-critical metadata are protected, how backups are verified, and how the service is restored after data loss or infrastructure failure. It is subordinate to 01 Architecture, 07 Database Schema, 09 Security & Privacy, 14 Background Jobs and 16 Deployment & Docker.

- Backup is a recovery control, not an archive feature and not a substitute for audit/version history.

- The system must be recoverable without depending on the failed production host.

- Every restore must end with technical validation and business reconciliation before users regain write access.

- Production backup credentials and encryption keys must be separated from ordinary application credentials.

## 1.1 Out of scope

- End-user document archiving policies unrelated to disaster recovery.

- Full legal retention policy for every business record (defined separately).

- High-availability multi-region active/active architecture.

- Continuous replication as a replacement for backups.

# 2. Recovery objectives

<img src="assets/17/media/image1.png" style="width:7in;height:3.03333in" />

| **Objective**          | **v0.1 target**   | **Interpretation**                                                                                                              |
|------------------------|-------------------|---------------------------------------------------------------------------------------------------------------------------------|
| Database RPO           | ≤ 15 minutes      | At most 15 minutes of committed database changes may be lost after catastrophic host loss.                                      |
| Documents RPO          | ≤ 15 minutes      | Generated/signed/uploaded files must have off-site snapshots no older than 15 minutes.                                          |
| Production RTO         | ≤ 4 hours         | Service should be restored to verified production operation within four hours of disaster declaration.                          |
| Single-record recovery | ≤ 2 hours         | Accidental deletion/corruption affecting a limited set should be recoverable without full-site disaster recovery when feasible. |
| Restore drill          | Quarterly minimum | A representative restore is executed and evidenced, not merely discussed.                                                       |

These are engineering targets for v0.1. If the organization later requires lower RPO/RTO, the topology must be revisited rather than silently overloading the same design.

# 3. Backup architecture

<img src="assets/17/media/image2.png" style="width:7in;height:3.96667in" />

## 3.1 Failure domains

| **Copy**            | **Location**                                            | **Purpose**                                 | **Must survive**                                         |
|---------------------|---------------------------------------------------------|---------------------------------------------|----------------------------------------------------------|
| Primary             | Production server / production storage                  | Live service                                | Normal operations                                        |
| Backup repository A | Off-site S3-compatible or physically separate server    | Fast recovery + PITR chain                  | Loss of production host/storage                          |
| Cold/immutable copy | Separate credentials and ideally separate provider/site | Ransomware / credential compromise recovery | Loss/compromise of primary and regular backup repository |

A backup stored only on the same physical disk, same host or same credentials boundary as production does not count as a disaster-recovery backup.

## 3.2 3-2-1 principle adapted for this system

- At least 3 usable copies of critical data: production + off-site backup + cold/immutable backup.

- At least 2 storage/failure-domain types or independent repositories.

- At least 1 copy physically/logically off-site and unreachable with ordinary application credentials.

# 4. What must be backed up

| **Asset**                 | **System of record**                    | **Backup method**                                     | **Priority** |
|---------------------------|-----------------------------------------|-------------------------------------------------------|--------------|
| PostgreSQL data           | PostgreSQL                              | pgBackRest base/differential + continuous WAL archive | CRITICAL     |
| Generated documents       | Persistent document storage             | restic encrypted snapshots                            | CRITICAL     |
| Uploaded/signed evidence  | Persistent document storage             | restic encrypted snapshots                            | CRITICAL     |
| Document templates        | Git + deployed template volume          | Git + snapshot of active deployed templates           | HIGH         |
| Runtime configuration     | Config directory / deployment manifests | Git + encrypted snapshot of non-secret runtime config | HIGH         |
| Secrets / encryption keys | Dedicated secret store / offline escrow | Separate encrypted key escrow; never plain backup     | CRITICAL     |
| Audit data                | PostgreSQL                              | Covered by database backup                            | CRITICAL     |
| Application source        | Git repository                          | Remote Git + release tags                             | HIGH         |
| Container images          | Registry                                | Rebuildable from Git; retain release digests          | MEDIUM       |
| Operational logs          | Host/central log storage                | Optional archive according to operations policy       | MEDIUM       |

## 4.1 Explicit exclusions

- Do not copy the live PostgreSQL Docker volume as the primary database backup mechanism.

- Do not treat Docker images as the only recoverable copy of source/configuration.

- Do not include plaintext .env files with secrets in ordinary file snapshots.

- Do not export production personal data to developer laptops as a backup strategy.

# 5. PostgreSQL backup strategy

v0.1 uses pgBackRest (or an equivalent PostgreSQL-aware physical backup tool approved during implementation) with continuous WAL archiving. The objective is point-in-time recovery (PITR), not only nightly restore points.

| **Mechanism**           | **Schedule / behavior**                                                                           | **Purpose**                                        |
|-------------------------|---------------------------------------------------------------------------------------------------|----------------------------------------------------|
| WAL archive             | Continuous; archive promptly as WAL segments become eligible                                      | PITR and ≤15 min RPO target                        |
| Differential backup     | Daily, e.g. 02:00 Europe/Sofia                                                                    | Daily recovery anchor with lower storage/time cost |
| Full backup             | Weekly, e.g. Sunday 02:00 Europe/Sofia                                                            | Independent weekly base chain                      |
| Repository verification | Daily metadata/check; periodic restore verification                                               | Detect broken or incomplete backup chains          |
| Retention               | At least 4 weekly full chains + associated differential/WAL; exact tuning after size measurements | Operational recovery window                        |

## 5.1 Database consistency rules

- Backups must be taken with a PostgreSQL-aware mechanism that guarantees database consistency.

- WAL archive failures are production alerts, not informational warnings.

- Backup success means repository acceptance and verification, not only process exit code.

- Encryption at rest is mandatory for remote repositories.

- A database restore is performed to a new/empty PostgreSQL instance or explicitly prepared target, never blindly over a running production database.

## 5.2 Point-in-time recovery

> incident_time = 2026-09-23T18:12:00+03:00  
> restore_target = incident_time - safety_margin  
>   
> Restore latest valid base backup  
> Replay WAL until restore_target  
> Promote recovered instance  
> Run integrity + business reconciliation

The safety margin is chosen by the incident commander based on the first known bad transaction/event and audit evidence. The target time must be recorded in the incident log.

# 6. Document and file backup strategy

Generated documents and uploaded evidence are backed up independently from PostgreSQL because the database may contain only metadata/storage keys. A consistent recovery requires both data sets.

| **Control**       | **v0.1 rule**                                                              |
|-------------------|----------------------------------------------------------------------------|
| Snapshot tool     | restic or equivalent content-addressed encrypted backup tool               |
| Frequency         | Every 15 minutes for production document storage                           |
| Daily retention   | 30 daily snapshots                                                         |
| Weekly retention  | 12 weekly snapshots                                                        |
| Monthly retention | 24 monthly snapshots by default; revise if legal retention requires longer |
| Integrity         | Periodic \`restic check\` or equivalent repository verification            |
| File verification | GeneratedDocument checksum must match restored file checksum               |
| Deletion handling | Backup retention is independent from application delete/retention workflow |

## 6.1 Database ↔ document consistency

- A \`GeneratedDocument\` or uploaded evidence record must carry a stable storage key and SHA-256 checksum where defined by 10 Documents & Templates.

- After disaster restore, reconciliation compares database file metadata with actual restored objects/files.

- Missing file with existing DB metadata is a restore blocker for critical document types.

- Orphan file without DB metadata is quarantined for investigation; it is not automatically attached to a record.

# 7. Configuration, secrets and cryptographic keys

| **Item**                        | **Recovery source**                            | **Rule**                                                          |
|---------------------------------|------------------------------------------------|-------------------------------------------------------------------|
| docker compose / deploy scripts | Git tagged release                             | Reproducible deployment; not restored from an arbitrary host copy |
| Caddy / service config          | Git or configuration repository                | Versioned; environment overlays documented                        |
| Environment non-secrets         | Encrypted ops repository or host config backup | May be restored after validation                                  |
| Application secrets             | Secret manager / encrypted offline escrow      | Never committed to Git or ordinary backups                        |
| Backup repository credentials   | Separate secret set                            | Not accessible to application containers                          |
| Encryption master keys          | Offline/secure escrow with recovery procedure  | Loss of key may make encrypted data unrecoverable                 |

Key escrow is a disaster-recovery requirement. A technically perfect encrypted backup that cannot be decrypted is equivalent to no backup.

# 8. Backup scheduling and ownership

Backups are infrastructure operations and must not depend on the application background scheduler defined in 14. They run from the host/operations layer (systemd timers, dedicated backup container, or equivalent). The application may display backup status but must not own the only execution path.

| **Job**                    | **Recommended cadence** | **Owner**                                                       |
|----------------------------|-------------------------|-----------------------------------------------------------------|
| PostgreSQL WAL archive     | Continuous              | Infrastructure / pgBackRest                                     |
| PostgreSQL differential    | Daily                   | Infrastructure                                                  |
| PostgreSQL full            | Weekly                  | Infrastructure                                                  |
| Document snapshot          | Every 15 min            | Infrastructure / restic                                         |
| Repository integrity check | Weekly                  | Infrastructure                                                  |
| Cold/immutable copy        | Monthly minimum         | Operations                                                      |
| Restore drill              | Quarterly minimum       | Operations + application owner + accountant/authorized verifier |

# 9. Backup retention and pruning

Retention is configured by policy, not by ad-hoc cleanup. Pruning runs only after a successful newer backup and repository verification where applicable.

| **Layer**             | **Baseline retention**    | **Notes**                                             |
|-----------------------|---------------------------|-------------------------------------------------------|
| DB PITR/WAL window    | ≥ 30 days                 | Subject to storage sizing and compliance requirements |
| DB weekly full chains | ≥ 4 chains                | Associated dependent backups/WAL retained correctly   |
| Documents daily       | 30 days                   | Fast recent recovery                                  |
| Documents weekly      | 12 weeks                  | Medium-term recovery                                  |
| Documents monthly     | 24 months                 | Baseline only; legal retention may require longer     |
| Cold copy             | 12 monthly copies minimum | Separate credentials/failure domain                   |

- Retention changes require approval and audit evidence.

- No cleanup job may delete the last known-good restore chain.

- Legal/business retention can extend backup retention but should not use backup as the primary records archive.

# 10. Restore types

| **Restore type**                 | **Use case**                                                     | **Method**                                                                                           |
|----------------------------------|------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|
| File-only restore                | One document/evidence file missing or corrupted                  | Restore path/object from restic snapshot; verify checksum                                            |
| Logical record recovery          | Limited accidental data change                                   | Prefer application/audit correction; if impossible, restore isolated DB and extract approved records |
| PITR database restore            | Bad migration, bulk corruption, accidental destructive operation | Restore DB to a point before incident; reconcile files                                               |
| Full host disaster recovery      | Server/disk/site loss                                            | Provision new host → VPN/security → app → DB → files → validation                                    |
| Ransomware/credential compromise | Production and regular backup repo suspect                       | Recover from cold/immutable copy with rotated credentials and clean infrastructure                   |

# 11. Full disaster recovery runbook

<img src="assets/17/media/image3.png" style="width:7in;height:3.36in" />

1.  Declare the incident, assign an incident commander, record time, scope, known-bad event and affected systems.

2.  Put the service into maintenance/read-only mode if any production component is still reachable; stop further writes when corruption is suspected.

3.  Preserve evidence: logs, audit entries, failed migration version, hashes and timestamps.

4.  Provision a clean Linux host according to 16 Deployment & Docker. Restore VPN/firewall first; do not expose application or database publicly.

5.  Restore approved release manifests and application images by immutable digest/tag.

6.  Recover required secrets and cryptographic keys from secure escrow; rotate credentials if compromise is suspected.

7.  Restore PostgreSQL to the selected recovery point. Verify schema migration version and database health.

8.  Restore document storage to a compatible snapshot/recovery time. Run DB↔file reconciliation and checksum validation.

9.  Start application services in maintenance mode. Run migrations only if the restored application version requires the already-approved schema state.

10. Execute smoke tests, critical-path tests and financial/business reconciliation.

11. Obtain explicit authorization to re-open production writes.

12. Re-open service, monitor closely, document data-loss window if any, and complete post-incident review.

# 12. Verification after restore

| **Verification**        | **Pass condition**                                                                           |
|-------------------------|----------------------------------------------------------------------------------------------|
| PostgreSQL health       | Database starts cleanly; expected extensions/schema present; no recovery errors              |
| Migration state         | Django migration state matches intended recovered release                                  |
| Core counts             | Companies/users/courses/trainers/enrollments counts plausible vs pre-incident evidence       |
| Financial invariants    | Allocation sums, payout states and reporting totals pass invariant checks                    |
| Documents               | Critical document metadata points to existing files; checksums match                         |
| Audit                   | Audit trail is readable up to the selected recovery point                                    |
| Authentication/RBAC     | Authorized VPN user can log in; role boundaries still enforced                               |
| Background processing   | Worker/scheduler starts without replaying unsafe duplicate actions                           |
| Exports/reports         | Representative report/export can be generated                                                |
| External reconciliation | Where relevant, bank/payment/accounting totals are compared with independent source evidence |

## 12.1 Reconciliation is mandatory

A restore is not considered complete only because containers are green. For financial/administrative data, the recovered state must be compared with independent evidence such as bank statements, previously delivered documents, export control totals, audit logs and accountant records.

# 13. Backup monitoring and alerts

| **Signal**                | **Alert when**                                                            |
|---------------------------|---------------------------------------------------------------------------|
| Last successful DB backup | Older than 26 hours for differential/full chain                           |
| WAL archive freshness     | No successful archive progress within expected threshold / archive errors |
| Last document snapshot    | Older than 30 minutes                                                     |
| Repository check          | Fails or has not run within policy window                                 |
| Backup storage capacity   | Crosses warning threshold, e.g. 80%                                       |
| Cold copy                 | Missed scheduled monthly copy                                             |
| Restore drill             | Overdue beyond quarterly cadence                                          |

- Alerts must reach a human operator; a log line alone is not an alerting strategy.

- Backup failure must not be silently retried forever without escalation.

# 14. Security controls for backups

- All off-site backups are encrypted in transit and at rest.

- Backup repository credentials are not injected into normal web/api containers.

- Backup repositories use least-privilege credentials; delete/prune rights are separated where possible.

- Cold/immutable copies use separate credentials or an independent account/provider.

- Backup encryption keys have documented escrow/recovery and rotation procedures.

- Production personal data remains protected during restore drills; drills should use isolated infrastructure and controlled access.

- Backup logs must not print database passwords, repository keys, EGN/LNCH or full IBANs.

# 15. Special disaster scenarios

| **Scenario**                 | **Primary response**                                                                                                                          |
|------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| Accidental record deletion   | Use audit/application correction if possible; otherwise isolated PITR restore and controlled data extraction.                                 |
| Bad migration                | Stop writes, identify pre-migration point, restore isolated DB, evaluate forward fix vs PITR; never auto-downgrade production schema blindly. |
| Production disk failure      | Provision clean host, restore latest DB/files, verify and reopen.                                                                             |
| Entire host compromise       | Do not reuse host secrets; rotate credentials, recover to clean server, inspect cold copy if backup repo trust is uncertain.                  |
| Ransomware                   | Isolate systems, rotate credentials, use immutable/cold copy, do not connect clean backups to compromised host.                               |
| Backup repository corruption | Use alternate/cold repository; investigate integrity failure before pruning anything.                                                         |
| Lost backup encryption key   | Invoke key escrow recovery. If no escrow exists, affected encrypted backups are unrecoverable — severity P1.                                  |
| Off-site provider outage     | Continue local production; ensure second/cold copy schedule; no destructive retention until remote service is restored.                       |

# 16. Restore drills

Restore testing is an executable control. At least once per quarter, the team performs a restore into isolated infrastructure and records evidence.

| **Drill step**                 | **Evidence retained**                     |
|--------------------------------|-------------------------------------------|
| Select backup/recovery point   | Backup IDs, timestamps, target time       |
| Provision isolated environment | Host/build identifier, network isolation  |
| Restore DB                     | Tool logs, duration, recovered revision   |
| Restore documents              | Snapshot ID, file count, checksum results |
| Run verification suite         | Test report, reconciliation totals        |
| Measure RTO                    | Start/end timestamps                      |
| Document issues                | Actions, owners, deadlines                |
| Approve drill                  | Named operator + reviewer                 |

- At least one annual drill should assume the original production host is completely unavailable.

- A restore drill that reuses live production volumes or credentials is not a valid disaster-recovery drill.

# 17. Database/schema migration interaction

- Before a production migration classified as high risk, trigger and verify a fresh database backup/recovery point.

- Migration release notes record current and target Django migration states.

- If restore returns the database to an earlier schema, deploy the matching application release first. Do not immediately run newer migrations unless the recovery plan explicitly calls for it.

- Destructive schema migrations use expand/contract strategy from 07; backup does not replace safe migration design.

# 18. Docker and infrastructure recovery files

> infra/  
> compose.yml  
> compose.prod.yml  
> Caddyfile  
> scripts/  
> backup_db.sh  
> backup_files.sh  
> verify_backups.sh  
> restore_db.sh  
> restore_files.sh  
> dr_smoke_test.sh  
> systemd/  
> course-admin-backup-db.\*  
> course-admin-backup-files.\*  
> course-admin-backup-verify.\*  
> ops/  
> DR_RUNBOOK.md  
> BACKUP_INVENTORY.md  
> KEY_ESCROW_PROCEDURE.md

Exact implementation may consolidate scripts, but equivalent executable procedures and version-controlled runbooks are mandatory.

# 19. Status reporting in the application

The application may expose a read-only Operations/Backup status page, but it must not possess repository credentials or be the authority that decides backup success.

| **Field**                | **Source**                                                       |
|--------------------------|------------------------------------------------------------------|
| last_db_backup_at        | Infrastructure writes sanitized backup status record/file/metric |
| last_wal_archive_at      | Infrastructure metric                                            |
| last_documents_backup_at | Infrastructure metric                                            |
| last_repository_check_at | Infrastructure metric                                            |
| last_restore_drill_at    | Operations record                                                |
| backup_health            | Derived GREEN/WARN/FAIL from thresholds                          |

# 20. Acceptance criteria

- Loss of the production server can be recovered using only documented external dependencies, Git/release artifacts, secure secret escrow and off-site backups.

- PostgreSQL PITR can restore to a chosen point inside the retained window.

- Document storage can restore to a snapshot and pass checksum reconciliation with database metadata.

- Backup jobs cannot require the application API/worker to be healthy in order to execute.

- Backup repository credentials are not present in normal application containers.

- A failed WAL archive or stale document backup produces an operator-visible alert.

- Quarterly restore drill evidence is retained.

- RTO and RPO can be measured from logs/records rather than estimated manually.

- Production cannot be declared recovered until smoke tests and business reconciliation pass.

- Cold/immutable backup is recoverable with documented key escrow and separate credentials.

# 21. Implementation order

| **Step** | **Implementation task**                                                                          |
|----------|--------------------------------------------------------------------------------------------------|
| 1        | Select/configure off-site S3-compatible or separate backup repository and cold-copy destination. |
| 2        | Create backup encryption keys, repository credentials and key-escrow procedure.                  |
| 3        | Implement pgBackRest/WAL archive for PostgreSQL and verify restore on staging.                   |
| 4        | Implement restic snapshots for documents/config with 15-minute cadence.                          |
| 5        | Implement retention/prune policies and repository integrity checks.                              |
| 6        | Add host-level systemd timers/dedicated backup execution and logging.                            |
| 7        | Add monitoring/alerts for backup freshness, WAL archive, storage and integrity checks.           |
| 8        | Write scripted DB/file restore commands and isolated DR smoke tests.                             |
| 9        | Perform first full-host restore drill and record measured RTO/RPO.                               |
| 10       | Only after drill success, mark Backup/DR production-ready.                                       |

# 22. First executable milestone

The first milestone is deliberately small and testable:

> 1\. Start staging PostgreSQL and document storage  
> 2. Create sample application data + generated files  
> 3. Run DB backup + document snapshot  
> 4. Delete the staging database and document directory  
> 5. Restore into a clean environment  
> 6. Run migrations/status checks  
> 7. Verify file checksums and representative business totals  
> 8. Record elapsed restore time and achieved recovery point

Until this exercise succeeds repeatably, backup configuration is considered incomplete regardless of how many backup files exist.

# 23. Architecture decisions (ADR summary)

| **Decision**        | **v0.1 choice**                                   | **Reason**                                                        |
|---------------------|---------------------------------------------------|-------------------------------------------------------------------|
| DB protection       | PostgreSQL-aware physical backup + continuous WAL | Enables PITR and consistent database recovery                     |
| File protection     | Encrypted content-addressed snapshots             | Efficient incremental backups and integrity checking              |
| Backup execution    | Infrastructure-owned, outside app scheduler       | Survives application failure                                      |
| Repository          | Off-site + separate cold/immutable copy           | Separates failure and credential domains                          |
| Recovery validation | Technical + business reconciliation               | Green containers are insufficient for financial/admin correctness |
| Restore testing     | Quarterly minimum                                 | A backup is only proven by successful restore                     |
| Secrets             | Separate escrow, not ordinary backup              | Prevents both leakage and unrecoverable encrypted backups         |

# 24. Document control

| **Field**     | **Value**                                                                                   |
|---------------|---------------------------------------------------------------------------------------------|
| Document      | 17 — Backup, Restore & Disaster Recovery                                                    |
| Version       | 0.1                                                                                         |
| Status        | Design baseline                                                                             |
| Depends on    | 01, 07, 09, 14, 16                                                                          |
| Next document | 18 — Observability & Operations v0.1                                                        |
| Change rule   | Changes to RPO/RTO, retention, encryption or recovery topology require architecture review. |
