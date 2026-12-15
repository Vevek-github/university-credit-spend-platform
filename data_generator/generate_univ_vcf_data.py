"""Synthetic U.S. Bank Visa Commercial Format (VCF 4.x) + University FOAPAL generator.

Generates tab-delimited VCF files containing heterogeneous record types:
  HDR (File Header), T6 (Company), T10 (Organization), T4 (Cardholder),
  T3 (Card Account), T11 (Billing Cycle), T1 (Account Balance),
  T5 (Card Transaction), T7 (Level-3 Line Item), TRL (File Trailer)
alongside University ERP FOAPAL reference CSVs across three batches:
  - day1: Clean initial baseline
  - day2_scd: Cardholder org/limit SCD Type 2 changes + incremental spend
  - day3_quality: Intentional malformed VCF rows, unknown app code, orphan card, & unmapped FOAPAL
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 42
BASE_DIR = Path(__file__).resolve().parent / "output"

COLLEGES = [
    ("COL_ENG", "College of Engineering", [
        ("ORG_ENG_MECH", "Mechanical Engineering", "Mechanical Engg", "FUND_STATE_100"),
        ("ORG_ENG_CS", "Computer Science", "Computer Science", "FUND_GRANT_210"),
        ("ORG_ENG_AERO", "Aerospace Engineering", "Aerospace Engg", "FUND_GRANT_220"),
    ]),
    ("COL_SCI", "College of Science", [
        ("ORG_SCI_PHYS", "Physics & Astronomy", "Physics", "FUND_GRANT_230"),
        ("ORG_SCI_CHEM", "Chemistry", "Chemistry", "FUND_STATE_100"),
    ]),
    ("COL_BUS", "College of Business", [
        ("ORG_BUS_FIN", "Finance & Accounting", "Finance", "FUND_ENDOW_310"),
        ("ORG_BUS_SCM", "Supply Chain Management", "Supply Chain", "FUND_STATE_100"),
    ]),
    ("COL_MED", "College of Medicine", [
        ("ORG_MED_CLIN", "Clinical Research", "Clinical Research", "FUND_GRANT_240"),
        ("ORG_MED_PHARM", "Pharmacology", "Pharmacology", "FUND_GRANT_240"),
    ]),
    ("UNIV_ADMIN", "University Central Administration", [
        ("ORG_ADM_PROC", "Central Procurement", "Procurement", "FUND_AUX_400"),
        ("ORG_ADM_FAC", "Campus Facilities", "Facilities", "FUND_AUX_400"),
    ]),
]

MERCHANTS = [
    ("THERMO FISHER SCIENTIFIC", "5047", "Lab Equipment & Supplies", 250.0, 2400.0),
    ("SIGMA-ALDRICH", "5169", "Chemicals & Reagents", 120.0, 1800.0),
    ("AWS CLOUD SERVICES", "7372", "Cloud Computing", 85.0, 1950.0),
    ("DELL TECHNOLOGIES", "5045", "Computer Hardware", 300.0, 2900.0),
    ("DELTA AIR LINES", "3058", "Airlines / Travel", 220.0, 1350.0),
    ("MARRIOTT HOTELS", "3509", "Lodging", 140.0, 880.0),
    ("STAPLES BUSINESS", "5111", "Office Supplies", 35.0, 480.0),
    ("MCMASTER-CARR", "5085", "Industrial & Lab Hardware", 60.0, 1200.0),
    ("IEEE CONFERENCE REG", "8699", "Academic Conferences", 195.0, 950.0),
    ("GRAINGER INDUSTRIAL", "5085", "Facilities Maintenance", 75.0, 1450.0),
]

ACCOUNTS_FOAPAL = [
    ("ACCT_6110", "Lab & Research Supplies", "PROG_RES", "ACTV_LAB", "LOC_MAIN"),
    ("ACCT_6220", "Software & Cloud Services", "PROG_INST", "ACTV_IT", "LOC_MAIN"),
    ("ACCT_6310", "Academic Travel & Lodging", "PROG_RES", "ACTV_TRV", "LOC_CONF"),
    ("ACCT_6410", "Equipment & Hardware", "PROG_FAC", "ACTV_CAP", "LOC_WEST"),
]

FIRST_NAMES = [
    "Aarav", "Priya", "Liam", "Sophia", "Noah", "Maya", "Ethan", "Olivia",
    "Rohan", "Ananya", "Lucas", "Emma", "Mason", "Neha", "Daniel", "Elena",
]
LAST_NAMES = [
    "Sharma", "Patel", "Johnson", "Williams", "Reddy", "Chen", "Miller", "Davis",
    "Kulkarni", "Garcia", "Martinez", "Anderson", "Nair", "Taylor", "Thomas", "Moore",
]
CARDHOLDER_TYPES = ["FACULTY", "RESEARCH_PI", "DEPT_ADMIN", "STAFF"]


def build_foapal_rows(as_of_ts: str, budget_multiplier: float = 1.0) -> list[dict]:
    rows = []
    idx = 1
    for college_code, college_name, orgs in COLLEGES:
        for org_code, org_name, dept_name, fund_code in orgs:
            acct_code, acct_desc, prog_code, actv_code, loc_code = ACCOUNTS_FOAPAL[idx % len(ACCOUNTS_FOAPAL)]
            foapal_key = f"{fund_code}-{org_code}-{acct_code}-{prog_code}-{actv_code}-{loc_code}"
            rows.append({
                "foapal_key": foapal_key,
                "fund_code": fund_code,
                "fund_desc": fund_code.replace("FUND_", "").replace("_", " ").title(),
                "org_code": org_code,
                "org_name": org_name,
                "dept_name": dept_name,
                "college_code": college_code,
                "college_name": college_name,
                "university_name": "State Polytechnic University",
                "account_code": acct_code,
                "account_desc": acct_desc,
                "program_code": prog_code,
                "activity_code": actv_code,
                "location_code": loc_code,
                "annual_budget_usd": round(random.randint(80000, 350000) * budget_multiplier, 2),
                "updated_at": as_of_ts,
            })
            idx += 1
    return rows


def write_foapal_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_entities(foapal_rows: list[dict]) -> tuple[list[dict], list[dict]]:
    cardholders = []
    accounts = []
    for i in range(1, 41):
        foapal = foapal_rows[(i - 1) % len(foapal_rows)]
        ch_id = f"CH-{1000 + i}"
        fname = FIRST_NAMES[(i * 3) % len(FIRST_NAMES)]
        lname = LAST_NAMES[(i * 5) % len(LAST_NAMES)]
        ch_type = CARDHOLDER_TYPES[i % len(CARDHOLDER_TYPES)]
        cardholders.append({
            "cardholder_id": ch_id,
            "cardholder_type": ch_type,
            "first_name": fname,
            "last_name": lname,
            "email": f"{fname.lower()}.{lname.lower()}{i}@univ.edu",
            "org_code": foapal["org_code"],
            "updated_at": "2026-12-01T08:00:00Z",
        })
        accounts.append({
            "card_token": f"TOK-{900000 + i}",
            "cardholder_id": ch_id,
            "masked_pan": f"4111-XXXX-XXXX-{4000 + i}",
            "card_status": "ACTIVE",
            "credit_limit_usd": random.choice([5000.0, 10000.0, 15000.0, 25000.0]),
            "foapal_key": foapal["foapal_key"],
            "updated_at": "2026-12-01T08:00:00Z",
        })
    return cardholders, accounts


def format_vcf_line(*cols: object) -> str:
    return "\t".join(str(c) for c in cols)


def write_vcf_batch(
    batch_path: Path,
    file_id: str,
    file_date: str,
    foapal_rows: list[dict],
    cardholders: list[dict],
    accounts: list[dict],
    cycle_id: str,
    cycle_start: date,
    cycle_end: date,
    num_txns: int,
    txn_id_start: int,
    inject_defects: bool = False,
) -> tuple[int, float]:
    batch_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    # HDR
    lines.append(format_vcf_line("HDR", file_id, file_date, "USBANK", "VCF4.4"))

    # T6 - Company
    lines.append(format_vcf_line("T6", "COMP_UNIV_01", "State Polytechnic University", "94-1234567"))

    # T10 - Organizations
    seen_orgs = set()
    for row in foapal_rows:
        if row["org_code"] not in seen_orgs:
            seen_orgs.add(row["org_code"])
            lines.append(format_vcf_line(
                "T10", row["org_code"], "COMP_UNIV_01", row["org_name"], row["college_code"], row["foapal_key"]
            ))

    # T4 - Cardholders
    for ch in cardholders:
        lines.append(format_vcf_line(
            "T4",
            ch["cardholder_id"],
            ch["cardholder_type"],
            ch["first_name"],
            ch["last_name"],
            ch["email"],
            ch["org_code"],
            ch["updated_at"],
        ))

    # T3 - Card Accounts
    for acc in accounts:
        lines.append(format_vcf_line(
            "T3",
            acc["card_token"],
            acc["cardholder_id"],
            acc["masked_pan"],
            acc["card_status"],
            f"{acc['credit_limit_usd']:.2f}",
            acc["foapal_key"],
            acc["updated_at"],
        ))

    # T11 - Billing Cycle
    lines.append(format_vcf_line("T11", cycle_id, cycle_start.isoformat(), cycle_end.isoformat()))

    # T5 - Transactions + T7 - Level 3 Line Items
    account_spend: dict[str, float] = {a["card_token"]: 0.0 for a in accounts}
    total_t5_spend = 0.0
    t5_lines: list[str] = []
    t7_lines: list[str] = []

    span_days = max((cycle_end - cycle_start).days, 1)
    for idx in range(num_txns):
        txn_num = txn_id_start + idx
        txn_id = f"TXN-{txn_num}"
        acc = random.choice(accounts)
        merch_name, mcc, desc, low, high = random.choice(MERCHANTS)
        txn_dt = cycle_start + timedelta(days=random.randint(0, span_days))
        post_dt = txn_dt + timedelta(days=random.randint(1, 2))
        amount = round(random.uniform(low, high), 2)
        split_grp = ""
        # Periodically generate a split-purchase pattern (same day/merchant/card just under $3k threshold)
        if idx % 45 == 0 and amount > 1500:
            split_grp = f"SPLIT-{txn_num}"

        foapal_override = acc["foapal_key"]
        if inject_defects and idx == 0:
            # Intentional unmapped FOAPAL key -> caught by dbt relationships test
            foapal_override = "FUND_BAD-ORG_UNKNOWN-ACCT_9999-PROG_X-ACTV_X-LOC_X"

        card_tok = acc["card_token"]
        if inject_defects and idx == 1:
            # Intentional orphan card token -> caught by dbt relationships test
            card_tok = "TOK-ORPHAN-999"

        t5_lines.append(format_vcf_line(
            "T5",
            txn_id,
            card_tok,
            post_dt.isoformat(),
            txn_dt.isoformat(),
            f"{amount:.2f}",
            "USD",
            merch_name,
            mcc,
            foapal_override,
            split_grp,
        ))
        if card_tok in account_spend:
            account_spend[card_tok] += amount
        total_t5_spend += amount

        # Emit Level 3 line items for ~40% of transactions
        if idx % 5 in (0, 2):
            tax = round(amount * 0.08, 2)
            unit_cost = round(amount - tax, 2)
            t7_lines.append(format_vcf_line("T7", txn_id, 1, desc, 1, f"{unit_cost:.2f}", f"{tax:.2f}"))

    # T1 - Account Balances (computed from cycle spend)
    for acc in accounts:
        prev_bal = round(random.uniform(0, 1200), 2)
        payment = round(prev_bal * random.choice([1.0, 0.85]), 2)
        charges = round(account_spend[acc["card_token"]], 2)
        ending_bal = round(prev_bal - payment + charges, 2)
        lines.append(format_vcf_line(
            "T1",
            acc["card_token"],
            cycle_id,
            f"{prev_bal:.2f}",
            f"{payment:.2f}",
            f"{ending_bal:.2f}",
            cycle_end.isoformat(),
        ))

    lines.extend(t5_lines)
    lines.extend(t7_lines)

    if inject_defects:
        # Intentional unknown application type code -> caught by Snowpark parser into RAW.VCF_QUARANTINE
        lines.append(format_vcf_line("T99", "UNKNOWN_RECORD", "BAD_PAYLOAD_DEMO"))
        # Intentional truncated T5 record (missing columns) -> caught into RAW.VCF_QUARANTINE
        lines.append(format_vcf_line("T5", "TXN-BROKEN-001", "TOK-900001"))

    data_record_count = len(lines) - 1  # excluding HDR
    reported_sum = round(total_t5_spend + (123.45 if inject_defects else 0.0), 2)
    lines.append(format_vcf_line("TRL", file_id, data_record_count, f"{reported_sum:.2f}"))

    batch_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return data_record_count, reported_sum


def main() -> None:
    random.seed(SEED)

    # --- DAY 1: Initial Clean Baseline ---
    foapal_d1 = build_foapal_rows("2026-12-01T08:00:00Z", budget_multiplier=1.0)
    cardholders, accounts = generate_entities(foapal_d1)
    write_foapal_csv(BASE_DIR / "day1" / "foapal_hierarchy.csv", foapal_d1)
    d1_cnt, d1_sum = write_vcf_batch(
        BASE_DIR / "day1" / "usbank_vcf_20261201.vcf",
        file_id="VCF_20261201_001",
        file_date="2026-12-01",
        foapal_rows=foapal_d1,
        cardholders=cardholders,
        accounts=accounts,
        cycle_id="CYC_2026_11",
        cycle_start=date(2026, 11, 1),
        cycle_end=date(2026, 11, 30),
        num_txns=600,
        txn_id_start=100001,
    )

    # --- DAY 2: SCD Type 2 Changes + Incremental Spend ---
    foapal_d2 = build_foapal_rows("2026-12-10T08:00:00Z", budget_multiplier=1.05)
    write_foapal_csv(BASE_DIR / "day2_scd" / "foapal_hierarchy.csv", foapal_d2)

    # Mutate 6 cardholders (department transfer / role promotion / credit limit bump)
    for idx in range(6):
        cardholders[idx]["cardholder_type"] = "RESEARCH_PI" if cardholders[idx]["cardholder_type"] != "RESEARCH_PI" else "FACULTY"
        cardholders[idx]["org_code"] = foapal_d2[(idx + 4) % len(foapal_d2)]["org_code"]
        cardholders[idx]["updated_at"] = "2026-12-10T09:30:00Z"
        accounts[idx]["credit_limit_usd"] += 5000.0
        accounts[idx]["foapal_key"] = foapal_d2[(idx + 4) % len(foapal_d2)]["foapal_key"]
        accounts[idx]["updated_at"] = "2026-12-10T09:30:00Z"

    d2_cnt, d2_sum = write_vcf_batch(
        BASE_DIR / "day2_scd" / "usbank_vcf_20261210.vcf",
        file_id="VCF_20261210_002",
        file_date="2026-12-10",
        foapal_rows=foapal_d2,
        cardholders=cardholders,
        accounts=accounts,
        cycle_id="CYC_2026_12",
        cycle_start=date(2026, 12, 1),
        cycle_end=date(2026, 12, 10),
        num_txns=180,
        txn_id_start=200001,
    )

    # --- DAY 3: Intentional Quality Gate Failures ---
    write_foapal_csv(BASE_DIR / "day3_quality" / "foapal_hierarchy.csv", foapal_d2)
    d3_cnt, d3_sum = write_vcf_batch(
        BASE_DIR / "day3_quality" / "usbank_vcf_20261214_bad.vcf",
        file_id="VCF_20261214_003",
        file_date="2026-12-14",
        foapal_rows=foapal_d2,
        cardholders=cardholders[:10],
        accounts=accounts[:10],
        cycle_id="CYC_2026_12_B",
        cycle_start=date(2026, 12, 11),
        cycle_end=date(2026, 12, 14),
        num_txns=20,
        txn_id_start=300001,
        inject_defects=True,
    )

    print(f"Generated day1       : {d1_cnt} VCF records, total T5 spend = ${d1_sum:,.2f}")
    print(f"Generated day2_scd   : {d2_cnt} VCF records, total T5 spend = ${d2_sum:,.2f}")
    print(f"Generated day3_quality: {d3_cnt} VCF records, reported TRL spend = ${d3_sum:,.2f} (with defects)")


if __name__ == "__main__":
    main()
