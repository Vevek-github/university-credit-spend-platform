"""Dual-output generator: U.S. Bank VCF 4.0 (.vcf) + CruzFly Expenses (.ndjson) + COA Master (.csv).

Generates referentially consistent synthetic events across three batches:
  - day1         : Clean baseline (P-Card, CTE Card, Instant Card + L1/L2/L3 + CruzFly splits)
  - day2_scd     : SCD Type 2 updates on cardholders, accounts, suppliers, & COA segments + incremental spend
  - day3_quality : Intentional defects (T99 unknown code, broken T5, orphan card, unmapped COA, TRL mismatch)
"""

from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
BASE_DIR = Path(__file__).resolve().parent / "output"

COLLEGES = [
    ("COL_ENG", "College of Engineering", [
        ("ORG_ENG_MECH", "Mechanical Engineering", "Mechanical Engg", "FUND_STATE_100", 240000.0),
        ("ORG_ENG_CS", "Computer Science", "Computer Science", "FUND_GRANT_210", 320000.0),
        ("ORG_ENG_AERO", "Aerospace Engineering", "Aerospace Engg", "FUND_GRANT_220", 280000.0),
    ]),
    ("COL_SCI", "College of Science", [
        ("ORG_SCI_PHYS", "Physics & Astronomy", "Physics", "FUND_GRANT_230", 210000.0),
        ("ORG_SCI_CHEM", "Chemistry", "Chemistry", "FUND_STATE_100", 195000.0),
    ]),
    ("COL_BUS", "College of Business", [
        ("ORG_BUS_FIN", "Finance & Accounting", "Finance", "FUND_ENDOW_310", 150000.0),
        ("ORG_BUS_SCM", "Supply Chain Management", "Supply Chain", "FUND_STATE_100", 140000.0),
    ]),
    ("COL_MED", "College of Medicine", [
        ("ORG_MED_CLIN", "Clinical Research", "Clinical Research", "FUND_GRANT_240", 350000.0),
        ("ORG_MED_PHARM", "Pharmacology", "Pharmacology", "FUND_GRANT_240", 290000.0),
    ]),
    ("UNIV_ADMIN", "University Central Administration", [
        ("ORG_ADM_PROC", "Central Procurement", "Procurement", "FUND_AUX_400", 180000.0),
        ("ORG_ADM_FAC", "Campus Facilities", "Facilities", "FUND_AUX_400", 220000.0),
    ]),
]

COA_FUNDS = [
    ("FUND_STATE_100", "State General Operating Fund"),
    ("FUND_GRANT_210", "Federal NSF Research Grant"),
    ("FUND_GRANT_220", "NASA & Defense Research Grant"),
    ("FUND_GRANT_230", "DOE Physical Sciences Grant"),
    ("FUND_GRANT_240", "NIH Biomedical Research Grant"),
    ("FUND_ENDOW_310", "University Endowment Income"),
    ("FUND_AUX_400", "Auxiliary & Campus Services"),
]

COA_ACCOUNTS = [
    ("ACCT_6110", "Lab & Research Supplies"),
    ("ACCT_6220", "Software & Cloud Services"),
    ("ACCT_6310", "Academic Travel & Lodging"),
    ("ACCT_6410", "Equipment & Computer Hardware"),
    ("ACCT_6510", "Conferences & Professional Dev"),
]

COA_PROGRAMS = [
    ("PROG_RES", "Sponsored Research"),
    ("PROG_INST", "Academic Instruction"),
    ("PROG_FAC", "Facilities & Infrastructure"),
    ("PROG_STDT", "Student & Guest Travel"),
]

COA_ACTIVITIES = [
    ("ACTV_LAB", "Laboratory Operations"),
    ("ACTV_IT", "IT & Cloud Infrastructure"),
    ("ACTV_TRV", "Official Travel & Fieldwork"),
    ("ACTV_CAP", "Capital Equipment"),
]

COA_LOCATIONS = [
    ("LOC_MAIN", "Main Campus"),
    ("LOC_WEST", "West Research Park"),
    ("LOC_CONF", "Off-Campus / Domestic Travel"),
    ("LOC_INTL", "International Travel"),
]

# Suppliers grouped by domain so card types generate realistic Level 1/2/3 data
SUPPLIERS_BY_DOMAIN = {
    "PROCUREMENT": [
        ("THERMO FISHER SCIENTIFIC", "5047", "US", "Waltham", "02451", "ONLINE", "T7", 250.0, 2400.0, "USD", 1.0),
        ("SIGMA-ALDRICH", "5169", "US", "St. Louis", "63103", "ONLINE", "T7", 120.0, 1800.0, "USD", 1.0),
        ("AWS CLOUD SERVICES", "7372", "US", "Seattle", "98109", "ONLINE", "T7", 95.0, 1950.0, "USD", 1.0),
        ("DELL TECHNOLOGIES", "5045", "US", "Round Rock", "78682", "ONLINE", "T7", 400.0, 2900.0, "USD", 1.0),
        ("STAPLES BUSINESS", "5111", "US", "Framingham", "01702", "ONLINE", "T7", 45.0, 480.0, "USD", 1.0),
        ("CAMPUS COPY & PRINT", "5111", "US", "Santa Cruz", "95064", "IN_PERSON", "L1", 25.0, 185.0, "USD", 1.0),
        ("OXFORD NANOPORE TECH", "5047", "GB", "Oxford", "OX4 4DQ", "ONLINE", "T7", 350.0, 2100.0, "GBP", 1.27),
    ],
    "TRAVEL_AIR": [
        ("DELTA AIR LINES", "3058", "US", "Atlanta", "30354", "ONLINE", "T14", 240.0, 1350.0, "USD", 1.0),
        ("UNITED AIRLINES", "3000", "US", "Chicago", "60606", "ONLINE", "T14", 260.0, 1450.0, "USD", 1.0),
        ("BRITISH AIRWAYS", "3005", "GB", "London", "TW6 2GA", "ONLINE", "T14", 650.0, 1900.0, "GBP", 1.27),
    ],
    "LODGING": [
        ("MARRIOTT HOTELS", "3509", "US", "Bethesda", "20814", "IN_PERSON", "T9", 180.0, 920.0, "USD", 1.0),
        ("HILTON HOTELS", "3504", "US", "McLean", "22102", "IN_PERSON", "T9", 160.0, 880.0, "USD", 1.0),
        ("FAIRMONT TORONTO", "3509", "CA", "Toronto", "M5J 1E6", "IN_PERSON", "T9", 210.0, 960.0, "CAD", 0.73),
    ],
    "CAR_RENTAL": [
        ("ENTERPRISE RENT-A-CAR", "3357", "US", "St. Louis", "63105", "IN_PERSON", "T2", 85.0, 480.0, "USD", 1.0),
        ("HERTZ CORPORATION", "3351", "US", "Estero", "33928", "IN_PERSON", "T2", 95.0, 520.0, "USD", 1.0),
    ],
    "CONFERENCE": [
        ("IEEE CONFERENCE REG", "8699", "US", "Piscataway", "08854", "ONLINE", "L1", 250.0, 950.0, "USD", 1.0),
    ],
}

AIRPORT_ROUTES = [("SJC", "DEN"), ("DEN", "ORD"), ("SFO", "JFK"), ("JFK", "LHR"), ("LAX", "BOS")]
FIRST_NAMES = [
    "Aarav", "Priya", "Liam", "Sophia", "Noah", "Maya", "Ethan", "Olivia",
    "Rohan", "Ananya", "Lucas", "Emma", "Mason", "Neha", "Daniel", "Elena",
]
MIDDLE_NAMES = ["K.", "R.", "M.", "A.", "J.", "S.", "L.", ""]
LAST_NAMES = [
    "Sharma", "Patel", "Johnson", "Williams", "Reddy", "Chen", "Miller", "Davis",
    "Kulkarni", "Garcia", "Martinez", "Anderson", "Nair", "Taylor", "Thomas", "Moore",
]
CARD_TYPES = [
    ("P-Card", False, 15000.0, 3500.0),
    ("CTE Card", False, 20000.0, 5000.0),
    ("Instant Card", True, 3500.0, 1500.0),
]


def fmt_vcf(*cols: object) -> str:
    return "\t".join(str(c) for c in cols)


def build_coa_rows(updated_at: str, budget_multiplier: float = 1.0) -> list[dict]:
    rows: list[dict] = []
    for code, desc in COA_FUNDS:
        rows.append({
            "segment_type": "FUND", "segment_code": code, "segment_desc": desc,
            "dept_name": "", "college_code": "", "college_name": "", "university_name": "",
            "annual_budget_usd": "", "updated_at": updated_at,
        })
    for col_code, col_name, orgs in COLLEGES:
        for org_code, org_name, dept_name, _default_fund, budget in orgs:
            rows.append({
                "segment_type": "ORGANIZATION", "segment_code": org_code, "segment_desc": org_name,
                "dept_name": dept_name, "college_code": col_code, "college_name": col_name,
                "university_name": "State Polytechnic University",
                "annual_budget_usd": f"{round(budget * budget_multiplier, 2):.2f}",
                "updated_at": updated_at,
            })
    for seg_type, items in [
        ("ACCOUNT", COA_ACCOUNTS),
        ("PROGRAM", COA_PROGRAMS),
        ("ACTIVITY", COA_ACTIVITIES),
        ("LOCATION", COA_LOCATIONS),
    ]:
        for code, desc in items:
            rows.append({
                "segment_type": seg_type, "segment_code": code, "segment_desc": desc,
                "dept_name": "", "college_code": "", "college_name": "", "university_name": "",
                "annual_budget_usd": "", "updated_at": updated_at,
            })
    return rows


def write_coa_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def generate_card_entities() -> list[dict]:
    org_pool = [
        (col_code, org_code, default_fund)
        for col_code, _col_name, orgs in COLLEGES
        for org_code, _org_name, _dept, default_fund, _budget in orgs
    ]
    accounts = []
    for i in range(1, 37):
        col_code, org_code, default_fund = org_pool[(i - 1) % len(org_pool)]
        card_type_nm, is_virtual, credit_limit, single_limit = CARD_TYPES[i % len(CARD_TYPES)]
        fname = FIRST_NAMES[(i * 3) % len(FIRST_NAMES)]
        mname = MIDDLE_NAMES[i % len(MIDDLE_NAMES)]
        lname = LAST_NAMES[(i * 5) % len(LAST_NAMES)]
        accounts.append({
            "employee_id": f"EMP-{1000 + i}",
            "first_name": fname,
            "middle_name": mname,
            "last_name": lname,
            "email": f"{fname.lower()}.{lname.lower()}{i}@univ.edu",
            "org_code": org_code,
            "college_code": col_code,
            "default_fund": default_fund,
            "card_number": f"41119900{10000000 + i}",
            "card_type_nm": card_type_nm,
            "is_virtual_card": is_virtual,
            "card_status": "ACTIVE",
            "credit_limit_usd": credit_limit,
            "single_txn_limit_usd": single_limit,
            "updated_at": "2026-12-01T08:00:00Z",
        })
    return accounts


def pick_supplier_for_card(card_type_nm: str) -> tuple:
    if card_type_nm == "P-Card":
        return random.choice(SUPPLIERS_BY_DOMAIN["PROCUREMENT"])
    if card_type_nm == "CTE Card":
        bucket = random.choices(
            ["TRAVEL_AIR", "LODGING", "CAR_RENTAL", "CONFERENCE"],
            weights=[0.35, 0.35, 0.20, 0.10],
        )[0]
        return random.choice(SUPPLIERS_BY_DOMAIN[bucket])
    # Instant Card -> temporary travel or one-off lodging/air
    bucket = random.choices(["TRAVEL_AIR", "LODGING", "CAR_RENTAL"], weights=[0.4, 0.4, 0.2])[0]
    return random.choice(SUPPLIERS_BY_DOMAIN[bucket])


def generate_batch(
    batch_dir: Path,
    file_date_str: str,
    file_seq: int,
    cycle_id: str,
    cycle_start: date,
    cycle_end: date,
    accounts: list[dict],
    coa_rows: list[dict],
    num_txns: int,
    txn_start_num: int,
    inject_defects: bool = False,
) -> tuple[int, float, int]:
    batch_dir.mkdir(parents=True, exist_ok=True)
    vcf_path = batch_dir / f"usbank_vcf_{file_date_str.replace('-', '')}.vcf"
    ndjson_path = batch_dir / f"cruzfly_expenses_{file_date_str.replace('-', '')}.ndjson"
    write_coa_csv(batch_dir / "cruzfly_coa_segments.csv", coa_rows)

    vcf_lines: list[str] = []
    ndjson_lines: list[str] = []
    company_id = "0000100941"
    proc_dt = file_date_str.replace("-", "")

    # Transaction Set Header (Code 6)
    vcf_lines.append(fmt_vcf("6", company_id, f"{file_seq:05d}", proc_dt, "00"))

    # T6 - Company
    vcf_lines.append(fmt_vcf("T6", company_id, "State Polytechnic University", "94-1234567"))

    # T10 - Organizations
    for r in coa_rows:
        if r["segment_type"] == "ORGANIZATION":
            vcf_lines.append(fmt_vcf("T10", r["segment_code"], company_id, r["segment_desc"], r["college_code"]))

    # T4 - Cardholders
    for a in accounts:
        vcf_lines.append(fmt_vcf(
            "T4", a["employee_id"], a["first_name"], a["middle_name"], a["last_name"],
            a["email"], a["org_code"], a["updated_at"],
        ))

    # T3 - Card Accounts
    for a in accounts:
        vcf_lines.append(fmt_vcf(
            "T3", a["card_number"], a["employee_id"], a["card_type_nm"],
            str(a["is_virtual_card"]).upper(), a["card_status"],
            f"{a['credit_limit_usd']:.2f}", f"{a['single_txn_limit_usd']:.2f}", a["updated_at"],
        ))

    # T11 - Billing Period
    vcf_lines.append(fmt_vcf("T11", cycle_id, cycle_start.isoformat(), cycle_end.isoformat()))

    t5_lines: list[str] = []
    addenda_lines: list[str] = []
    acct_spend: dict[str, float] = {a["card_number"]: 0.0 for a in accounts}
    total_t5_billing = 0.0
    span = max((cycle_end - cycle_start).days, 1)

    for i in range(num_txns):
        acc = random.choice(accounts)
        supp_nm, mcc, country, city, postal, channel, addendum_kind, low, high, src_curr, fx_rate = pick_supplier_for_card(
            acc["card_type_nm"]
        )
        txn_dt = cycle_start + timedelta(days=random.randint(0, span))
        post_dt = txn_dt + timedelta(days=random.randint(1, 2))
        src_amt = round(random.uniform(low, high), 2)
        bill_amt = round(src_amt * fx_rate, 2)

        txn_ref = f"REF-{txn_start_num + i}"
        seq_num = f"{1000 + (i % 9000):04d}"
        card_num = acc["card_number"]
        split_grp = f"SPLIT-{txn_start_num + i}" if (i % 40 == 0 and bill_amt > 1400) else ""

        # Transaction-level tax (Level 2)
        if addendum_kind == "L1":
            txn_tax = 0.00
            tax_type = "NONE"
        elif country == "GB":
            txn_tax = round(bill_amt * 0.20 / 1.20, 2)
            tax_type = "VAT"
        else:
            txn_tax = round(bill_amt * 0.0825 / 1.0825, 2)
            tax_type = "SALES_TAX"

        if inject_defects and i == 0:
            # Orphan card account -> caught by dbt relationships test
            card_num = "4111990099999999"

        t5_lines.append(fmt_vcf(
            "T5",
            card_num,
            txn_ref,
            seq_num,
            post_dt.isoformat(),
            txn_dt.isoformat(),
            f"{src_amt:.2f}",
            src_curr,
            f"{bill_amt:.2f}",
            "USD",
            f"{txn_tax:.2f}",
            tax_type,
            supp_nm,
            mcc,
            country,
            city,
            postal,
            channel,
            split_grp,
        ))

        if card_num in acct_spend:
            acct_spend[card_num] += bill_amt
        total_t5_billing += bill_amt

        # Level 3 Addenda tied by exact 4-part primary key
        if addendum_kind == "T7":
            items = 2 if bill_amt > 700 else 1
            per_item_total = round(bill_amt / items, 2)
            for seq in range(1, items + 1):
                item_tax = round(per_item_total * 0.08, 2)
                unit_cost = round(per_item_total - item_tax, 2)
                addenda_lines.append(fmt_vcf(
                    "T7", card_num, post_dt.isoformat(), txn_ref, seq_num, seq,
                    f"{supp_nm} SKU-{100 + seq}", mcc, 1, f"{unit_cost:.2f}", f"{item_tax:.2f}", tax_type,
                ))
        elif addendum_kind == "T9":
            nights = random.randint(2, 4)
            stay_tax = round(bill_amt * 0.14, 2)
            room_rate = round((bill_amt - stay_tax) / nights, 2)
            addenda_lines.append(fmt_vcf(
                "T9", card_num, post_dt.isoformat(), txn_ref, seq_num, 1,
                f"{supp_nm} ({city})", nights, f"{room_rate:.2f}", f"{stay_tax:.2f}",
                "LODGING_TAX", txn_dt.isoformat(), (txn_dt + timedelta(days=nights)).isoformat(), city,
            ))
        elif addendum_kind == "T2":
            days = random.randint(2, 5)
            car_tax = round(bill_amt * 0.12, 2)
            daily_rate = round((bill_amt - car_tax) / days, 2)
            addenda_lines.append(fmt_vcf(
                "T2", card_num, post_dt.isoformat(), txn_ref, seq_num, 1,
                f"{supp_nm} Midsize", days, f"{daily_rate:.2f}", f"{car_tax:.2f}",
                "RENTAL_TAX", txn_dt.isoformat(), (txn_dt + timedelta(days=days)).isoformat(), city,
            ))
        elif addendum_kind == "T14":
            orig, dest = random.choice(AIRPORT_ROUTES)
            leg1_fare = round(bill_amt * 0.55, 2)
            leg2_fare = round(bill_amt - leg1_fare, 2)
            leg1_tax = round(leg1_fare * 0.075, 2)
            leg2_tax = round(leg2_fare * 0.075, 2)
            addenda_lines.append(fmt_vcf(
                "T14", card_num, post_dt.isoformat(), txn_ref, seq_num,
                f"TKT-{txn_start_num + i}", supp_nm, orig, dest,
            ))
            addenda_lines.append(fmt_vcf(
                "T15", card_num, post_dt.isoformat(), txn_ref, seq_num, 1,
                f"{supp_nm} Leg 1 ({orig}->{dest})", "ECONOMY",
                f"{leg1_fare:.2f}", f"{leg1_tax:.2f}", "AIR_TAX",
                txn_dt.isoformat(), txn_dt.isoformat(), orig, dest,
            ))
            addenda_lines.append(fmt_vcf(
                "T15", card_num, post_dt.isoformat(), txn_ref, seq_num, 2,
                f"{supp_nm} Leg 2 ({dest}->{orig})", "ECONOMY",
                f"{leg2_fare:.2f}", f"{leg2_tax:.2f}", "AIR_TAX",
                (txn_dt + timedelta(days=3)).isoformat(), (txn_dt + timedelta(days=3)).isoformat(), dest, orig,
            ))

        # Dual-emit CruzFly NDJSON (~92% allocated; ~8% intentionally left unallocated)
        if i % 13 != 0:
            acct_code = "ACCT_6310" if addendum_kind in ("T9", "T2", "T14") else "ACCT_6110"
            prog_code = "PROG_STDT" if acc["card_type_nm"] == "Instant Card" else "PROG_RES"
            actv_code = "ACTV_TRV" if addendum_kind in ("T9", "T2", "T14") else "ACTV_LAB"
            loc_code = "LOC_INTL" if country != "US" else ("LOC_CONF" if addendum_kind in ("T9", "T14") else "LOC_MAIN")

            allocs = []
            if i % 4 == 0:
                # 60% / 40% Multi-FOAPAL Split Allocation
                amt1 = round(bill_amt * 0.60, 2)
                amt2 = round(bill_amt - amt1, 2)
                allocs.append({
                    "split_seq": 1, "fund_code": acc["default_fund"],
                    "organization_code": acc["org_code"], "account_code": acct_code,
                    "program_code": prog_code, "activity_code": actv_code,
                    "location_code": loc_code, "allocation_pct": 60.0,
                    "allocated_amount_usd": amt1,
                })
                allocs.append({
                    "split_seq": 2,
                    "fund_code": "BAD_FUND_999" if (inject_defects and i == 4) else "FUND_STATE_100",
                    "organization_code": acc["org_code"], "account_code": acct_code,
                    "program_code": "PROG_INST", "activity_code": actv_code,
                    "location_code": loc_code, "allocation_pct": 40.0,
                    "allocated_amount_usd": amt2,
                })
            else:
                allocs.append({
                    "split_seq": 1, "fund_code": acc["default_fund"],
                    "organization_code": acc["org_code"], "account_code": acct_code,
                    "program_code": prog_code, "activity_code": actv_code,
                    "location_code": loc_code, "allocation_pct": 100.0,
                    "allocated_amount_usd": bill_amt,
                })

            ndjson_lines.append(json.dumps({
                "expense_report_id": f"CRZ-{file_date_str[:4]}-{80000 + txn_start_num + i}",
                "employee_id": acc["employee_id"],
                "approval_status": "APPROVED" if i % 9 != 0 else "SUBMITTED",
                "approved_by": f"DEAN_{acc['college_code']}",
                "submitted_at": f"{post_dt.isoformat()}T16:30:00Z",
                "usbank_match_keys": {
                    "account_number": card_num,
                    "transaction_reference_number": txn_ref,
                    "sequence_number": seq_num,
                    "posting_date": post_dt.isoformat(),
                },
                "transaction_total_usd": bill_amt,
                "foapal_allocations": allocs,
            }))

    # T1 - Account Balances
    for a in accounts:
        prev = round(random.uniform(0, 900), 2)
        pmt = round(prev, 2)
        chg = round(acct_spend[a["card_number"]], 2)
        end_bal = round(prev - pmt + chg, 2)
        vcf_lines.append(fmt_vcf(
            "T1", a["card_number"], cycle_id, f"{prev:.2f}", f"{pmt:.2f}", f"{end_bal:.2f}", cycle_end.isoformat()
        ))

    vcf_lines.extend(t5_lines)
    vcf_lines.extend(addenda_lines)

    if inject_defects:
        vcf_lines.append(fmt_vcf("T99", "UNKNOWN_CODE", "CORRUPT_PAYLOAD"))
        vcf_lines.append(fmt_vcf("T5", "4111990010000001", "REF-BROKEN"))

    data_count = len(vcf_lines) - 1  # excluding Set Header (6)
    reported_sum = round(total_t5_billing + (123.45 if inject_defects else 0.0), 2)
    # Transaction Set Trailer (Code 7)
    vcf_lines.append(fmt_vcf("7", company_id, f"{file_seq:05d}", proc_dt, "00", data_count, f"{reported_sum:.2f}"))

    vcf_path.write_text("\n".join(vcf_lines) + "\n", encoding="utf-8")
    ndjson_path.write_text("\n".join(ndjson_lines) + "\n", encoding="utf-8")
    return data_count, reported_sum, len(ndjson_lines)


def main() -> None:
    random.seed(SEED)
    accounts = generate_card_entities()

    # DAY 1
    coa_d1 = build_coa_rows("2026-12-01T08:00:00Z", 1.0)
    c1, s1, n1 = generate_batch(
        BASE_DIR / "day1", "2026-12-01", 1, "2026-11",
        date(2026, 11, 1), date(2026, 11, 30), accounts, coa_d1, 500, 100001
    )

    # DAY 2 (SCD2 mutations on Card Accounts + COA Organizations)
    coa_d2 = build_coa_rows("2026-12-10T08:00:00Z", 1.05)
    for idx in range(6):
        accounts[idx]["card_type_nm"] = "CTE Card" if accounts[idx]["card_type_nm"] == "P-Card" else "P-Card"
        accounts[idx]["credit_limit_usd"] += 5000.0
        accounts[idx]["updated_at"] = "2026-12-10T09:30:00Z"
    c2, s2, n2 = generate_batch(
        BASE_DIR / "day2_scd", "2026-12-10", 2, "2026-12",
        date(2026, 12, 1), date(2026, 12, 10), accounts, coa_d2, 160, 200001
    )

    # DAY 3 (Intentional Quality Gate Failures)
    c3, s3, n3 = generate_batch(
        BASE_DIR / "day3_quality", "2026-12-14", 3, "2026-12-B",
        date(2026, 12, 11), date(2026, 12, 14), accounts[:12], coa_d2, 20, 300001, inject_defects=True
    )

    print(f"day1         : {c1} VCF rows, ${s1:,.2f} T5 spend, {n1} CruzFly NDJSON reports")
    print(f"day2_scd     : {c2} VCF rows, ${s2:,.2f} T5 spend, {n2} CruzFly NDJSON reports")
    print(f"day3_quality : {c3} VCF rows, ${s3:,.2f} reported TRL (with defects), {n3} CruzFly NDJSON reports")


if __name__ == "__main__":
    main()
