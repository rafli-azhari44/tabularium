#!/usr/bin/env python3
"""
TABULARIUM findings validator (v1.0)

Compares the IDs and metrics you found (in Excel or SQL) with the ground
truth written by generate_tabularium_data.py, then prints recall, precision
and a short report you can quote honestly in a README or CV.

Standard library only.

Usage (run from the project root folder)
    python validate_findings.py --init                  create blank templates
    python validate_findings.py                         validate findings/
    python validate_findings.py --findings findings_sql validate SQL results

How to submit a check
    Save one CSV per check in the findings folder, named exactly like the
    template, for example findings/access__leaver_active_account.csv.
    The file needs one column of IDs. The header name does not matter.
    Excel "CSV UTF-8" and "CSV (Comma delimited)" both work.

How to submit metrics
    Fill findings/metrics.csv (two columns: metric, value). Decimal commas
    such as 25,4 and semicolon separators are accepted.
"""

import argparse
import csv
import json
from pathlib import Path

CHECKS = {
    "dsr": ["dq_negative_duration", "dq_closed_without_completion", "dq_duplicate_request_id",
            "statutory_sla_breach", "internal_sla_breach"],
    "access": ["leaver_active_account", "leaver_login_after_exit", "role_mismatch",
               "unauthorized_bulk_export", "generic_account", "duplicate_active_employee"],
    "telemarketing": ["no_consent", "after_withdrawal", "outside_hours", "no_recording",
                      "rejected_withdrawn_review", "unknown_source", "repeat_after_dnc",
                      "withdrawal_not_synced", "calls_after_dsr_withdrawal"],
    "incidents": ["late_notification", "possible_misclassification"],
    "vendors": ["processor_without_agreement", "unapproved_subprocessor", "overseas_without_basis",
                "assessment_overdue"],
    "ropa": ["missing_lawful_basis", "missing_retention", "high_risk_without_dpia",
             "cross_border_without_basis", "vague_purpose"],
}

METRICS = {
    # metric name: (path in answer key, kind)
    "dsr.statutory_total": (("dsr", "metrics", "statutory_total"), "int"),
    "dsr.statutory_breach_count": (("dsr", "metrics", "statutory_breach_count"), "int"),
    "dsr.statutory_breach_rate_pct": (("dsr", "metrics", "statutory_breach_rate_pct"), "pct"),
    "dsr.branch_channel_breach_rate_pct": (("dsr", "metrics", "branch_channel_breach_rate_pct"), "pct"),
    "dsr.non_branch_breach_rate_pct": (("dsr", "metrics", "non_branch_breach_rate_pct"), "pct"),
    "training.completion_rate_pct": (("training", "metrics", "completion_rate_pct"), "pct"),
    "training.pass_rate_pct": (("training", "metrics", "pass_rate_pct"), "pct"),
    "training.lowest_location": (("training", "lowest_location"), "text"),
    "training.second_lowest_location": (("training", "second_lowest_location"), "text"),
    "training.lowest_item": (("training", "lowest_item"), "text"),
    "telemarketing.total_calls": (("telemarketing", "metrics", "total_calls"), "int"),
    "telemarketing.calls_with_any_flag": (("telemarketing", "metrics", "calls_with_any_flag"), "int"),
    "telemarketing.recorded_pct": (("telemarketing", "metrics", "recorded_pct"), "pct"),
}

CORE_MODULES = ("dsr", "access", "telemarketing")


def read_ids(path):
    """Read the first column of a CSV file and return a set of IDs."""
    text = path.read_text(encoding="utf-8-sig")
    ids = set()
    for index, line in enumerate(text.splitlines()):
        cell = line.replace(";", ",").split(",")[0].strip().strip('"').strip()
        if not cell:
            continue
        if index == 0 and not any(ch.isdigit() for ch in cell):
            continue  # header row
        ids.add(cell.upper())
    return ids


def read_metrics(path):
    values = {}
    text = path.read_text(encoding="utf-8-sig")
    for index, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        delimiter = ";" if ";" in line else ","
        parts = [p.strip().strip('"') for p in line.split(delimiter)]
        if delimiter == "," and len(parts) > 2:
            parts = [parts[0], ",".join(parts[1:])]  # value written with a decimal comma
        if index == 0 and parts[0].lower() == "metric":
            continue
        if len(parts) >= 2 and parts[1]:
            values[parts[0]] = parts[1]
    return values


def dig(data, path):
    for key in path:
        data = data[key]
    return data


def compare_metric(kind, expected, given):
    if kind == "text":
        return str(given).strip().lower() == str(expected).strip().lower()
    cleaned = str(given).replace("%", "").replace(" ", "").replace(",", ".")
    try:
        number = float(cleaned)
    except ValueError:
        return False
    if kind == "int":
        return round(number) == int(expected) and abs(number - round(number)) < 1e-9
    return abs(number - float(expected)) <= 0.1 + 1e-9


def init_templates(findings_dir):
    template_dir = findings_dir / "_templates"
    template_dir.mkdir(parents=True, exist_ok=True)
    for module, checks in CHECKS.items():
        for check in checks:
            (template_dir / f"{module}__{check}.csv").write_text("id\n", encoding="utf-8")
    lines = ["metric,value"] + [f"{name}," for name in METRICS]
    (template_dir / "metrics.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Templates created in {template_dir}")
    print("Copy a template into the findings folder only after you filled it.")


def main():
    parser = argparse.ArgumentParser(description="Validate TABULARIUM findings against the answer key.")
    parser.add_argument("--findings", default="findings", help="folder with your result CSVs")
    parser.add_argument("--key", default="data/_answer_key/answer_key.json", help="answer key path")
    parser.add_argument("--init", action="store_true", help="create blank templates and exit")
    args = parser.parse_args()

    findings_dir = Path(args.findings)
    if args.init:
        init_templates(findings_dir)
        return

    key = json.loads(Path(args.key).read_text(encoding="utf-8"))
    rows = []
    totals = {"expected": 0, "true_pos": 0, "false_pos": 0, "checks": 0}
    core = {"expected": 0, "true_pos": 0, "false_pos": 0, "checks": 0}
    print(f"{'check':<52}{'expected':>9}{'found':>7}{'missed':>8}{'extra':>7}")
    print("-" * 83)
    for module, checks in CHECKS.items():
        for check in checks:
            path = findings_dir / f"{module}__{check}.csv"
            expected = {str(x).upper() for x in key[module].get(check, [])}
            name = f"{module}.{check}"
            if not path.exists():
                # Hide the expected count until the check is submitted, so an early
                # run does not reveal how many cases were planted.
                rows.append((name, None, None, None, None))
                print(f"{name:<52}{'-':>9}{'not submitted':>22}")
                continue
            given = read_ids(path)
            true_pos = len(given & expected)
            missed = len(expected - given)
            extra = len(given - expected)
            rows.append((name, len(expected), true_pos, missed, extra))
            print(f"{name:<52}{len(expected):>9}{true_pos:>7}{missed:>8}{extra:>7}")
            for bucket in (totals, core) if module in CORE_MODULES else (totals,):
                bucket["expected"] += len(expected)
                bucket["true_pos"] += true_pos
                bucket["false_pos"] += extra
                bucket["checks"] += 1

    metric_lines = []
    metrics_path = findings_dir / "metrics.csv"
    if metrics_path.exists():
        given_metrics = read_metrics(metrics_path)
        print("\nMetrics")
        for name, (path, kind) in METRICS.items():
            expected = dig(key, path)
            if name not in given_metrics:
                continue
            ok = compare_metric(kind, expected, given_metrics[name])
            status = "MATCH" if ok else f"DIFFERENT (expected {expected})"
            print(f"  {name:<44} {given_metrics[name]:>10}  {status}")
            metric_lines.append(f"| {name} | {given_metrics[name]} | {'match' if ok else 'different'} |")

    def summary(bucket, label):
        if not bucket["checks"]:
            return f"{label}: no checks submitted yet."
        recall = 100 * bucket["true_pos"] / bucket["expected"] if bucket["expected"] else 0.0
        found_total = bucket["true_pos"] + bucket["false_pos"]
        precision = 100 * bucket["true_pos"] / found_total if found_total else 0.0
        return (f"{label}: detected {bucket['true_pos']} of {bucket['expected']} ground-truth cases "
                f"across {bucket['checks']} checks (recall {recall:.1f}%), "
                f"{bucket['false_pos']} false positives (precision {precision:.1f}%).")

    print()
    lines = [summary(core, "Core tickets T1-T3"), summary(totals, "All submitted checks")]
    for line in lines:
        print(line)

    report = ["# TABULARIUM validation report", "",
              "Ground truth: synthetic answer key produced by `generate_tabularium_data.py`.", ""]
    report += [f"- {line}" for line in lines]
    report += ["", "| check | expected | found | missed | extra |", "|---|---:|---:|---:|---:|"]
    for name, expected, true_pos, missed, extra in rows:
        if true_pos is None:
            report.append(f"| {name} | - | not submitted | | |")
        else:
            report.append(f"| {name} | {expected} | {true_pos} | {missed} | {extra} |")
    if metric_lines:
        report += ["", "| metric | your value | result |", "|---|---:|---|"] + metric_lines
    findings_dir.mkdir(parents=True, exist_ok=True)
    out = findings_dir / "validation_report.md"
    out.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"\nReport written to {out}")


if __name__ == "__main__":
    main()
