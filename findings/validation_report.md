# TABULARIUM validation report

Ground truth: synthetic answer key produced by `generate_tabularium_data.py`.

- Core tickets T1-T3: detected 308 of 308 ground-truth cases across 12 checks (recall 100.0%), 0 false positives (precision 100.0%).
- All submitted checks: detected 308 of 308 ground-truth cases across 12 checks (recall 100.0%), 0 false positives (precision 100.0%).

| check | expected | found | missed | extra |
|---|---:|---:|---:|---:|
| dsr.dq_negative_duration | 4 | 4 | 0 | 0 |
| dsr.dq_closed_without_completion | 5 | 5 | 0 | 0 |
| dsr.dq_duplicate_request_id | 3 | 3 | 0 | 0 |
| dsr.statutory_sla_breach | 136 | 136 | 0 | 0 |
| dsr.internal_sla_breach | 3 | 3 | 0 | 0 |
| access.leaver_active_account | 19 | 19 | 0 | 0 |
| access.leaver_login_after_exit | 6 | 6 | 0 | 0 |
| access.role_mismatch | - | not submitted | | |
| access.unauthorized_bulk_export | 7 | 7 | 0 | 0 |
| access.generic_account | - | not submitted | | |
| access.duplicate_active_employee | - | not submitted | | |
| telemarketing.no_consent | 37 | 37 | 0 | 0 |
| telemarketing.after_withdrawal | 18 | 18 | 0 | 0 |
| telemarketing.outside_hours | 29 | 29 | 0 | 0 |
| telemarketing.no_recording | 41 | 41 | 0 | 0 |
| telemarketing.rejected_withdrawn_review | - | not submitted | | |
| telemarketing.unknown_source | - | not submitted | | |
| telemarketing.repeat_after_dnc | - | not submitted | | |
| telemarketing.withdrawal_not_synced | - | not submitted | | |
| telemarketing.calls_after_dsr_withdrawal | - | not submitted | | |
| incidents.late_notification | - | not submitted | | |
| incidents.possible_misclassification | - | not submitted | | |
| vendors.processor_without_agreement | - | not submitted | | |
| vendors.unapproved_subprocessor | - | not submitted | | |
| vendors.overseas_without_basis | - | not submitted | | |
| vendors.assessment_overdue | - | not submitted | | |
| ropa.missing_lawful_basis | - | not submitted | | |
| ropa.missing_retention | - | not submitted | | |
| ropa.high_risk_without_dpia | - | not submitted | | |
| ropa.cross_border_without_basis | - | not submitted | | |
| ropa.vague_purpose | - | not submitted | | |

| metric | your value | result |
|---|---:|---|
| dsr.statutory_total | 544 | match |
| dsr.statutory_breach_count | 136 | match |
| dsr.statutory_breach_rate_pct | 25,0 | match |
| dsr.branch_channel_breach_rate_pct | 52,4 | match |
| dsr.non_branch_breach_rate_pct | 15,0 | match |
| training.completion_rate_pct | 84,6 | match |
| training.pass_rate_pct | 88,9 | match |
| training.lowest_location | KRW | match |
| training.second_lowest_location | BKS | match |
| training.lowest_item | q07 | match |
| telemarketing.total_calls | 4067 | match |
| telemarketing.recorded_pct | 99,0 | match |
