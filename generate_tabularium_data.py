#!/usr/bin/env python3
"""
TABULARIUM synthetic data generator (v1.0)

Builds fictional governance datasets for PT Kirana Laju Finance, a fictional
Indonesian multifinance (vehicle financing) company. The datasets feed the
TABULARIUM data protection governance portfolio project.

Design rules
- Standard library only, so it runs on a plain Python 3.11+ install.
- Deterministic: the same seed always produces the same files.
- Every planted issue has a known size. The detection rules are re-run on
  the final data and must reproduce the planted sets exactly, otherwise the
  script stops with an error. This keeps the answer key trustworthy.

Usage (run from the project root folder)
    python generate_tabularium_data.py
    python generate_tabularium_data.py --seed 42 --out data

Do not open data/_answer_key/answer_key.json before you finish your own
analysis. Use validate_findings.py to compare your results with it.
"""

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

GENERATOR_VERSION = "1.0"
DEFAULT_SEED = 42

# Simulation clock
SNAPSHOT_DATE = date(2026, 9, 30)          # access review snapshot date
CUTOFF = datetime(2026, 9, 30, 23, 59)     # end of reporting period
Q3_START = datetime(2026, 7, 1, 0, 0)
SEP_START = datetime(2026, 9, 1, 0, 0)
TRAINING_ASSIGNED = date(2026, 8, 1)
TRAINING_DUE = date(2026, 9, 15)

DT_FMT = "%Y-%m-%d %H:%M"
D_FMT = "%Y-%m-%d"

# Request types and their response deadline.
# STATUTORY: deadline written in UU 27/2022 (Pasal 30, 32, 40, 41).
# INTERNAL: fictional company policy, the law sets no hour count for these.
DSR_TYPES = {
    "ACCESS": ("STATUTORY", 72),
    "RECTIFICATION": ("STATUTORY", 72),
    "CONSENT_WITHDRAWAL": ("STATUTORY", 72),
    "RESTRICTION": ("STATUTORY", 72),
    "ERASURE": ("INTERNAL", 336),
    "OBJECTION_AUTOMATED": ("INTERNAL", 336),
    "PORTABILITY": ("INTERNAL", 336),
}

LOCATIONS = [
    # code, name, city, region, is_head_office
    ("HO", "Kantor Pusat", "Jakarta Selatan", "JABODETABEK", "Y"),
    ("JKS", "Cabang Jakarta Selatan", "Jakarta Selatan", "JABODETABEK", "N"),
    ("JKT", "Cabang Jakarta Timur", "Jakarta Timur", "JABODETABEK", "N"),
    ("JKB", "Cabang Jakarta Barat", "Jakarta Barat", "JABODETABEK", "N"),
    ("JKU", "Cabang Jakarta Utara", "Jakarta Utara", "JABODETABEK", "N"),
    ("BKS", "Cabang Bekasi", "Kota Bekasi", "JABODETABEK", "N"),
    ("CKR", "Cabang Cikarang", "Kabupaten Bekasi", "JABODETABEK", "N"),
    ("DPK", "Cabang Depok", "Kota Depok", "JABODETABEK", "N"),
    ("TGR", "Cabang Tangerang", "Kota Tangerang", "JABODETABEK", "N"),
    ("BGR", "Cabang Bogor", "Kota Bogor", "JABODETABEK", "N"),
    ("KRW", "Cabang Karawang", "Kabupaten Karawang", "JAWA_BARAT", "N"),
    ("BDG", "Cabang Bandung", "Kota Bandung", "JAWA_BARAT", "N"),
]
BRANCH_CODES = [loc[0] for loc in LOCATIONS if loc[4] == "N"]

BRANCH_STAFFING = [
    # job_title, division, min_count, max_count
    ("Branch Manager", "Branch Operations", 1, 1),
    ("Marketing Officer", "Marketing", 6, 10),
    ("Credit Analyst", "Credit", 2, 4),
    ("Surveyor", "Credit", 2, 3),
    ("Collection Desk Officer", "Collection", 2, 3),
    ("Field Collector", "Collection", 3, 5),
    ("Customer Service", "Customer Care", 2, 3),
    ("Branch Admin", "Branch Operations", 2, 3),
]

HO_STAFFING = [
    # job_title, division, count
    ("Compliance Officer", "Compliance & Legal", 4),
    ("Legal Officer", "Compliance & Legal", 5),
    ("DPG Lead", "Compliance & Legal", 1),
    ("DPG Staff", "Compliance & Legal", 2),
    ("Risk Analyst", "Risk Management", 6),
    ("IT Admin", "Information Technology", 5),
    ("Application Support", "Information Technology", 8),
    ("Security Analyst", "Information Technology", 3),
    ("Operations Staff", "Operations", 22),
    ("Collection Analyst", "Collection", 8),
    ("Customer Care Agent", "Customer Care", 36),
    ("Telemarketing Agent", "Marketing", 24),
    ("Telemarketing Supervisor", "Marketing", 2),
    ("HR Staff", "Human Capital", 9),
    ("Finance Staff", "Finance", 14),
    ("Internal Auditor", "Internal Audit", 5),
]

ROLE_MATRIX = [
    # job_title, allowed_role_code, bulk_export_allowed
    ("Branch Manager", "BRANCH_MANAGER", "N"),
    ("Marketing Officer", "MKT_OFFICER", "N"),
    ("Credit Analyst", "CREDIT_ANALYST", "N"),
    ("Surveyor", "SURVEYOR", "N"),
    ("Collection Desk Officer", "COLL_DESK", "N"),
    ("Field Collector", "COLL_FIELD", "N"),
    ("Customer Service", "CS_BRANCH", "N"),
    ("Branch Admin", "BRANCH_ADMIN", "N"),
    ("Compliance Officer", "COMPLIANCE_VIEW", "N"),
    ("Legal Officer", "LEGAL_VIEW", "N"),
    ("DPG Lead", "DPG_ANALYST", "Y"),
    ("DPG Staff", "DPG_ANALYST", "Y"),
    ("Risk Analyst", "RISK_ANALYST", "Y"),
    ("IT Admin", "IT_ADMIN", "Y"),
    ("Application Support", "APP_SUPPORT", "N"),
    ("Security Analyst", "SEC_ANALYST", "N"),
    ("Operations Staff", "OPS_HQ", "N"),
    ("Collection Analyst", "COLL_ANALYST", "Y"),
    ("Customer Care Agent", "CC_AGENT", "N"),
    ("Telemarketing Agent", "TM_AGENT", "N"),
    ("Telemarketing Supervisor", "TM_SUPERVISOR", "N"),
    ("HR Staff", "NO_ACCESS", "N"),
    ("Finance Staff", "FIN_VIEW", "N"),
    ("Internal Auditor", "AUDIT_READONLY", "N"),
]
ROLE_BY_TITLE = {t: r for t, r, _ in ROLE_MATRIX}
EXPORT_BY_ROLE = {r: e for _, r, e in ROLE_MATRIX}

# previous_job_title to current_job_title (roles always differ)
MOVER_PATHS_BRANCH = [
    ("Field Collector", "Collection Desk Officer"),
    ("Marketing Officer", "Credit Analyst"),
    ("Collection Desk Officer", "Customer Service"),
    ("Customer Service", "Branch Admin"),
    ("Surveyor", "Credit Analyst"),
    ("Marketing Officer", "Branch Admin"),
]
MOVER_PATHS_HO = [
    ("Customer Care Agent", "Telemarketing Agent"),
    ("Operations Staff", "Customer Care Agent"),
    ("Telemarketing Agent", "Customer Care Agent"),
    ("Collection Analyst", "Operations Staff"),
]

FIRST_NAMES = [
    "Adi", "Agus", "Aisyah", "Andi", "Anisa", "Arif", "Ayu", "Bagus", "Bayu",
    "Budi", "Cahya", "Citra", "Dewi", "Dian", "Dimas", "Dina", "Eka", "Fajar",
    "Farhan", "Fitri", "Gita", "Hadi", "Hana", "Hendra", "Ika", "Indah",
    "Intan", "Joko", "Kartika", "Kevin", "Lestari", "Lina", "Maya", "Mega",
    "Nanda", "Nadia", "Nur", "Putra", "Putri", "Raka", "Rani", "Reza", "Rina",
    "Rizki", "Sari", "Siti", "Taufik", "Tika", "Wahyu", "Wulan", "Yoga",
    "Yudi", "Yuni", "Zahra",
]
LAST_NAMES = [
    "Pratama", "Saputra", "Wijaya", "Kusuma", "Santoso", "Hidayat", "Nugroho",
    "Permana", "Setiawan", "Rahmawati", "Utami", "Siregar", "Nasution",
    "Hutapea", "Simanjuntak", "Gunawan", "Halim", "Wibowo", "Susanto",
    "Firmansyah", "Ramadhan", "Kurniawan", "Purnama", "Maharani", "Anggraini",
    "Salim", "Hakim", "Fauzi", "Lubis", "Harahap",
]

# Planted issue sizes (the ground truth)
PLANT = {
    "access_leaver_active_account": 19,
    "access_leaver_login_after_exit": 6,      # subset of the 19 above
    "access_role_mismatch": 11,
    "access_unauthorized_bulk_export": 7,
    "access_generic_account": 4,
    "access_duplicate_active_employee": 3,
    "dsr_negative_duration": 4,
    "dsr_closed_without_completion": 5,
    "dsr_duplicate_request_id": 3,
    "dsr_stuck_open": 5,
    "tm_no_consent": 37,
    "tm_after_withdrawal": 18,
    "tm_outside_hours": 29,
    "tm_no_recording": 41,
    "tm_rejected_withdrawn_review": 14,
    "tm_unknown_source": 6,
    "tm_repeat_after_dnc": 9,
    "tm_withdrawal_not_synced": 8,            # customers
    "tm_calls_after_dsr_withdrawal": 5,       # calls to 5 of those 8
}


# ---------------------------------------------------------------- helpers

def fmt_dt(value):
    return value.strftime(DT_FMT) if value else ""


def fmt_d(value):
    return value.strftime(D_FMT) if value else ""


def parse_dt(text):
    return datetime.strptime(text, DT_FMT) if text else None


def parse_d(text):
    return datetime.strptime(text, D_FMT).date() if text else None


def rand_datetime(rng, start, end):
    """Uniform datetime between start and end, rounded to the minute."""
    span = int((end - start).total_seconds() // 60)
    return start + timedelta(minutes=rng.randint(0, span))


def rand_date(rng, start, end):
    return start + timedelta(days=rng.randint(0, (end - start).days))


def with_hour(rng, day, hour_from, hour_to):
    """Random time on a given date between hour_from:00 and hour_to:59."""
    return datetime(day.year, day.month, day.day,
                    rng.randint(hour_from, hour_to), rng.randint(0, 59))


def next_dpg_start(moment):
    """When the data protection team actually starts on a ticket.

    The team works Monday to Friday, 08:00 to 17:00. Tickets that arrive on
    Friday from 15:00 onward are parked until Monday morning.
    """
    weekday = moment.weekday()  # Monday = 0
    if weekday == 4 and moment.hour >= 15:
        target = moment.date() + timedelta(days=3)
        return datetime(target.year, target.month, target.day, 8, 0)
    if weekday >= 5:
        target = moment.date() + timedelta(days=7 - weekday)
        return datetime(target.year, target.month, target.day, 8, 0)
    if moment.hour < 8:
        return datetime(moment.year, moment.month, moment.day, 8, 0)
    if moment.hour >= 17:
        target = moment.date() + timedelta(days=1)
        if target.weekday() >= 5:
            target = target + timedelta(days=7 - target.weekday())
        return datetime(target.year, target.month, target.day, 8, 0)
    return moment


def sept_working_days():
    """Monday to Saturday dates in September 2026."""
    day = SEP_START.date()
    out = []
    while day.month == 9:
        if day.weekday() <= 5:
            out.append(day)
        day += timedelta(days=1)
    return out


def write_csv(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def sha256_of(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        digest.update(handle.read())
    return digest.hexdigest()


# ------------------------------------------------------------ employees

def build_employees(rng):
    used_names = set()

    def new_name():
        while True:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if name not in used_names:
                used_names.add(name)
                return name

    people = []

    def add(title, division, location, status):
        if status == "ACTIVE":
            hire = rand_date(rng, date(2016, 1, 4), date(2026, 6, 30))
            exit_date = None
        else:
            hire = rand_date(rng, date(2015, 1, 5), date(2025, 6, 30))
            exit_date = rand_date(rng, date(2025, 10, 1), date(2026, 9, 28))
        people.append({
            "full_name": new_name(),
            "job_title": title,
            "division": division,
            "branch_code": location,
            "hire_date": hire,
            "employment_status": status,
            "exit_date": exit_date,
            "transfer_date": None,
            "previous_job_title": "",
        })

    for code in BRANCH_CODES:
        for title, division, low, high in BRANCH_STAFFING:
            for _ in range(rng.randint(low, high)):
                add(title, division, code, "ACTIVE")
    for title, division, count in HO_STAFFING:
        for _ in range(count):
            add(title, division, "HO", "ACTIVE")

    # Employees who left during the last 12 months
    leaver_titles = [t for t, _, _, _ in BRANCH_STAFFING] + \
        [t for t, _, _ in HO_STAFFING if t not in ("DPG Lead", "DPG Staff")]
    division_by_title = {t: d for t, d, _, _ in BRANCH_STAFFING}
    division_by_title.update({t: d for t, d, _ in HO_STAFFING})
    branch_titles = {t for t, _, _, _ in BRANCH_STAFFING}
    for _ in range(84):
        title = rng.choice(leaver_titles)
        location = rng.choice(BRANCH_CODES) if title in branch_titles else "HO"
        add(title, division_by_title[title], location, "RESIGNED")

    # Movers: active employees whose job title changed in the last 12 months
    actives = [p for p in people if p["employment_status"] == "ACTIVE"]
    rng.shuffle(actives)
    movers = []
    branch_current = defaultdict(list)
    for prev, cur in MOVER_PATHS_BRANCH:
        branch_current[cur].append(prev)
    ho_current = defaultdict(list)
    for prev, cur in MOVER_PATHS_HO:
        ho_current[cur].append(prev)
    for person in actives:
        if len(movers) >= 27:
            break
        options = ho_current if person["branch_code"] == "HO" else branch_current
        if person["job_title"] in options and person["hire_date"] < date(2025, 6, 1):
            person["previous_job_title"] = rng.choice(options[person["job_title"]])
            person["transfer_date"] = rand_date(rng, date(2025, 10, 1), date(2026, 9, 15))
            movers.append(person)

    people.sort(key=lambda p: (p["hire_date"], p["full_name"]))
    for index, person in enumerate(people, start=1):
        person["employee_id"] = f"E{index:04d}"
    return people


def build_accounts(rng, employees):
    accounts = []
    used_usernames = set()

    def username_for(full_name):
        base = full_name.lower().replace(" ", ".")
        candidate = base
        suffix = 2
        while candidate in used_usernames:
            candidate = f"{base}{suffix}"
            suffix += 1
        used_usernames.add(candidate)
        return candidate

    for emp in employees:
        role = ROLE_BY_TITLE[emp["job_title"]]
        if role == "NO_ACCESS":
            continue
        created = datetime.combine(emp["hire_date"], datetime.min.time()) + \
            timedelta(days=rng.randint(0, 5), hours=rng.randint(8, 16))
        if emp["employment_status"] == "ACTIVE":
            status = "ACTIVE"
            last_login = rand_datetime(rng, datetime(2026, 9, 1, 7, 0), datetime(2026, 9, 30, 18, 0))
        else:
            status = "DISABLED"
            exit_dt = datetime.combine(emp["exit_date"], datetime.min.time())
            last_login = rand_datetime(rng, exit_dt - timedelta(days=20), exit_dt - timedelta(hours=6))
        export = "N"
        if EXPORT_BY_ROLE[role] == "Y" and rng.random() < 0.8:
            export = "Y"
        accounts.append({
            "username": username_for(emp["full_name"]),
            "employee_id": emp["employee_id"],
            "role_code": role,
            "account_status": status,
            "created_at": created,
            "last_login_at": last_login,
            "bulk_export_enabled": export,
        })

    by_emp = {a["employee_id"]: a for a in accounts}
    emp_by_id = {e["employee_id"]: e for e in employees}
    planted = defaultdict(set)

    # A1 and A2: leavers whose account is still ACTIVE
    leaver_accounts = [a for a in accounts
                       if emp_by_id[a["employee_id"]]["employment_status"] == "RESIGNED"]
    rng.shuffle(leaver_accounts)
    chosen = leaver_accounts[:PLANT["access_leaver_active_account"]]
    for index, acc in enumerate(chosen):
        acc["account_status"] = "ACTIVE"
        planted["leaver_active_account"].add(id(acc))
        if index < PLANT["access_leaver_login_after_exit"]:
            exit_date = emp_by_id[acc["employee_id"]]["exit_date"]
            start = datetime.combine(exit_date + timedelta(days=1), datetime.min.time())
            start = max(start, datetime(2025, 10, 2))
            acc["last_login_at"] = rand_datetime(
                rng, start + timedelta(hours=8), datetime(2026, 9, 30, 20, 0))
            planted["leaver_login_after_exit"].add(id(acc))

    # A3: movers who kept their old role
    movers = [e for e in employees if e["employment_status"] == "ACTIVE" and e["previous_job_title"]]
    rng.shuffle(movers)
    stale = movers[:PLANT["access_role_mismatch"]]
    for emp in stale:
        acc = by_emp[emp["employee_id"]]
        acc["role_code"] = ROLE_BY_TITLE[emp["previous_job_title"]]
        acc["bulk_export_enabled"] = "N"
        planted["role_mismatch"].add(id(acc))
    stale_ids = {e["employee_id"] for e in stale}

    # Pool of clean active accounts for the remaining plants
    clean = [a for a in accounts
             if a["account_status"] == "ACTIVE"
             and emp_by_id[a["employee_id"]]["employment_status"] == "ACTIVE"
             and a["employee_id"] not in stale_ids
             and not emp_by_id[a["employee_id"]]["previous_job_title"]]
    rng.shuffle(clean)

    # A4: export enabled for roles that are not allowed to export
    no_export_roles = [a for a in clean if EXPORT_BY_ROLE[a["role_code"]] == "N"]
    for acc in no_export_roles[:PLANT["access_unauthorized_bulk_export"]]:
        acc["bulk_export_enabled"] = "Y"
        planted["unauthorized_bulk_export"].add(id(acc))
    used = {id(a) for a in no_export_roles[:PLANT["access_unauthorized_bulk_export"]]}

    # A6: employees with a second active account
    dup_pool = [a for a in clean if id(a) not in used]
    for acc in dup_pool[:PLANT["access_duplicate_active_employee"]]:
        twin = dict(acc)
        twin["username"] = username_for(emp_by_id[acc["employee_id"]]["full_name"])
        twin["created_at"] = acc["created_at"] + timedelta(days=rng.randint(200, 900))
        twin["bulk_export_enabled"] = "N"
        twin["last_login_at"] = rand_datetime(rng, datetime(2026, 6, 1, 8, 0), datetime(2026, 9, 29, 17, 0))
        accounts.append(twin)
        planted["duplicate_active_employee_ids"].add(acc["employee_id"])

    # A5: generic or shared accounts with no owner
    generic = [
        ("admin.cabang.bks", "BRANCH_ADMIN"),
        ("temp.audit2025", "AUDIT_READONLY"),
        ("cs.krw.shared", "CS_BRANCH"),
        ("training01", "MKT_OFFICER"),
    ]
    for name, role in generic:
        used_usernames.add(name)
        acc = {
            "username": name,
            "employee_id": "",
            "role_code": role,
            "account_status": "ACTIVE",
            "created_at": rand_datetime(rng, datetime(2023, 1, 9, 9, 0), datetime(2025, 12, 1, 16, 0)),
            "last_login_at": rand_datetime(rng, datetime(2026, 8, 1, 8, 0), datetime(2026, 9, 30, 17, 0)),
            "bulk_export_enabled": "N",
        }
        accounts.append(acc)
        planted["generic_account"].add(id(acc))

    # Disabled leftovers keep the file realistic (not findings)
    for emp in rng.sample([e for e in employees if e["employment_status"] == "ACTIVE"
                           and ROLE_BY_TITLE[e["job_title"]] != "NO_ACCESS"], 6):
        accounts.append({
            "username": username_for(emp["full_name"]),
            "employee_id": emp["employee_id"],
            "role_code": ROLE_BY_TITLE[emp["job_title"]],
            "account_status": "DISABLED",
            "created_at": datetime.combine(emp["hire_date"], datetime.min.time()) + timedelta(days=1, hours=9),
            "last_login_at": datetime.combine(emp["hire_date"], datetime.min.time()) + timedelta(days=30, hours=10),
            "bulk_export_enabled": "N",
        })

    accounts.sort(key=lambda a: (a["created_at"], a["username"]))
    for index, acc in enumerate(accounts, start=1):
        acc["user_id"] = f"U{index:05d}"

    planted_ids = {
        "leaver_active_account": sorted(a["user_id"] for a in accounts if id(a) in planted["leaver_active_account"]),
        "leaver_login_after_exit": sorted(a["user_id"] for a in accounts if id(a) in planted["leaver_login_after_exit"]),
        "role_mismatch": sorted(a["user_id"] for a in accounts if id(a) in planted["role_mismatch"]),
        "unauthorized_bulk_export": sorted(a["user_id"] for a in accounts if id(a) in planted["unauthorized_bulk_export"]),
        "generic_account": sorted(a["user_id"] for a in accounts if id(a) in planted["generic_account"]),
        "duplicate_active_employee": sorted(planted["duplicate_active_employee_ids"]),
    }
    return accounts, planted_ids


# ------------------------------------------------------------ customers

def build_customers(rng):
    statuses = (["ACTIVE_CONTRACT"] * 60 + ["CLOSED_CONTRACT"] * 25 +
                ["REJECTED_APPLICATION"] * 10 + ["WITHDRAWN_APPLICATION"] * 5)
    branch_weights = {"JKS": 11, "JKT": 10, "JKB": 9, "JKU": 7, "BKS": 12, "CKR": 9,
                      "DPK": 8, "TGR": 9, "BGR": 7, "KRW": 8, "BDG": 10}
    branches = list(branch_weights)
    weights = [branch_weights[b] for b in branches]
    customers = []
    consents = []
    for index in range(1, 9001):
        status = rng.choice(statuses)
        if status == "ACTIVE_CONTRACT":
            status_date = rand_date(rng, date(2022, 1, 3), date(2026, 9, 15))
        elif status == "CLOSED_CONTRACT":
            status_date = rand_date(rng, date(2023, 1, 2), date(2026, 9, 20))
        else:
            status_date = rand_date(rng, date(2025, 10, 1), date(2026, 9, 20))
        product = rng.choices(["MOBIL_BARU", "MOBIL_BEKAS", "MULTIGUNA_BPKB"], [45, 35, 20])[0]
        phone = f"08{rng.randint(11, 99)}****{rng.randint(1000, 9999)}"
        cid = f"C{index:06d}"
        customers.append({
            "customer_id": cid,
            "relationship_status": status,
            "status_date": status_date,
            "home_branch_code": rng.choices(branches, weights)[0],
            "product": product,
            "phone_masked": phone,
        })
        consent_rate = {"ACTIVE_CONTRACT": 0.55, "CLOSED_CONTRACT": 0.45,
                        "REJECTED_APPLICATION": 0.25, "WITHDRAWN_APPLICATION": 0.30}[status]
        marketing = "Y" if rng.random() < consent_rate else "N"
        third_party = "Y" if (marketing == "Y" and rng.random() < 0.4) or \
            (marketing == "N" and rng.random() < 0.08) else "N"
        recorded = datetime.combine(status_date, datetime.min.time()) + \
            timedelta(hours=rng.randint(8, 16), minutes=rng.randint(0, 59))
        if status == "CLOSED_CONTRACT":
            recorded = recorded - timedelta(days=rng.randint(400, 1400))
        consents.append({
            "customer_id": cid,
            "marketing_consent": marketing,
            "consent_channel": rng.choices(["APP", "FORM_CABANG", "CALL_RECORDED"], [50, 35, 15])[0],
            "consent_recorded_at": recorded,
            "consent_withdrawn_at": None,
            "third_party_sharing_consent": third_party,
        })
    return customers, consents


# ---------------------------------------------------------- DSR requests

def build_dsr(rng, customers, consents):
    consent_by = {c["customer_id"]: c for c in consents}
    type_weights = {"RECTIFICATION": 35, "CONSENT_WITHDRAWAL": 25, "ACCESS": 18,
                    "ERASURE": 10, "RESTRICTION": 5, "OBJECTION_AUTOMATED": 4, "PORTABILITY": 3}
    types = list(type_weights)
    weights = [type_weights[t] for t in types]
    slow_branches = {"BKS": 1.6, "KRW": 1.7, "BDG": 1.3}
    processing = {
        "ACCESS": (6, 66, 26), "RECTIFICATION": (3, 60, 18),
        "CONSENT_WITHDRAWAL": (2, 50, 12), "RESTRICTION": (6, 66, 28),
        "ERASURE": (40, 430, 130), "OBJECTION_AUTOMATED": (24, 300, 90),
        "PORTABILITY": (24, 380, 110),
    }
    consent_yes = [c["customer_id"] for c in consents if c["marketing_consent"] == "Y"]
    all_ids = [c["customer_id"] for c in customers]
    status_by = {c["customer_id"]: c["relationship_status"] for c in customers}
    used_withdrawal_customers = set()
    rows = []
    for _ in range(636):
        req_type = rng.choices(types, weights)[0]
        channel = rng.choices(["APP", "CALL_CENTER", "BRANCH", "EMAIL"], [35, 25, 28, 12])[0]
        if req_type == "CONSENT_WITHDRAWAL":
            while True:
                cid = rng.choice(consent_yes)
                if cid not in used_withdrawal_customers:
                    used_withdrawal_customers.add(cid)
                    break
        else:
            cid = rng.choice(all_ids)
        # Arrival time depends on the channel opening hours
        while True:
            day = rand_date(rng, Q3_START.date(), CUTOFF.date())
            weekday = day.weekday()
            if channel == "BRANCH":
                if weekday == 6:
                    continue
                received = with_hour(rng, day, 8, 11 if weekday == 5 else 15)
            elif channel == "CALL_CENTER":
                if weekday == 6:
                    continue
                received = with_hour(rng, day, 7, 20)
            else:
                received = with_hour(rng, day, 0, 23) if rng.random() < 0.3 else with_hour(rng, day, 8, 21)
            break
        branch = ""
        if channel == "BRANCH":
            branch = rng.choice(BRANCH_CODES)
            factor = slow_branches.get(branch, 1.0)
            bucket = rng.random()
            if bucket < 0.30 / factor:
                delay = rng.uniform(1, 6)
            elif bucket < 0.65:
                delay = rng.uniform(18, 30)
            else:
                delay = rng.uniform(40, 100) * min(factor, 1.3)
            forwarded = received + timedelta(hours=delay)
        else:
            forwarded = received + timedelta(minutes=rng.randint(2, 40))
        start = next_dpg_start(forwarded)
        identity_ok = rng.random() >= 0.04
        if identity_ok:
            low, high, mode = processing[req_type]
            completed = start + timedelta(hours=rng.triangular(low, high, mode))
            status = "CLOSED"
        else:
            completed = start + timedelta(hours=rng.triangular(1, 20, 6))
            status = "REJECTED"
        if completed > CUTOFF:
            completed = None
            status = "OPEN"
        resolution = ""
        if status == "REJECTED":
            resolution = "REJECTED_ID_NOT_VERIFIED"
        elif status == "CLOSED":
            resolution = {
                "ACCESS": "DATA_COPY_SENT",
                "RECTIFICATION": "DATA_UPDATED",
                "CONSENT_WITHDRAWAL": "CONSENT_WITHDRAWN",
                "RESTRICTION": "PROCESSING_RESTRICTED",
                "OBJECTION_AUTOMATED": "HUMAN_REVIEW_DONE",
                "PORTABILITY": "EXPORT_FILE_SENT",
            }.get(req_type, "")
            if req_type == "ERASURE":
                if status_by[cid] in ("ACTIVE_CONTRACT", "CLOSED_CONTRACT"):
                    resolution = "RETAINED_LEGAL_OBLIGATION"
                else:
                    resolution = "ERASED"
        rows.append({
            "received_at": received,
            "channel": channel,
            "branch_code": branch,
            "customer_id": cid,
            "request_type": req_type,
            "identity_verified": "Y" if identity_ok else "N",
            "forwarded_to_dpg_at": forwarded,
            "completed_at": completed,
            "status": status,
            "intake_unit": "BRANCH_OPS" if channel == "BRANCH" else "CUSTOMER_CARE",
            "resolution_code": resolution,
        })

    rows.sort(key=lambda r: (r["received_at"], r["customer_id"]))
    for index, row in enumerate(rows, start=1):
        row["request_id"] = f"DSR-2026-{index:04d}"

    planted = {}
    # Five old requests that got stuck (still open at the cutoff)
    candidates = [r for r in rows if r["status"] == "CLOSED" and r["channel"] != "BRANCH"
                  and r["request_type"] in ("ACCESS", "RECTIFICATION", "RESTRICTION")
                  and r["received_at"] < datetime(2026, 8, 31)]
    rng.shuffle(candidates)
    for row in candidates[:PLANT["dsr_stuck_open"]]:
        row["status"] = "OPEN"
        row["completed_at"] = None
        row["resolution_code"] = ""
    planted["stuck_open"] = sorted(r["request_id"] for r in candidates[:PLANT["dsr_stuck_open"]])
    stuck = set(planted["stuck_open"])

    # Data quality errors, never on consent withdrawals
    pool = [r for r in rows if r["status"] == "CLOSED" and r["request_id"] not in stuck
            and r["request_type"] != "CONSENT_WITHDRAWAL"]
    rng.shuffle(pool)
    negative = pool[:PLANT["dsr_negative_duration"]]
    for row in negative:
        # Typing error: completion date entered one month too early
        row["completed_at"] = row["received_at"] - timedelta(days=rng.randint(26, 31), hours=rng.randint(1, 5))
    planted["negative_duration"] = sorted(r["request_id"] for r in negative)
    blank = pool[PLANT["dsr_negative_duration"]:PLANT["dsr_negative_duration"] + PLANT["dsr_closed_without_completion"]]
    for row in blank:
        row["completed_at"] = None
    planted["closed_without_completion"] = sorted(r["request_id"] for r in blank)

    # Exact duplicate rows appended by a repeated import batch
    taken = set(planted["negative_duration"]) | set(planted["closed_without_completion"]) | stuck
    dup_pool = [r for r in rows if r["request_id"] not in taken and r["request_type"] != "CONSENT_WITHDRAWAL"]
    dups = rng.sample(dup_pool, PLANT["dsr_duplicate_request_id"])
    planted["duplicate_request_id"] = sorted(r["request_id"] for r in dups)
    duplicates = [dict(r) for r in sorted(dups, key=lambda r: r["request_id"])]
    return rows, duplicates, planted


def sync_consent_withdrawals(rng, dsr_rows, consents, customers):
    """Copy completed consent withdrawals from the DSR log into the consent
    register, except for a planted group that was never synced."""
    consent_by = {c["customer_id"]: c for c in consents}
    status_by = {c["customer_id"]: c["relationship_status"] for c in customers}
    closed = [r for r in dsr_rows if r["request_type"] == "CONSENT_WITHDRAWAL"
              and r["status"] == "CLOSED" and r["completed_at"]]
    eligible = [r for r in closed
                if r["completed_at"] <= r["received_at"] + timedelta(hours=72)
                and datetime(2026, 7, 15) <= r["completed_at"] <= datetime(2026, 9, 18)
                and status_by[r["customer_id"]] in ("ACTIVE_CONTRACT", "CLOSED_CONTRACT")]
    rng.shuffle(eligible)
    not_synced = eligible[:PLANT["tm_withdrawal_not_synced"]]
    not_synced_ids = {r["request_id"] for r in not_synced}
    for row in closed:
        if row["request_id"] in not_synced_ids:
            continue
        consent_by[row["customer_id"]]["consent_withdrawn_at"] = \
            row["completed_at"] + timedelta(minutes=rng.randint(1, 90))
    return not_synced


# --------------------------------------------------------- telemarketing

def build_calls(rng, customers, consents, dsr_rows, not_synced_rows):
    cust_by = {c["customer_id"]: c for c in customers}
    consent_by = {c["customer_id"]: c for c in consents}
    days = sept_working_days()
    campaigns = ["DANA_TUNAI_BPKB", "TOPUP_REFINANCING", "ASURANSI_CROSS_SELL"]
    campaign_w = [45, 35, 20]
    inhouse_agents = [f"TM-IN-{i:02d}" for i in range(1, 25)]
    vendor_agents = [f"TM-V01-{i:03d}" for i in range(1, 41)]

    dsr_customers = {r["customer_id"] for r in dsr_rows
                     if r["request_type"] in ("CONSENT_WITHDRAWAL", "ERASURE", "RESTRICTION")}
    not_synced_customers = {r["customer_id"] for r in not_synced_rows}

    # Consent withdrawals done in the app settings (outside the DSR log)
    app_withdraw_pool = [c for c in consents if c["marketing_consent"] == "Y"
                         and c["consent_withdrawn_at"] is None
                         and c["customer_id"] not in dsr_customers
                         and cust_by[c["customer_id"]]["relationship_status"] in ("ACTIVE_CONTRACT", "CLOSED_CONTRACT")]
    rng.shuffle(app_withdraw_pool)
    for consent in app_withdraw_pool[:180]:
        consent["consent_withdrawn_at"] = rand_datetime(rng, datetime(2026, 1, 5, 7, 0), datetime(2026, 8, 31, 22, 0))
    app_withdrawn = app_withdraw_pool[:180]

    eligible = [c["customer_id"] for c in consents
                if c["marketing_consent"] == "Y" and c["consent_withdrawn_at"] is None
                and cust_by[c["customer_id"]]["relationship_status"] in ("ACTIVE_CONTRACT", "CLOSED_CONTRACT")
                and c["customer_id"] not in dsr_customers
                and c["customer_id"] not in not_synced_customers]
    rng.shuffle(eligible)

    def make_call(cid, start, operator=None, recorded="Y", outcome=None):
        if operator is None:
            operator = "VENDOR_TM01" if rng.random() < 0.45 else "INHOUSE"
        agent = rng.choice(vendor_agents if operator == "VENDOR_TM01" else inhouse_agents)
        if outcome is None:
            outcome = rng.choices(
                ["TERTARIK", "TIDAK_TERTARIK", "TIDAK_DIANGKAT", "MINTA_DIHUBUNGI_LAGI", "MINTA_TIDAK_DIHUBUNGI"],
                [12, 38, 35, 10, 5])[0]
        duration = 0 if outcome == "TIDAK_DIANGKAT" else rng.randint(25, 540)
        return {
            "customer_id": cid,
            "call_start": start,
            "duration_sec": duration,
            "campaign": rng.choices(campaigns, campaign_w)[0],
            "agent_id": agent,
            "channel_operator": operator,
            "recording_available": recorded,
            "call_outcome": outcome,
        }

    def office_time(day):
        return with_hour(rng, day, 8, 17)

    calls = []
    # Base calls: one to three calls for 2,500 consenting customers
    base_customers = eligible[:2500]
    reserve = eligible[2500:]
    for cid in base_customers:
        for _ in range(rng.choices([1, 2, 3], [55, 33, 12])[0]):
            calls.append(make_call(cid, office_time(rng.choice(days))))
    # A "do not call" answer can only be the final call to that customer
    by_customer = defaultdict(list)
    for call in calls:
        by_customer[call["customer_id"]].append(call)
    for cid, items in by_customer.items():
        items.sort(key=lambda c: c["call_start"])
        for call in items[:-1]:
            if call["call_outcome"] == "MINTA_TIDAK_DIHUBUNGI":
                call["call_outcome"] = "TIDAK_TERTARIK"
    dnc_customers = {cid for cid, items in by_customer.items()
                     if items[-1]["call_outcome"] == "MINTA_TIDAK_DIHUBUNGI"}

    planted = defaultdict(list)

    def plant(key, call):
        call["_plant"] = key
        calls.append(call)
        planted[key].append(call)

    # T1 no consent (customers with an active or closed contract)
    no_consent_pool = [c["customer_id"] for c in consents if c["marketing_consent"] == "N"
                       and cust_by[c["customer_id"]]["relationship_status"] in ("ACTIVE_CONTRACT", "CLOSED_CONTRACT")
                       and c["customer_id"] not in dsr_customers]
    rng.shuffle(no_consent_pool)
    for cid in no_consent_pool[:PLANT["tm_no_consent"]]:
        plant("no_consent", make_call(cid, office_time(rng.choice(days)),
                                      outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT", "TERTARIK"])))

    # T2 called after consent was withdrawn in the app
    for consent in app_withdrawn[:PLANT["tm_after_withdrawal"]]:
        plant("after_withdrawal", make_call(consent["customer_id"], office_time(rng.choice(days)),
                                            outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT"])))

    # T3 outside the permitted hours: Sunday, before 08:00, from 18:00
    fresh = [cid for cid in reserve]
    rng.shuffle(fresh)
    sundays = [d for d in (SEP_START.date() + timedelta(days=i) for i in range(30)) if d.weekday() == 6]
    weekdays_only = [d for d in days if d.weekday() <= 4]
    for i in range(PLANT["tm_outside_hours"]):
        cid = fresh.pop()
        if i < 9:
            start = with_hour(rng, rng.choice(sundays), 9, 16)
        elif i < 15:
            start = with_hour(rng, rng.choice(weekdays_only), 7, 7)
        else:
            start = with_hour(rng, rng.choice(weekdays_only), 18, 20)
        plant("outside_hours", make_call(cid, start, outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT", "TERTARIK"])))

    # T4 no recording, mostly from the outsourced vendor
    for i in range(PLANT["tm_no_recording"]):
        cid = fresh.pop()
        operator = "VENDOR_TM01" if i < 35 else "INHOUSE"
        plant("no_recording", make_call(cid, office_time(rng.choice(days)), operator=operator, recorded="N",
                                        outcome=rng.choice(["TIDAK_TERTARIK", "TERTARIK", "MINTA_DIHUBUNGI_LAGI"])))

    # T5 rejected or withdrawn applicants (they gave marketing consent)
    review_pool = [c["customer_id"] for c in consents if c["marketing_consent"] == "Y"
                   and c["consent_withdrawn_at"] is None
                   and cust_by[c["customer_id"]]["relationship_status"] in ("REJECTED_APPLICATION", "WITHDRAWN_APPLICATION")
                   and c["customer_id"] not in dsr_customers]
    rng.shuffle(review_pool)
    for cid in review_pool[:PLANT["tm_rejected_withdrawn_review"]]:
        plant("rejected_withdrawn_review", make_call(cid, office_time(rng.choice(days)),
                                                     outcome=rng.choice(["TIDAK_TERTARIK", "TERTARIK"])))

    # T6 numbers that are not in the customer master (external list)
    for i in range(PLANT["tm_unknown_source"]):
        cid = f"EXT-{rng.randint(10000, 99999)}"
        plant("unknown_source", make_call(cid, office_time(rng.choice(days)), operator="VENDOR_TM01",
                                          outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT"])))

    # T7 called again after saying "do not call me"
    dnc_list = sorted(dnc_customers)
    rng.shuffle(dnc_list)
    count = 0
    for cid in dnc_list:
        last = by_customer[cid][-1]["call_start"]
        later_days = [d for d in days if d > last.date() + timedelta(days=1)]
        if not later_days:
            continue
        plant("repeat_after_dnc", make_call(cid, office_time(rng.choice(later_days)),
                                            outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT"])))
        count += 1
        if count == PLANT["tm_repeat_after_dnc"]:
            break
    if count != PLANT["tm_repeat_after_dnc"]:
        raise RuntimeError("Not enough do-not-call customers to plant repeat calls")

    # T9 calls after a consent withdrawal finished in the DSR log but never synced
    for row in not_synced_rows[:PLANT["tm_calls_after_dsr_withdrawal"]]:
        later_days = [d for d in days if d > row["completed_at"].date() + timedelta(days=1)]
        plant("calls_after_dsr_withdrawal", make_call(row["customer_id"], office_time(rng.choice(later_days)),
                                                      outcome=rng.choice(["TIDAK_TERTARIK", "TIDAK_DIANGKAT"])))

    calls.sort(key=lambda c: (c["call_start"], c["customer_id"]))
    for index, call in enumerate(calls, start=1):
        call["call_id"] = f"CALL-2609-{index:05d}"
    planted_ids = {key: sorted(c["call_id"] for c in items) for key, items in planted.items()}
    planted_ids["withdrawal_not_synced"] = sorted(r["customer_id"] for r in not_synced_rows)
    return calls, planted_ids


# ------------------------------------------------------------- training

def build_training(rng, employees):
    item_rates = {"q01": 0.93, "q02": 0.90, "q03": 0.88, "q04": 0.55, "q05": 0.86,
                  "q06": 0.84, "q07": 0.38, "q08": 0.90, "q09": 0.80, "q10": 0.87}
    completion_target = {"BKS": 0.50, "KRW": 0.47}
    assigned = [e for e in employees if e["employment_status"] == "ACTIVE"
                and e["hire_date"] < TRAINING_ASSIGNED]
    by_location = defaultdict(list)
    for emp in assigned:
        by_location[emp["branch_code"]].append(emp)
    rows = []
    for location in sorted(by_location):
        people = sorted(by_location[location], key=lambda e: e["employee_id"])
        rate = completion_target.get(location, rng.uniform(0.86, 0.97))
        n_done = round(rate * len(people))
        done_ids = {e["employee_id"] for e in rng.sample(people, n_done)}
        for emp in people:
            row = {
                "employee_id": emp["employee_id"],
                "branch_code": emp["branch_code"],
                "division": emp["division"],
                "job_title": emp["job_title"],
                "module_code": "PDP-101-2026",
                "assigned_date": TRAINING_ASSIGNED,
                "due_date": TRAINING_DUE,
                "completed_at": None,
                "score": "",
            }
            for item in item_rates:
                row[item] = ""
            if emp["employee_id"] in done_ids:
                on_time = rng.random() < 0.85
                if on_time:
                    finished = with_hour(rng, rand_date(rng, date(2026, 8, 3), TRAINING_DUE), 7, 21)
                else:
                    finished = with_hour(rng, rand_date(rng, date(2026, 9, 16), date(2026, 9, 30)), 7, 21)
                row["completed_at"] = finished
                total = 0
                for item, chance in item_rates.items():
                    value = 1 if rng.random() < chance else 0
                    row[item] = value
                    total += value
                row["score"] = total * 10
            rows.append(row)
    rows.sort(key=lambda r: r["employee_id"])
    return rows


# ------------------------------------------------------------- incidents

def build_incidents(rng):
    plan = (["MISDIRECTED_EMAIL"] * 8 + ["MISDIRECTED_CHAT"] * 7 + ["LOST_DOCUMENT"] * 6 +
            ["UNAUTHORIZED_ACCESS"] * 4 + ["PHISHING"] * 4 + ["VENDOR_BREACH"] * 3 +
            ["LOST_DEVICE"] * 2 + ["RANSOMWARE"] * 1)
    rng.shuffle(plan)
    vendor_for = {"VENDOR_BREACH": ["VND01", "VND02", "VND18"], "RANSOMWARE": ["VND07"]}
    root_causes = {
        "MISDIRECTED_EMAIL": "Salah pilih alamat email pada kolom penerima",
        "MISDIRECTED_CHAT": "Dokumen dikirim lewat aplikasi chat ke nomor yang salah",
        "LOST_DOCUMENT": "Berkas fisik dibawa keluar kantor dan hilang",
        "UNAUTHORIZED_ACCESS": "Akun dipakai di luar kewenangan jabatan",
        "PHISHING": "Pegawai memasukkan kata sandi di situs palsu",
        "VENDOR_BREACH": "Kontrol akses di pihak vendor lemah",
        "LOST_DEVICE": "Laptop kantor hilang di perjalanan",
        "RANSOMWARE": "Server vendor terenkripsi ransomware, data tidak bisa diakses",
    }
    rows = []
    for incident_type in plan:
        detected = with_hour(rng, rand_date(rng, date(2025, 10, 1), date(2026, 9, 25)), 7, 20)
        source = "VENDOR" if incident_type in vendor_for else "INTERNAL"
        vendor = rng.choice(vendor_for[incident_type]) if source == "VENDOR" else ""
        if incident_type == "VENDOR_BREACH":
            records, category = rng.randint(1200, 8000), "SPESIFIK"
        elif incident_type == "UNAUTHORIZED_ACCESS":
            records, category = rng.randint(40, 380), "SPESIFIK"
        elif incident_type == "RANSOMWARE":
            records, category = 0, "UMUM"
        elif incident_type == "PHISHING":
            records, category = rng.randint(1, 12), "UMUM"
        elif incident_type == "LOST_DEVICE":
            records, category = rng.randint(0, 25), "UMUM"
        elif incident_type == "LOST_DOCUMENT":
            records, category = rng.randint(1, 30), rng.choice(["SPESIFIK", "SPESIFIK", "UMUM"])
        else:
            records, category = rng.randint(1, 6), rng.choice(["SPESIFIK", "SPESIFIK", "UMUM"])
        notifiable = "Y" if (category == "SPESIFIK" or records >= 100) else "N"
        reported = detected + timedelta(minutes=rng.randint(30, 1200))
        subjects = authority = None
        if notifiable == "Y":
            subjects = detected + timedelta(hours=rng.uniform(10, 66))
            authority = detected + timedelta(hours=rng.uniform(12, 68))
        rows.append({
            "detected_at": detected,
            "reported_to_dpg_at": reported,
            "incident_type": incident_type,
            "source": source,
            "vendor_id": vendor,
            "branch_code": "HO" if source == "VENDOR" else rng.choice(BRANCH_CODES + ["HO"]),
            "records_affected": records,
            "data_category": category,
            "assessed_notifiable": notifiable,
            "subjects_notified_at": subjects,
            "authority_notified_at": authority,
            "root_cause": root_causes[incident_type],
            "status": "CLOSED" if detected < datetime(2026, 9, 1) else rng.choice(["CLOSED", "OPEN"]),
        })
    rows.sort(key=lambda r: r["detected_at"])
    for index, row in enumerate(rows, start=1):
        row["incident_id"] = f"INC-{row['detected_at'].year}-{index:03d}"

    planted = {"late_notification": [], "possible_misclassification": []}
    notifiable_rows = [r for r in rows if r["assessed_notifiable"] == "Y" and r["records_affected"] > 0]
    rng.shuffle(notifiable_rows)
    late = notifiable_rows[:3]
    late[0]["subjects_notified_at"] = late[0]["detected_at"] + timedelta(hours=96)
    late[0]["reported_to_dpg_at"] = late[0]["detected_at"] + timedelta(hours=61)
    late[1]["authority_notified_at"] = late[1]["detected_at"] + timedelta(hours=130)
    late[2]["authority_notified_at"] = None
    planted["late_notification"] = sorted(r["incident_id"] for r in late)

    # Two incidents rated "not notifiable" although the internal matrix says otherwise
    lost_docs = [r for r in rows if r["incident_type"] == "LOST_DOCUMENT" and r not in late]
    lost_docs[0].update({"data_category": "SPESIFIK", "records_affected": 35,
                         "assessed_notifiable": "N", "subjects_notified_at": None, "authority_notified_at": None})
    vendor_breach = [r for r in rows if r["incident_type"] == "VENDOR_BREACH" and r not in late][0]
    vendor_breach.update({"data_category": "UMUM", "records_affected": 640,
                          "assessed_notifiable": "N", "subjects_notified_at": None, "authority_notified_at": None})
    planted["possible_misclassification"] = sorted([lost_docs[0]["incident_id"], vendor_breach["incident_id"]])
    return rows, planted


# ------------------------------------------------- vendors and RoPA (fixed)

VENDORS = [
    # id, name, service_category, processing_role, personal_data_shared, data_category_shared,
    # written_agreement_pdp_clause, uses_subprocessor, subprocessor_approved, data_location,
    # transfer_basis_recorded, last_assessment_date
    ("VND01", "Agen Penagihan Rekanan 01", "COLLECTION_AGENCY", "PROCESSOR", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2025-06-12"),
    ("VND02", "Agen Penagihan Rekanan 02", "COLLECTION_AGENCY", "PROCESSOR", "Y", "SPESIFIK", "Y", "Y", "N", "INDONESIA", "", "2026-02-18"),
    ("VND03", "Telemarketing Rekanan 01", "TELEMARKETING", "PROCESSOR", "Y", "UMUM", "Y", "Y", "N", "INDONESIA", "", "2026-03-04"),
    ("VND04", "Asuransi Umum Rekanan 01", "INSURANCE_PARTNER", "INDEPENDENT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-01-20"),
    ("VND05", "Asuransi Jiwa Rekanan 01", "INSURANCE_PARTNER", "INDEPENDENT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-04-07"),
    ("VND06", "Gudang Arsip Rekanan 01", "ARCHIVE_STORAGE", "PROCESSOR", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2025-03-27"),
    ("VND07", "Cloud Hosting Rekanan 01", "CLOUD_HOSTING", "PROCESSOR", "Y", "SPESIFIK", "Y", "Y", "Y", "INDONESIA", "", "2026-05-15"),
    ("VND08", "Keamanan Email Rekanan 01", "EMAIL_SECURITY_SAAS", "PROCESSOR", "Y", "UMUM", "Y", "N", "", "OVERSEAS", "N", "2026-02-02"),
    ("VND09", "SMS Gateway Rekanan 01", "SMS_GATEWAY", "PROCESSOR", "Y", "UMUM", "Y", "N", "", "INDONESIA", "", "2026-06-10"),
    ("VND10", "Kurir Rekanan 01", "COURIER", "PROCESSOR", "Y", "UMUM", "N", "N", "", "INDONESIA", "", "2026-01-08"),
    ("VND11", "Kantor Notaris Rekanan 01", "NOTARY", "INDEPENDENT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-03-19"),
    ("VND12", "Pengembang TI Rekanan 01", "IT_DEVELOPMENT", "PROCESSOR", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-07-01"),
    ("VND13", "Taksir Kendaraan Rekanan 01", "VEHICLE_APPRAISAL", "PROCESSOR", "Y", "UMUM", "Y", "N", "", "INDONESIA", "", "2025-08-14"),
    ("VND14", "Percetakan Rekanan 01", "PRINTING", "PROCESSOR", "Y", "SPESIFIK", "N", "N", "", "INDONESIA", "", "2026-04-22"),
    ("VND15", "Penyedia eKYC Rekanan 01", "EKYC_PROVIDER", "PROCESSOR", "Y", "SPESIFIK", "Y", "Y", "Y", "OVERSEAS", "Y", "2026-05-28"),
    ("VND16", "Skor Kredit Rekanan 01", "CREDIT_SCORING_MODEL", "PROCESSOR", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-06-24"),
    ("VND17", "Kustodi Dokumen Rekanan 01", "DOCUMENT_CUSTODY", "PROCESSOR", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2025-05-30"),
    ("VND18", "Call Center Rekanan 01", "CALL_CENTER_OUTSOURCE", "PROCESSOR", "Y", "SPESIFIK", "Y", "Y", "N", "INDONESIA", "", "2026-02-25"),
    ("VND19", "Survei Lapangan Rekanan 01", "FIELD_SURVEY", "PROCESSOR", "Y", "SPESIFIK", "N", "N", "", "INDONESIA", "", "2026-03-11"),
    ("VND20", "Email SaaS Rekanan 01", "EMAIL_SAAS", "PROCESSOR", "Y", "UMUM", "Y", "N", "", "OVERSEAS", "N", "2026-01-29"),
    ("VND21", "Kantor Hukum Rekanan 01", "EXTERNAL_COUNSEL", "INDEPENDENT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2025-02-17"),
    ("VND22", "PT Dealer Mobil Rekanan", "DEALER_PARTNER", "JOINT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-06-03"),
    ("VND23", "KAP Rekanan 01", "EXTERNAL_AUDITOR", "INDEPENDENT_CONTROLLER", "Y", "SPESIFIK", "Y", "N", "", "INDONESIA", "", "2026-02-11"),
    ("VND24", "Penyedia LMS Rekanan 01", "LMS_PROVIDER", "PROCESSOR", "Y", "UMUM", "N", "N", "", "INDONESIA", "", "2026-05-06"),
]
VENDOR_COLUMNS = ["vendor_id", "vendor_name", "service_category", "processing_role", "personal_data_shared",
                  "data_category_shared", "written_agreement_pdp_clause", "uses_subprocessor",
                  "subprocessor_approved", "data_location", "transfer_basis_recorded", "last_assessment_date"]

ROPA = [
    # id, process_name, business_owner, purpose, lawful_basis, data_subjects, data_categories,
    # hr_automated_decision, hr_specific_data, hr_large_scale, hr_systematic_monitoring,
    # hr_combining_datasets, hr_new_technology, hr_restricts_rights,
    # processor_vendor_ids, cross_border, transfer_basis, retention_period, dpia_status, last_reviewed
    ("ROPA-01", "Penerimaan dan analisis permohonan pembiayaan", "Credit",
     "Menilai kelayakan pembiayaan kendaraan calon konsumen", "PERJANJIAN", "Calon konsumen",
     "Identitas, kontak, penghasilan, rekening koran, SLIK", "N", "Y", "Y", "Y", "N", "N", "N",
     "VND13; VND19", "N", "", "10 tahun setelah kontrak berakhir (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-02", "Verifikasi identitas e-KYC dengan pencocokan wajah", "Operations",
     "Memastikan identitas pemohon sesuai dokumen identitas", "PERSETUJUAN", "Calon konsumen",
     "Foto wajah, data biometrik, NIK", "Y", "Y", "Y", "N", "Y", "Y", "N",
     "VND15", "Y", "Klausul perlindungan setara dan mengikat dalam kontrak (fiktif)",
     "5 tahun setelah verifikasi (kebijakan internal fiktif)", "NOT_DONE", "2026-03-16"),
    ("ROPA-03", "Penilaian kredit otomatis (credit scoring)", "Risk Management",
     "Menghasilkan skor risiko dan rekomendasi keputusan kredit", "PERJANJIAN", "Calon konsumen",
     "Penghasilan, riwayat kredit, data aplikasi", "Y", "Y", "Y", "Y", "Y", "N", "N",
     "VND16", "N", "", "10 tahun setelah kontrak berakhir (kebijakan internal fiktif)", "NOT_DONE", "2026-03-16"),
    ("ROPA-04", "Pelaporan dan permintaan informasi debitur (SLIK)", "Compliance & Legal",
     "Memenuhi kewajiban pelaporan dan permintaan informasi debitur", "KEWAJIBAN_HUKUM", "Konsumen",
     "Identitas, fasilitas pembiayaan, kolektibilitas", "N", "Y", "Y", "N", "N", "N", "N",
     "", "N", "", "Mengikuti ketentuan regulator (rujukan dicatat Legal)", "DONE", "2026-03-16"),
    ("ROPA-05", "Pendaftaran jaminan fidusia", "Compliance & Legal",
     "Mendaftarkan jaminan fidusia atas kendaraan yang dibiayai", "KEWAJIBAN_HUKUM", "Konsumen",
     "Identitas, data kendaraan, nilai pembiayaan", "N", "Y", "Y", "N", "N", "N", "N",
     "VND11", "N", "", "Selama kontrak dan 10 tahun setelahnya (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-06", "Penagihan oleh agen pihak ketiga", "Collection",
     "Menagih angsuran tertunggak melalui agen penagihan", "PERJANJIAN", "Konsumen menunggak",
     "Identitas, alamat, kontak, tunggakan", "N", "Y", "Y", "N", "N", "N", "N",
     "VND01; VND02", "N", "", "Sampai tunggakan selesai + 5 tahun (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-07", "Telemarketing dana tunai dan top-up", "Marketing",
     "Menawarkan produk lanjutan kepada konsumen yang memberi persetujuan", "PERSETUJUAN", "Konsumen",
     "Nama, kontak, riwayat kontrak, skor kampanye", "N", "Y", "Y", "N", "Y", "N", "N",
     "VND03; VND09", "N", "", "2 tahun setelah persetujuan ditarik (kebijakan internal fiktif)", "NOT_DONE", "2026-03-16"),
    ("ROPA-08", "Penjualan silang asuransi bersama mitra asuransi", "Marketing",
     "Menawarkan asuransi kendaraan dan jiwa dari mitra", "PERSETUJUAN", "Konsumen",
     "Identitas, data kendaraan, nilai pembiayaan", "N", "Y", "Y", "N", "N", "N", "N",
     "VND04; VND05", "N", "", "Selama polis berlaku + 5 tahun (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-09", "Layanan pengaduan dan call center", "Customer Care",
     "Menerima dan menyelesaikan pengaduan konsumen", "KEWAJIBAN_HUKUM", "Konsumen",
     "Nama, kontak, isi pengaduan", "N", "N", "N", "N", "N", "N", "N",
     "VND18", "N", "", "5 tahun setelah pengaduan selesai (kebijakan internal fiktif)", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-10", "Pemrosesan permintaan hak subjek data", "Compliance & Legal",
     "Menjalankan hak subjek data sesuai UU PDP", "KEWAJIBAN_HUKUM", "Konsumen",
     "Identitas, isi permintaan, bukti verifikasi", "N", "N", "N", "N", "N", "N", "N",
     "", "N", "", "5 tahun setelah permintaan selesai (kebijakan internal fiktif)", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-11", "Analitik penggunaan aplikasi KLF Mobile", "Marketing",
     "Analitik aplikasi dan keperluan lainnya", "KEPENTINGAN_SAH", "Pengguna aplikasi",
     "ID perangkat, log aktivitas aplikasi", "N", "N", "N", "N", "N", "N", "N",
     "VND12", "N", "", "", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-12", "CCTV di area layanan kantor cabang", "Branch Operations",
     "Keamanan area layanan dan pencegahan tindak pidana", "KEPENTINGAN_SAH", "Pengunjung dan pegawai",
     "Rekaman video", "N", "N", "Y", "Y", "N", "N", "N",
     "", "N", "", "30 hari, kecuali diperlukan untuk penyelidikan (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-13", "Rekrutmen karyawan", "Human Capital",
     "Seleksi calon karyawan", "PERSETUJUAN", "Pelamar kerja",
     "Identitas, riwayat pendidikan dan kerja", "N", "N", "N", "N", "N", "N", "N",
     "", "N", "", "", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-14", "Penggajian dan jaminan sosial karyawan", "Finance",
     "Membayar gaji dan memenuhi kewajiban jaminan sosial", "KEWAJIBAN_HUKUM", "Karyawan",
     "Identitas, rekening, gaji, data kepesertaan", "N", "Y", "N", "N", "N", "N", "N",
     "", "N", "", "10 tahun (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-15", "Penyimpanan arsip fisik dokumen kredit dan BPKB", "Operations",
     "Menyimpan dokumen kredit dan BPKB selama kontrak", "PERJANJIAN", "Konsumen",
     "Dokumen identitas, BPKB, dokumen penghasilan", "N", "Y", "Y", "N", "N", "N", "N",
     "VND06; VND17", "N", "", "Selama kontrak dan 10 tahun setelahnya (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-16", "Backup dan pemulihan bencana sistem inti", "Information Technology",
     "Menjaga ketersediaan data sistem inti", "KEPENTINGAN_SAH", "Konsumen dan karyawan",
     "Seluruh data sistem inti", "N", "Y", "Y", "N", "N", "N", "N",
     "VND07", "N", "", "Siklus backup 90 hari (kebijakan internal fiktif)", "DONE", "2026-03-16"),
    ("ROPA-17", "Penyaringan email masuk dan keluar", "Information Technology",
     "Menyaring email berbahaya dan spam", "KEPENTINGAN_SAH", "Pegawai dan korespondensi",
     "Alamat email, isi email", "N", "N", "N", "N", "N", "N", "N",
     "VND08; VND20", "Y", "", "30 hari log penyaringan (kebijakan internal fiktif)", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-18", "Survei lapangan dan taksasi kendaraan", "Credit",
     "Memverifikasi alamat dan menilai kendaraan", "", "Calon konsumen",
     "Alamat, foto rumah, data kendaraan", "N", "N", "N", "N", "N", "N", "N",
     "VND13; VND19", "N", "", "10 tahun setelah kontrak berakhir (kebijakan internal fiktif)", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-19", "Pemasaran melalui SMS massal", "Marketing",
     "Mengirim penawaran produk melalui SMS", "PERSETUJUAN", "Konsumen",
     "Nama, nomor telepon", "N", "N", "N", "N", "N", "N", "N",
     "VND09", "N", "", "", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-20", "Pelatihan karyawan melalui LMS", "Human Capital",
     "Menyelenggarakan dan mencatat pelatihan wajib", "", "Karyawan",
     "Nama, jabatan, nilai pelatihan", "N", "N", "N", "N", "N", "N", "N",
     "VND24", "N", "", "", "NOT_REQUIRED", "2026-03-16"),
    ("ROPA-21", "Program APU PPT (penyaringan dan uji tuntas nasabah)", "Compliance & Legal",
     "Memenuhi kewajiban anti pencucian uang dan pendanaan terorisme", "KEWAJIBAN_HUKUM", "Calon konsumen dan konsumen",
     "Identitas, profil, hasil penyaringan daftar terduga", "N", "Y", "Y", "Y", "Y", "N", "N",
     "", "N", "", "Mengikuti ketentuan APU PPT (rujukan dicatat Legal)", "DONE", "2026-03-16"),
    ("ROPA-22", "Program loyalitas dan survei kepuasan pelanggan", "Marketing",
     "Survei kepuasan dan kepentingan bisnis lainnya", "", "Konsumen",
     "Nama, kontak, jawaban survei", "N", "N", "N", "N", "N", "N", "N",
     "VND09", "N", "", "3 tahun (kebijakan internal fiktif)", "NOT_REQUIRED", "2026-03-16"),
]
ROPA_COLUMNS = ["activity_id", "process_name", "business_owner", "purpose", "lawful_basis", "data_subjects",
                "data_categories", "hr_automated_decision", "hr_specific_data", "hr_large_scale",
                "hr_systematic_monitoring", "hr_combining_datasets", "hr_new_technology", "hr_restricts_rights",
                "processor_vendor_ids", "cross_border", "transfer_basis", "retention_period", "dpia_status",
                "last_reviewed"]
HR_FLAGS = ["hr_automated_decision", "hr_specific_data", "hr_large_scale", "hr_systematic_monitoring",
            "hr_combining_datasets", "hr_new_technology", "hr_restricts_rights"]


# ------------------------------------------------------- detection rules

def detect_access(employees, accounts):
    hr = {e["employee_id"]: e for e in employees}
    active = [a for a in accounts if a["account_status"] == "ACTIVE"]
    leaver_active, login_after, mismatch, export, generic = [], [], [], [], []
    for acc in active:
        emp = hr.get(acc["employee_id"])
        if not acc["employee_id"]:
            generic.append(acc["user_id"])
        if emp and emp["employment_status"] == "RESIGNED" and emp["exit_date"] <= SNAPSHOT_DATE:
            leaver_active.append(acc["user_id"])
            if acc["last_login_at"].date() > emp["exit_date"]:
                login_after.append(acc["user_id"])
        if emp and emp["employment_status"] == "ACTIVE" and acc["role_code"] != ROLE_BY_TITLE[emp["job_title"]]:
            mismatch.append(acc["user_id"])
        if acc["bulk_export_enabled"] == "Y" and EXPORT_BY_ROLE.get(acc["role_code"], "N") == "N":
            export.append(acc["user_id"])
    counts = Counter(a["employee_id"] for a in active if a["employee_id"])
    duplicates = sorted(eid for eid, n in counts.items() if n > 1)
    return {
        "leaver_active_account": sorted(leaver_active),
        "leaver_login_after_exit": sorted(login_after),
        "role_mismatch": sorted(mismatch),
        "unauthorized_bulk_export": sorted(export),
        "generic_account": sorted(generic),
        "duplicate_active_employee": duplicates,
    }


def detect_dsr(rows_with_duplicates):
    seen = set()
    deduped = []
    duplicate_ids = set()
    for row in rows_with_duplicates:
        if row["request_id"] in seen:
            duplicate_ids.add(row["request_id"])
            continue
        seen.add(row["request_id"])
        deduped.append(row)
    negative = sorted(r["request_id"] for r in deduped if r["completed_at"] and r["completed_at"] < r["received_at"])
    closed_blank = sorted(r["request_id"] for r in deduped if r["status"] == "CLOSED" and not r["completed_at"])
    excluded = set(negative) | set(closed_blank)
    stats = defaultdict(lambda: {"total": 0, "breach": 0})
    breaches = {"STATUTORY": [], "INTERNAL": []}
    totals = Counter()
    for row in deduped:
        if row["request_id"] in excluded:
            continue
        category, sla = DSR_TYPES[row["request_type"]]
        end = row["completed_at"] if row["status"] != "OPEN" else CUTOFF
        elapsed = (end - row["received_at"]).total_seconds() / 3600
        breach = elapsed > sla
        totals[category] += 1
        if breach:
            breaches[category].append(row["request_id"])
        if category == "STATUTORY":
            weekday = row["received_at"].weekday()
            window = "WEEKEND_WINDOW" if weekday >= 5 or (weekday == 4 and row["received_at"].hour >= 15) else "WEEKDAY"
            for key in (f"channel:{row['channel']}", f"window:{window}",
                        f"month:{row['received_at'].strftime('%Y-%m')}",
                        f"type:{row['request_type']}"):
                stats[key]["total"] += 1
                stats[key]["breach"] += int(breach)
            if row["channel"] == "BRANCH":
                key = f"branch:{row['branch_code']}"
                stats[key]["total"] += 1
                stats[key]["breach"] += int(breach)
    breakdown = {}
    for key, value in sorted(stats.items()):
        rate = round(100 * value["breach"] / value["total"], 1) if value["total"] else 0.0
        breakdown[key] = {"total": value["total"], "breach": value["breach"], "breach_rate_pct": rate}
    statutory_total = totals["STATUTORY"]
    statutory_breach = len(breaches["STATUTORY"])
    branch = stats["channel:BRANCH"]
    non_branch_total = statutory_total - branch["total"]
    non_branch_breach = statutory_breach - branch["breach"]
    return {
        "dq_negative_duration": negative,
        "dq_closed_without_completion": closed_blank,
        "dq_duplicate_request_id": sorted(duplicate_ids),
        "statutory_sla_breach": sorted(breaches["STATUTORY"]),
        "internal_sla_breach": sorted(breaches["INTERNAL"]),
        "metrics": {
            "rows_in_file": len(rows_with_duplicates),
            "unique_requests": len(deduped),
            "in_scope_requests": len(deduped) - len(excluded),
            "statutory_total": statutory_total,
            "statutory_breach_count": statutory_breach,
            "statutory_breach_rate_pct": round(100 * statutory_breach / statutory_total, 1),
            "internal_total": totals["INTERNAL"],
            "internal_breach_count": len(breaches["INTERNAL"]),
            "branch_channel_breach_rate_pct": round(100 * branch["breach"] / branch["total"], 1),
            "non_branch_breach_rate_pct": round(100 * non_branch_breach / non_branch_total, 1),
        },
        "statutory_breakdown": breakdown,
    }


def detect_calls(calls, customers, consents, dsr_rows):
    cust = {c["customer_id"]: c for c in customers}
    cons = {c["customer_id"]: c for c in consents}
    seen = set()
    dsr_unique = []
    for row in dsr_rows:
        if row["request_id"] not in seen:
            seen.add(row["request_id"])
            dsr_unique.append(row)
    withdrawals = [r for r in dsr_unique if r["request_type"] == "CONSENT_WITHDRAWAL"
                   and r["status"] == "CLOSED" and r["completed_at"] and r["completed_at"] >= r["received_at"]]
    stop_time = {}
    for row in withdrawals:
        moment = min(row["completed_at"], row["received_at"] + timedelta(hours=72))
        cid = row["customer_id"]
        stop_time[cid] = min(stop_time.get(cid, moment), moment)
    first_dnc = {}
    for call in calls:
        if call["call_outcome"] == "MINTA_TIDAK_DIHUBUNGI":
            cid = call["customer_id"]
            first_dnc[cid] = min(first_dnc.get(cid, call["call_start"]), call["call_start"])
    out = defaultdict(list)
    for call in calls:
        cid = call["customer_id"]
        known = cid in cust
        consent = cons.get(cid)
        start = call["call_start"]
        if known and consent["marketing_consent"] == "N":
            out["no_consent"].append(call["call_id"])
        if known and consent["marketing_consent"] == "Y" and consent["consent_withdrawn_at"] \
                and start > consent["consent_withdrawn_at"]:
            out["after_withdrawal"].append(call["call_id"])
        if start.weekday() == 6 or start.hour < 8 or start.hour >= 18:
            out["outside_hours"].append(call["call_id"])
        if call["recording_available"] == "N":
            out["no_recording"].append(call["call_id"])
        if known and cust[cid]["relationship_status"] in ("REJECTED_APPLICATION", "WITHDRAWN_APPLICATION"):
            out["rejected_withdrawn_review"].append(call["call_id"])
        if not known:
            out["unknown_source"].append(call["call_id"])
        if cid in first_dnc and start > first_dnc[cid]:
            out["repeat_after_dnc"].append(call["call_id"])
        if cid in stop_time and start > stop_time[cid]:
            out["calls_after_dsr_withdrawal"].append(call["call_id"])
    not_synced = sorted({r["customer_id"] for r in withdrawals
                         if cons[r["customer_id"]]["consent_withdrawn_at"] is None})
    result = {key: sorted(values) for key, values in out.items()}
    result["withdrawal_not_synced"] = not_synced
    any_issue = set()
    for key, values in result.items():
        if key != "withdrawal_not_synced":
            any_issue.update(values)
    result["metrics"] = {
        "total_calls": len(calls),
        "calls_with_any_flag": len(any_issue),
        "recorded_pct": round(100 * sum(1 for c in calls if c["recording_available"] == "Y") / len(calls), 1),
    }
    return result


def detect_training(rows):
    items = [f"q{i:02d}" for i in range(1, 11)]
    done = [r for r in rows if r["completed_at"]]
    by_branch = defaultdict(lambda: [0, 0])
    for row in rows:
        by_branch[row["branch_code"]][0] += 1
        by_branch[row["branch_code"]][1] += int(bool(row["completed_at"]))
    branch_rates = {b: round(100 * v[1] / v[0], 1) for b, v in sorted(by_branch.items())}
    ordered = sorted(branch_rates.items(), key=lambda kv: (kv[1], kv[0]))
    item_rates = {q: round(100 * sum(int(r[q]) for r in done) / len(done), 1) for q in items}
    lowest_item = min(item_rates.items(), key=lambda kv: (kv[1], kv[0]))[0]
    return {
        "metrics": {
            "assigned": len(rows),
            "completed": len(done),
            "completion_rate_pct": round(100 * len(done) / len(rows), 1),
            "on_time_completed": sum(1 for r in done if r["completed_at"].date() <= TRAINING_DUE),
            "pass_rate_pct": round(100 * sum(1 for r in done if r["score"] >= 70) / len(done), 1),
            "average_score": round(sum(r["score"] for r in done) / len(done), 1),
        },
        "completion_rate_by_location_pct": branch_rates,
        "lowest_location": ordered[0][0],
        "second_lowest_location": ordered[1][0],
        "item_correct_rate_pct": item_rates,
        "lowest_item": lowest_item,
    }


def detect_incidents(rows):
    late, misclass = [], []
    for row in rows:
        if row["assessed_notifiable"] == "Y":
            deadline = row["detected_at"] + timedelta(hours=72)
            subjects, authority = row["subjects_notified_at"], row["authority_notified_at"]
            if not subjects or not authority or subjects > deadline or authority > deadline:
                late.append(row["incident_id"])
        elif row["data_category"] == "SPESIFIK" or row["records_affected"] >= 100:
            misclass.append(row["incident_id"])
    return {"late_notification": sorted(late), "possible_misclassification": sorted(misclass)}


def detect_vendors(rows):
    snapshot_minus_year = date(2025, 9, 30)
    out = defaultdict(list)
    for row in rows:
        if row["processing_role"] == "PROCESSOR" and row["written_agreement_pdp_clause"] == "N":
            out["processor_without_agreement"].append(row["vendor_id"])
        if row["uses_subprocessor"] == "Y" and row["subprocessor_approved"] == "N":
            out["unapproved_subprocessor"].append(row["vendor_id"])
        if row["data_location"] == "OVERSEAS" and row["transfer_basis_recorded"] != "Y":
            out["overseas_without_basis"].append(row["vendor_id"])
        if row["personal_data_shared"] == "Y" and parse_d(row["last_assessment_date"]) < snapshot_minus_year:
            out["assessment_overdue"].append(row["vendor_id"])
    return {k: sorted(v) for k, v in out.items()}


def detect_ropa(rows):
    out = defaultdict(list)
    for row in rows:
        if not row["lawful_basis"]:
            out["missing_lawful_basis"].append(row["activity_id"])
        if not row["retention_period"]:
            out["missing_retention"].append(row["activity_id"])
        if any(row[flag] == "Y" for flag in HR_FLAGS) and row["dpia_status"] != "DONE":
            out["high_risk_without_dpia"].append(row["activity_id"])
        if row["cross_border"] == "Y" and not row["transfer_basis"]:
            out["cross_border_without_basis"].append(row["activity_id"])
        if "lainnya" in row["purpose"].lower():
            out["vague_purpose"].append(row["activity_id"])
    return {k: sorted(v) for k, v in out.items()}


def must_match(label, planted, detected):
    if sorted(planted) != sorted(detected):
        missing = sorted(set(planted) - set(detected))
        extra = sorted(set(detected) - set(planted))
        raise RuntimeError(f"{label}: planted and detected sets differ. missing={missing} extra={extra}")


# ------------------------------------------------------------------ main

def main():
    parser = argparse.ArgumentParser(description="Generate TABULARIUM synthetic datasets.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="random seed (default 42)")
    parser.add_argument("--out", default="data", help="output folder (default: data)")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out = Path(args.out)
    raw = out / "raw"
    key_dir = out / "_answer_key"

    employees = build_employees(rng)
    accounts, plant_access = build_accounts(rng, employees)
    customers, consents = build_customers(rng)
    dsr_rows, dsr_duplicates, plant_dsr = build_dsr(rng, customers, consents)
    not_synced_rows = sync_consent_withdrawals(rng, dsr_rows, consents, customers)
    calls, plant_calls = build_calls(rng, customers, consents, dsr_rows, not_synced_rows)
    training = build_training(rng, employees)
    incidents, plant_incidents = build_incidents(rng)
    vendors = [dict(zip(VENDOR_COLUMNS, v)) for v in VENDORS]
    ropa = [dict(zip(ROPA_COLUMNS, r)) for r in ROPA]
    dsr_file_rows = dsr_rows + dsr_duplicates

    # Re-run the detection rules on the final data and check the plants
    found_access = detect_access(employees, accounts)
    for key, planted in plant_access.items():
        must_match(f"access.{key}", planted, found_access[key])
    found_dsr = detect_dsr(dsr_file_rows)
    must_match("dsr.negative", plant_dsr["negative_duration"], found_dsr["dq_negative_duration"])
    must_match("dsr.closed_blank", plant_dsr["closed_without_completion"], found_dsr["dq_closed_without_completion"])
    must_match("dsr.duplicates", plant_dsr["duplicate_request_id"], found_dsr["dq_duplicate_request_id"])
    if not set(plant_dsr["stuck_open"]) <= set(found_dsr["statutory_sla_breach"]):
        raise RuntimeError("dsr: stuck open requests must be statutory breaches")
    found_calls = detect_calls(calls, customers, consents, dsr_file_rows)
    for key, planted in plant_calls.items():
        must_match(f"telemarketing.{key}", planted, found_calls.get(key, []))
    found_training = detect_training(training)
    if [found_training["lowest_location"], found_training["second_lowest_location"]] != ["KRW", "BKS"] \
            or found_training["lowest_item"] != "q07":
        raise RuntimeError("training: planted lowest locations or item not reproduced")
    found_incidents = detect_incidents(incidents)
    for key, planted in plant_incidents.items():
        must_match(f"incidents.{key}", planted, found_incidents[key])
    found_vendors = detect_vendors(vendors)
    found_ropa = detect_ropa(ropa)
    expected_vendor = {
        "processor_without_agreement": ["VND10", "VND14", "VND19", "VND24"],
        "unapproved_subprocessor": ["VND02", "VND03", "VND18"],
        "overseas_without_basis": ["VND08", "VND20"],
        "assessment_overdue": ["VND01", "VND06", "VND13", "VND17", "VND21"],
    }
    for key, planted in expected_vendor.items():
        must_match(f"vendors.{key}", planted, found_vendors.get(key, []))
    expected_ropa = {
        "missing_lawful_basis": ["ROPA-18", "ROPA-20", "ROPA-22"],
        "missing_retention": ["ROPA-11", "ROPA-13", "ROPA-19", "ROPA-20"],
        "high_risk_without_dpia": ["ROPA-02", "ROPA-03", "ROPA-07"],
        "cross_border_without_basis": ["ROPA-17"],
        "vague_purpose": ["ROPA-11", "ROPA-22"],
    }
    for key, planted in expected_ropa.items():
        must_match(f"ropa.{key}", planted, found_ropa.get(key, []))

    # ---------------------------------------------------------- write files
    write_csv(raw / "branches.csv",
              [dict(zip(["branch_code", "branch_name", "city", "region", "is_head_office"], loc)) for loc in LOCATIONS],
              ["branch_code", "branch_name", "city", "region", "is_head_office"])
    write_csv(raw / "hr_employees.csv",
              [{**e, "hire_date": fmt_d(e["hire_date"]), "exit_date": fmt_d(e["exit_date"]),
                "transfer_date": fmt_d(e["transfer_date"])} for e in employees],
              ["employee_id", "full_name", "job_title", "division", "branch_code", "hire_date",
               "employment_status", "exit_date", "transfer_date", "previous_job_title"])
    write_csv(raw / "core_system_users.csv",
              [{**a, "created_at": fmt_dt(a["created_at"]), "last_login_at": fmt_dt(a["last_login_at"])}
               for a in accounts],
              ["user_id", "username", "employee_id", "role_code", "account_status", "created_at",
               "last_login_at", "bulk_export_enabled"])
    write_csv(raw / "role_matrix.csv",
              [dict(zip(["job_title", "allowed_role_code", "bulk_export_allowed"], r)) for r in ROLE_MATRIX],
              ["job_title", "allowed_role_code", "bulk_export_allowed"])
    write_csv(raw / "customers.csv",
              [{**c, "status_date": fmt_d(c["status_date"])} for c in customers],
              ["customer_id", "relationship_status", "status_date", "home_branch_code", "product", "phone_masked"])
    write_csv(raw / "marketing_consents.csv",
              [{**c, "consent_recorded_at": fmt_dt(c["consent_recorded_at"]),
                "consent_withdrawn_at": fmt_dt(c["consent_withdrawn_at"])} for c in consents],
              ["customer_id", "marketing_consent", "consent_channel", "consent_recorded_at",
               "consent_withdrawn_at", "third_party_sharing_consent"])
    write_csv(raw / "dsr_requests.csv",
              [{**r, "received_at": fmt_dt(r["received_at"]), "forwarded_to_dpg_at": fmt_dt(r["forwarded_to_dpg_at"]),
                "completed_at": fmt_dt(r["completed_at"])} for r in dsr_file_rows],
              ["request_id", "received_at", "channel", "branch_code", "customer_id", "request_type",
               "identity_verified", "forwarded_to_dpg_at", "completed_at", "status", "intake_unit",
               "resolution_code"])
    write_csv(raw / "telemarketing_calls.csv",
              [{**c, "call_start": fmt_dt(c["call_start"])} for c in calls],
              ["call_id", "customer_id", "call_start", "duration_sec", "campaign", "agent_id",
               "channel_operator", "recording_available", "call_outcome"])
    write_csv(raw / "training_results.csv",
              [{**t, "assigned_date": fmt_d(t["assigned_date"]), "due_date": fmt_d(t["due_date"]),
                "completed_at": fmt_dt(t["completed_at"])} for t in training],
              ["employee_id", "branch_code", "division", "job_title", "module_code", "assigned_date", "due_date",
               "completed_at", "score"] + [f"q{i:02d}" for i in range(1, 11)])
    write_csv(raw / "pdp_incidents.csv",
              [{**i, "detected_at": fmt_dt(i["detected_at"]), "reported_to_dpg_at": fmt_dt(i["reported_to_dpg_at"]),
                "subjects_notified_at": fmt_dt(i["subjects_notified_at"]),
                "authority_notified_at": fmt_dt(i["authority_notified_at"])} for i in incidents],
              ["incident_id", "detected_at", "reported_to_dpg_at", "incident_type", "source", "vendor_id",
               "branch_code", "records_affected", "data_category", "assessed_notifiable", "subjects_notified_at",
               "authority_notified_at", "root_cause", "status"])
    write_csv(raw / "vendor_register.csv", vendors, VENDOR_COLUMNS)
    write_csv(raw / "ropa_register.csv", ropa, ROPA_COLUMNS)

    answer_key = {
        "meta": {
            "project": "TABULARIUM",
            "generator_version": GENERATOR_VERSION,
            "seed": args.seed,
            "cutoff": fmt_dt(CUTOFF),
            "snapshot_date": fmt_d(SNAPSHOT_DATE),
            "note": "Synthetic data for a fictional company. Ground truth for validate_findings.py.",
        },
        "dsr": found_dsr,
        "access": found_access,
        "telemarketing": found_calls,
        "training": found_training,
        "incidents": found_incidents,
        "vendors": found_vendors,
        "ropa": found_ropa,
    }
    key_dir.mkdir(parents=True, exist_ok=True)
    (key_dir / "answer_key.json").write_text(json.dumps(answer_key, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest = {"generator_version": GENERATOR_VERSION, "seed": args.seed, "files": {}}
    print(f"TABULARIUM data generator v{GENERATOR_VERSION} (seed {args.seed})")
    for path in sorted(raw.glob("*.csv")):
        with path.open(encoding="utf-8") as handle:
            rows = sum(1 for _ in handle) - 1
        manifest["files"][path.name] = {"rows": rows, "sha256": sha256_of(path)}
        print(f"  {path.name:<28} {rows:>6} rows")
    (raw / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Answer key written to {key_dir / 'answer_key.json'} (do not open before validation).")
    print("All planted issues were re-detected successfully.")


if __name__ == "__main__":
    main()
