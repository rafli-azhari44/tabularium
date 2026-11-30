-- =====================================================================
-- TABULARIUM SQL cross-check (DuckDB)
--
-- Purpose: re-run the Excel checks with a second, independent method.
-- If Excel and SQL give the same IDs, your result is far more credible.
--
-- How the runner reads this file:
--   * Every block starts with a line "-- name: <block_name>".
--   * The block named "setup" runs first and creates typed views.
--   * Blocks named "<module>__<check>" must return one column named id.
--     The runner saves them to findings_sql/<module>__<check>.csv.
--   * Blocks named "summary__<anything>" are printed as tables.
--   * Any block that still has a line starting with "-- TODO" is
--     skipped, so an unfinished exercise never pollutes your results.
--
-- Run from the project root:  python run_sql_crosscheck.py
-- Then validate:              python validate_findings.py --findings findings_sql
-- =====================================================================

-- name: setup
CREATE OR REPLACE VIEW dsr_raw AS
SELECT * FROM read_csv('data/raw/dsr_requests.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW dsr_typed AS
SELECT
    request_id,
    strptime(received_at, '%Y-%m-%d %H:%M')                         AS received_at,
    channel,
    NULLIF(branch_code, '')                                          AS branch_code,
    customer_id,
    request_type,
    identity_verified,
    strptime(forwarded_to_dpg_at, '%Y-%m-%d %H:%M')                 AS forwarded_to_dpg_at,
    strptime(NULLIF(completed_at, ''), '%Y-%m-%d %H:%M')            AS completed_at,
    status,
    intake_unit,
    resolution_code
FROM dsr_raw;

CREATE OR REPLACE VIEW sla_rules AS
SELECT * FROM (VALUES
    ('ACCESS',              'STATUTORY',  72),
    ('RECTIFICATION',       'STATUTORY',  72),
    ('CONSENT_WITHDRAWAL',  'STATUTORY',  72),
    ('RESTRICTION',         'STATUTORY',  72),
    ('ERASURE',             'INTERNAL',  336),
    ('OBJECTION_AUTOMATED', 'INTERNAL',  336),
    ('PORTABILITY',         'INTERNAL',  336)
) AS t(request_type, sla_category, sla_hours);

CREATE OR REPLACE VIEW hr AS
SELECT
    employee_id, full_name, job_title, division, branch_code,
    CAST(hire_date AS DATE)                    AS hire_date,
    employment_status,
    CAST(NULLIF(exit_date, '') AS DATE)        AS exit_date,
    CAST(NULLIF(transfer_date, '') AS DATE)    AS transfer_date,
    NULLIF(previous_job_title, '')             AS previous_job_title
FROM read_csv('data/raw/hr_employees.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW users AS
SELECT
    user_id, username,
    NULLIF(employee_id, '')                                   AS employee_id,
    role_code, account_status,
    strptime(created_at, '%Y-%m-%d %H:%M')                   AS created_at,
    strptime(last_login_at, '%Y-%m-%d %H:%M')                AS last_login_at,
    bulk_export_enabled
FROM read_csv('data/raw/core_system_users.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW role_matrix AS
SELECT * FROM read_csv('data/raw/role_matrix.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW customers AS
SELECT * FROM read_csv('data/raw/customers.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW consents AS
SELECT
    customer_id, marketing_consent, consent_channel,
    strptime(consent_recorded_at, '%Y-%m-%d %H:%M')                AS consent_recorded_at,
    strptime(NULLIF(consent_withdrawn_at, ''), '%Y-%m-%d %H:%M')   AS consent_withdrawn_at,
    third_party_sharing_consent
FROM read_csv('data/raw/marketing_consents.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW calls AS
SELECT
    call_id, customer_id,
    strptime(call_start, '%Y-%m-%d %H:%M')   AS call_start,
    CAST(duration_sec AS INTEGER)            AS duration_sec,
    campaign, agent_id, channel_operator, recording_available, call_outcome
FROM read_csv('data/raw/telemarketing_calls.csv', header = true, all_varchar = true);

-- =====================================================================
-- T1  DSR deadline audit  (complete worked example)
-- =====================================================================

-- name: dsr__dq_duplicate_request_id
SELECT request_id AS id
FROM dsr_typed
GROUP BY request_id
HAVING COUNT(*) > 1
ORDER BY id;

-- name: dsr__dq_negative_duration
SELECT DISTINCT request_id AS id
FROM dsr_typed
WHERE completed_at IS NOT NULL AND completed_at < received_at
ORDER BY id;

-- name: dsr__dq_closed_without_completion
SELECT DISTINCT request_id AS id
FROM dsr_typed
WHERE status = 'CLOSED' AND completed_at IS NULL
ORDER BY id;

-- name: dsr__statutory_sla_breach
WITH dedup AS (
    SELECT DISTINCT * FROM dsr_typed            -- exact duplicate rows collapse here
),
scoped AS (
    SELECT d.*, s.sla_category, s.sla_hours
    FROM dedup d
    JOIN sla_rules s USING (request_type)
    WHERE NOT (d.completed_at IS NOT NULL AND d.completed_at < d.received_at)
      AND NOT (d.status = 'CLOSED' AND d.completed_at IS NULL)
),
measured AS (
    SELECT *,
           date_diff('minute', received_at,
                     CASE WHEN status = 'OPEN' THEN TIMESTAMP '2026-09-30 23:59'
                          ELSE completed_at END) / 60.0 AS elapsed_hours
    FROM scoped
)
SELECT request_id AS id
FROM measured
WHERE sla_category = 'STATUTORY' AND elapsed_hours > sla_hours
ORDER BY id;

-- name: dsr__internal_sla_breach
WITH dedup AS (SELECT DISTINCT * FROM dsr_typed),
scoped AS (
    SELECT d.*, s.sla_category, s.sla_hours
    FROM dedup d JOIN sla_rules s USING (request_type)
    WHERE NOT (d.completed_at IS NOT NULL AND d.completed_at < d.received_at)
      AND NOT (d.status = 'CLOSED' AND d.completed_at IS NULL)
),
measured AS (
    SELECT *,
           date_diff('minute', received_at,
                     CASE WHEN status = 'OPEN' THEN TIMESTAMP '2026-09-30 23:59'
                          ELSE completed_at END) / 60.0 AS elapsed_hours
    FROM scoped
)
SELECT request_id AS id
FROM measured
WHERE sla_category = 'INTERNAL' AND elapsed_hours > sla_hours
ORDER BY id;

-- name: summary__dsr_statutory_by_channel
WITH dedup AS (SELECT DISTINCT * FROM dsr_typed),
scoped AS (
    SELECT d.*, s.sla_category, s.sla_hours
    FROM dedup d JOIN sla_rules s USING (request_type)
    WHERE NOT (d.completed_at IS NOT NULL AND d.completed_at < d.received_at)
      AND NOT (d.status = 'CLOSED' AND d.completed_at IS NULL)
),
measured AS (
    SELECT *,
           date_diff('minute', received_at,
                     CASE WHEN status = 'OPEN' THEN TIMESTAMP '2026-09-30 23:59'
                          ELSE completed_at END) / 60.0 AS elapsed_hours
    FROM scoped
)
SELECT COALESCE(channel, 'TOTAL')                              AS channel,
       COUNT(*)                                                AS statutory_requests,
       SUM(CASE WHEN elapsed_hours > sla_hours THEN 1 ELSE 0 END) AS breaches,
       ROUND(100.0 * SUM(CASE WHEN elapsed_hours > sla_hours THEN 1 ELSE 0 END) / COUNT(*), 1) AS breach_rate_pct
FROM measured
WHERE sla_category = 'STATUTORY'
GROUP BY ROLLUP (channel)
ORDER BY GROUPING(channel), channel;

-- =====================================================================
-- T2  Joiner-Mover-Leaver access review  (your exercise)
-- Hints: join users to hr on employee_id, then hr.job_title to
-- role_matrix.job_title. Use account_status = 'ACTIVE' everywhere.
-- When your query is ready, delete the "-- TODO" line in that block.
-- =====================================================================

-- name: access__leaver_active_account
-- TODO: active accounts whose employee is RESIGNED with exit_date <= DATE '2026-09-30'
SELECT NULL AS id WHERE FALSE;

-- name: access__leaver_login_after_exit
-- TODO: subset of the above where CAST(last_login_at AS DATE) > exit_date
SELECT NULL AS id WHERE FALSE;

-- name: access__role_mismatch
-- TODO: active accounts of ACTIVE employees where role_code <> allowed_role_code of the current job_title
SELECT NULL AS id WHERE FALSE;

-- name: access__unauthorized_bulk_export
-- TODO: active accounts with bulk_export_enabled = 'Y' whose role_code has bulk_export_allowed = 'N'
-- Tip: build a role-level lookup with SELECT DISTINCT allowed_role_code, bulk_export_allowed FROM role_matrix
SELECT NULL AS id WHERE FALSE;

-- name: access__generic_account
-- TODO: active accounts with no employee_id
SELECT NULL AS id WHERE FALSE;

-- name: access__duplicate_active_employee
-- TODO: return employee_id AS id for employees with more than one ACTIVE account
SELECT NULL AS id WHERE FALSE;

-- =====================================================================
-- T3  Consent and telemarketing  (your exercise)
-- Hints: LEFT JOIN calls to customers and consents on customer_id.
-- Outside hours: dayofweek(call_start) = 0 means Sunday in DuckDB,
-- hour(call_start) < 8 OR hour(call_start) >= 18.
-- =====================================================================

-- name: telemarketing__no_consent
-- TODO: calls to known customers whose marketing_consent = 'N'
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__after_withdrawal
-- TODO: calls after consent_withdrawn_at (consent register)
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__outside_hours
-- TODO
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__no_recording
-- TODO
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__rejected_withdrawn_review
-- TODO: calls to customers with relationship_status REJECTED_APPLICATION or WITHDRAWN_APPLICATION
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__unknown_source
-- TODO: calls whose customer_id is not in customers
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__repeat_after_dnc
-- TODO: calls made after the first MINTA_TIDAK_DIHUBUNGI outcome of the same customer
-- Tip: MIN(call_start) FILTER (WHERE call_outcome = 'MINTA_TIDAK_DIHUBUNGI') per customer
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__withdrawal_not_synced
-- TODO: return customer_id AS id for CLOSED CONSENT_WITHDRAWAL requests (deduplicated)
-- whose consent register still has no consent_withdrawn_at
SELECT NULL AS id WHERE FALSE;

-- name: telemarketing__calls_after_dsr_withdrawal
-- TODO: calls after LEAST(completed_at, received_at + INTERVAL 72 HOUR) of a CLOSED CONSENT_WITHDRAWAL request
SELECT NULL AS id WHERE FALSE;
