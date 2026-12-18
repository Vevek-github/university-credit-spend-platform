"""Dual-output generator: Card-Type Split U.S. Bank VCF 4.0 (.vcf) + CruzFly (.ndjson) + COA (.csv).

Generates referentially consistent synthetic events across batches:
  - day1         : Clean baseline across business days (split into usbank_pcard/cte/instant_*.vcf)
  - day2_scd     : Realistic SCD2 mutations (dept transfers, limit/status/name/reissue, no false COA churn)
  - day3_quality : Configurable planted defects (--defect-rate)
  - backfill     : Historical date-range regeneration (--start-date / --end-date)
  - late_data    : Late-arriving CruzFly allocations for earlier unallocated T5s + late-posting VCFs
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent / "output"
COMPANY_ID = "0000100941"
UNIVERSITY_NAME = "State Polytechnic University"
UNIVERSITY_TAX_ID = "94-1234567"

PROFILES = {
    "small": {"cards": 300, "depts": 40, "suppliers": 500, "months": 1, "txns": 4000},
    "medium": {"cards": 2500, "depts": 150, "suppliers": 5000, "months": 3, "txns": 75000},
    "large": {"cards": 6000, "depts": 300, "suppliers": 15000, "months": 12, "txns": 800000},
}

CARD_TYPE_SLUGS = {
    "P-Card": "pcard",
    "CTE Card": "cte",
    "Instant Card": "instant",
}
SLUG_TO_CARD_TYPE = {v: k for k, v in CARD_TYPE_SLUGS.items()}
CARD_TYPE_TIMES = {"pcard": "060000", "cte": "060500", "instant": "061000"}

COLLEGE_TEMPLATES = [
    ("COL_ENG", "College of Engineering"),
    ("COL_SCI", "College of Science"),
    ("COL_BUS", "College of Business"),
    ("COL_MED", "College of Medicine"),
    ("COL_HUM", "College of Humanities & Arts"),
    ("COL_SOC", "College of Social Sciences"),
    ("COL_AGR", "College of Agriculture & Env Sci"),
    ("COL_LAW", "School of Law"),
    ("COL_EDU", "School of Education"),
    ("COL_PUB", "School of Public Policy"),
    ("COL_INF", "School of Information & Data"),
    ("UNIV_ADMIN", "University Central Administration"),
]

DEPT_PREFIXES = [
    "Mechanical Engineering", "Computer Science", "Aerospace Engineering", "Electrical Engineering",
    "Civil Engineering", "Biomedical Engineering", "Chemical Engineering", "Materials Science",
    "Physics & Astronomy", "Chemistry", "Molecular Biology", "Earth & Planetary Sciences",
    "Mathematics", "Statistics & Data Science", "Finance & Accounting", "Supply Chain Management",
    "Marketing & Strategy", "Management & Org Behavior", "Clinical Research", "Pharmacology",
    "Neuroscience", "Immunology", "Pathology", "Public Health", "History", "Philosophy",
    "Linguistics", "Economics", "Political Science", "Sociology", "Psychology", "Agronomy",
    "Environmental Engineering", "Forestry", "Constitutional Law", "Curriculum Studies",
    "Urban Policy", "Information Security", "Central Procurement", "Campus Facilities",
    "University IT", "Research Compliance", "Sponsored Projects", "Library Services",
    "Student Affairs", "Athletics Operations", "Campus Safety", "Fleet & Transit",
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

FIRST_NAMES = [
    "Aarav", "Priya", "Liam", "Sophia", "Noah", "Maya", "Ethan", "Olivia", "Rohan", "Ananya",
    "Lucas", "Emma", "Mason", "Neha", "Daniel", "Elena", "Aditya", "Chloe", "Benjamin", "Zoe",
    "Vikram", "Hannah", "Samuel", "Aria", "Kabir", "Grace", "Alexander", "Layla", "Ishaan", "Nora",
    "Mateo", "Riley", "Siddharth", "Lily", "Sebastian", "Hazel", "Arjun", "Aurora", "Jack", "Violet",
    "Dev", "Stella", "Owen", "Savannah", "Nikhil", "Claire", "Julian", "Skylar", "Karan", "Paisley",
    "Henry", "Everly", "Leo", "Anna", "Ryan", "Caroline", "Nathan", "Nova", "Caleb", "Genesis",
    "Isaac", "Emilia", "Andrew", "Kennedy", "Joshua", "Samantha", "Christopher", "Willow", "Dylan",
    "Kinsley", "Luke", "Naomi", "Gabriel", "Aaliyah", "Anthony", "Jaxon", "Sarah", "Lincoln",
    "Ariana", "Eli", "Allison", "Aaron", "Gabriella", "Charles", "Alice", "Thomas", "Madelyn",
    "Connor", "Cora", "Jeremiah", "Ruby", "Cameron", "Eva", "Josiah", "Serenity", "Adrian", "Autumn",
]

MIDDLE_NAMES = ["K.", "R.", "M.", "A.", "J.", "S.", "L.", "D.", "T.", "P.", ""]

LAST_NAMES = [
    "Sharma", "Patel", "Johnson", "Williams", "Reddy", "Chen", "Miller", "Davis", "Kulkarni", "Garcia",
    "Martinez", "Anderson", "Nair", "Taylor", "Thomas", "Moore", "Jackson", "Martin", "Lee", "Perez",
    "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
    "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green", "Adams",
    "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", "Gomez", "Phillips",
    "Evans", "Turner", "Diaz", "Parker", "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris",
    "Morales", "Murphy", "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", "Peterson", "Bailey",
    "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson", "Watson", "Brooks",
    "Chavez", "Wood", "James", "Bennett", "Gray", "Mendoza", "Ruiz", "Hughes", "Price", "Alvarez",
    "Castillo", "Sanders", "Myers", "Long", "Ross", "Foster", "Jimenez", "Powell", "Jenkins",
]

US_CITIES = [
    ("CA", "San Jose", "95112", 0.09375),
    ("CA", "San Francisco", "94105", 0.08625),
    ("CA", "Santa Cruz", "95064", 0.0925),
    ("TX", "Austin", "78701", 0.0825),
    ("TX", "Round Rock", "78682", 0.0825),
    ("NY", "New York", "10001", 0.08875),
    ("MA", "Boston", "02116", 0.0625),
    ("WA", "Seattle", "98109", 0.1025),
    ("IL", "Chicago", "60606", 0.1025),
    ("CO", "Denver", "80202", 0.0881),
    ("MD", "Bethesda", "20814", 0.0600),
    ("OR", "Portland", "97204", 0.0000),
    ("GA", "Atlanta", "30354", 0.0890),
    ("MO", "St. Louis", "63103", 0.0968),
]

INTL_CITIES = [
    ("GB", "London", "TW6 2GA", "GBP", 0.20, "VAT"),
    ("GB", "Oxford", "OX4 4DQ", "GBP", 0.20, "VAT"),
    ("CA", "Toronto", "M5J 1E6", "CAD", 0.13, "HST"),
    ("DE", "Munich", "80331", "EUR", 0.19, "VAT"),
]

AIRPORT_ROUTES = [
    ("SJC", "DEN", "Denver", "80202"),
    ("SFO", "JFK", "New York", "10001"),
    ("SFO", "BOS", "Boston", "02116"),
    ("SJC", "ORD", "Chicago", "60606"),
    ("SJC", "AUS", "Austin", "78701"),
    ("SFO", "SEA", "Seattle", "98109"),
    ("JFK", "LHR", "London", "TW6 2GA"),
    ("SFO", "YYZ", "Toronto", "M5J 1E6"),
]

US_HOLIDAYS = {
    date(2025, 11, 27), date(2025, 11, 28), date(2025, 12, 25), date(2026, 1, 1),
    date(2026, 1, 19), date(2026, 2, 16), date(2026, 5, 25), date(2026, 6, 19),
    date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 11), date(2026, 11, 26),
    date(2026, 11, 27), date(2026, 12, 25), date(2027, 1, 1),
}

PROCUREMENT_SPECS = [
    ("5047", "41116000", "ACCT_6110", "ACTV_LAB", "T7", 60.0, 2400.0, ["THERMO FISHER", "VWR INTL", "BIO-RAD LABS", "OXFORD NANOPORE"]),
    ("5169", "12352200", "ACCT_6110", "ACTV_LAB", "T7", 40.0, 1800.0, ["SIGMA-ALDRICH", "MILLIPORE", "FISHER SCIENTIFIC", "CAYMAN CHEM"]),
    ("7372", "43232100", "ACCT_6220", "ACTV_IT", "T7", 19.0, 1950.0, ["AWS CLOUD SERVICES", "GITHUB ENTERPRISE", "ADOBE SYSTEMS", "ZOOM VIDEO", "DATADOG INC"]),
    ("5045", "43211500", "ACCT_6410", "ACTV_CAP", "T7", 150.0, 3200.0, ["DELL TECHNOLOGIES", "CDW-G", "APPLE EDUCATION", "B&H PHOTO"]),
    ("5111", "44121600", "ACCT_6110", "ACTV_LAB", "L1", 12.0, 480.0, ["STAPLES BUSINESS", "ODP BUSINESS", "CAMPUS COPY & PRINT", "ULINE"]),
    ("5942", "55101500", "ACCT_6110", "ACTV_LAB", "L1", 18.0, 420.0, ["AMZN MKTP US*", "BOOKSHOP ACADEMIC", "SPRINGER NATURE"]),
    ("5732", "43211600", "ACCT_6410", "ACTV_CAP", "T7", 45.0, 2200.0, ["DIGI-KEY", "MOUSER ELECTRONICS", "NEWARK ELEMENT14"]),
    ("5812", "90101600", "ACCT_6510", "ACTV_TRV", "L1", 15.0, 650.0, ["SQ *BLUE BOTTLE", "PANERA CATERING", "TST*CAMPUS BISTRO"]),
    ("4814", "81112100", "ACCT_6220", "ACTV_IT", "L1", 35.0, 600.0, ["VERIZON WIRELESS", "AT&T MOBILITY", "COMCAST BUSINESS"]),
    ("5999", "44103100", "ACCT_6110", "ACTV_LAB", "L1", 10.0, 550.0, ["AMZN MKTP US*", "HOME DEPOT PRO", "GRAINGER"]),
    ("7399", "81141500", "ACCT_6220", "ACTV_IT", "L1", 50.0, 1500.0, ["FEDEX OFFICE", "UPS STORE", "SURVEYMONKEY"]),
]

AIRLINE_SPECS = [
    ("DELTA AIR LINES", "3058", "US", "Atlanta", "30354"),
    ("UNITED AIRLINES", "3000", "US", "Chicago", "60606"),
    ("BRITISH AIRWAYS", "3005", "GB", "London", "TW6 2GA"),
]

HOTEL_CHAINS = [
    ("MARRIOTT", "3509"),
    ("HILTON", "3504"),
    ("FAIRMONT", "3715"),
]

CAR_RENTAL_CHAINS = [
    ("HERTZ", "3357"),
    ("ENTERPRISE", "3405"),
]

CARD_MIX = [
    ("P-Card", False, 15000.0, 3500.0, 0.70),
    ("CTE Card", False, 20000.0, 5000.0, 0.25),
    ("Instant Card", True, 3500.0, 1500.0, 0.05),
]


def fmt_vcf(*cols: object) -> str:
    return "\t".join(str(c) for c in cols)


def luhn_card_number(prefix: str, seq: int) -> str:
    body = f"{prefix}{seq:0{15 - len(prefix)}d}"[:15]
    total = 0
    for idx, ch in enumerate(reversed(body)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    check = (10 - (total % 10)) % 10
    return body + str(check)


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in US_HOLIDAYS


def business_days_between(start_d: date, end_d: date) -> list[date]:
    days, cur = [], start_d
    while cur <= end_d:
        if is_business_day(cur):
            days.append(cur)
        cur += timedelta(days=1)
    return days


def round_penny_splits(total: float, pcts: list[float]) -> list[float]:
    raw = [round(total * p / 100.0, 2) for p in pcts[:-1]]
    raw.append(round(total - sum(raw), 2))
    return raw


@dataclass
class FundDef:
    code: str
    desc: str
    start_date: date
    end_date: date | None
    updated_at: str


@dataclass
class DeptDef:
    org_code: str
    org_name: str
    dept_name: str
    college_code: str
    college_name: str
    default_fund: str
    budget_usd: float
    approver_id: str | None
    updated_at: str


@dataclass
class SupplierDef:
    name: str
    mcc: str
    unspsc: str
    acct_code: str
    actv_code: str
    addendum_kind: str
    country: str
    city: str
    postal: str
    tax_rate: float
    tax_type: str
    currency: str
    low: float
    high: float
    weight: float


@dataclass
class PendingAllocation:
    report_id: str
    card: dict
    supp: SupplierDef
    txn_ref: str
    seq_num: str
    post_dt: date
    bill_amt: float
    card_num: str


class GlobalState:
    def __init__(self, seed: int):
        self.rng_people = random.Random(seed + 1)
        self.rng_org = random.Random(seed + 2)
        self.rng_supp = random.Random(seed + 3)
        self.rng_amt = random.Random(seed + 4)
        self.rng_date = random.Random(seed + 5)
        self.rng_defect = random.Random(seed + 6)
        self.rng_fx = random.Random(seed + 7)
        self.txn_seq = 0
        self.report_seq = 0
        self.ticket_seq = 0
        self.split_seq = 0
        self.card_seq = 100000
        self.emp_seq = 10000
        self.fx_rates = {"USD": 1.0, "GBP": 1.27, "CAD": 0.73, "EUR": 1.08}
        self.prev_balances: dict[str, float] = defaultdict(float)
        self.unallocated_manifest: list[PendingAllocation] = []

    def next_txn_ref(self) -> tuple[str, str]:
        self.txn_seq += 1
        return f"REF-{self.txn_seq:07d}", f"{1000 + (self.txn_seq % 9000):04d}"

    def next_report_id(self, yr: int) -> str:
        self.report_seq += 1
        return f"CRZ-{yr}-{self.report_seq:07d}"

    def next_ticket(self) -> str:
        self.ticket_seq += 1
        return f"TKT-{self.ticket_seq:07d}"

    def next_split_grp(self) -> str:
        self.split_seq += 1
        return f"SPLIT-{self.split_seq:06d}"

    def next_card_num(self) -> str:
        self.card_seq += 1
        return luhn_card_number("411199", self.card_seq)

    def next_emp_id(self) -> str:
        self.emp_seq += 1
        return f"EMP-{self.emp_seq:06d}"

    def step_fx(self) -> dict[str, float]:
        for c in ("GBP", "CAD", "EUR"):
            drift = self.rng_fx.uniform(-0.004, 0.004)
            self.fx_rates[c] = round(max(0.5, self.fx_rates[c] + drift), 4)
        return dict(self.fx_rates)


def build_funds_and_depts(gs: GlobalState, num_depts: int, base_ts: str) -> tuple[list[FundDef], list[DeptDef]]:
    funds = [
        FundDef("FUND_STATE_100", "State General Operating Fund", date(2025, 7, 1), None, base_ts),
        FundDef("FUND_ENDOW_310", "University Endowment Income", date(2025, 7, 1), None, base_ts),
        FundDef("FUND_AUX_400", "Auxiliary & Campus Services", date(2025, 7, 1), None, base_ts),
    ]
    num_grants = max(6, num_depts // 4)
    for g in range(1, num_grants + 1):
        end_dt = date(2026, 10, 31) if g % 7 == 0 else date(2027, 6, 30)
        funds.append(FundDef(f"FUND_GRANT_{200 + g}", f"Sponsored Research Grant #{200 + g}", date(2025, 7, 1), end_dt, base_ts))

    grant_codes = [f.code for f in funds if f.code.startswith("FUND_GRANT_")]
    depts: list[DeptDef] = []
    for i in range(num_depts):
        col_code, col_name = COLLEGE_TEMPLATES[i % len(COLLEGE_TEMPLATES)]
        base_name = DEPT_PREFIXES[i % len(DEPT_PREFIXES)]
        suffix = f" ({i // len(DEPT_PREFIXES) + 1})" if i >= len(DEPT_PREFIXES) else ""
        dept_name = f"{base_name}{suffix}"
        org_code = f"ORG_{col_code.split('_')[1]}_{i + 1:03d}"
        fund = gs.rng_org.choice(grant_codes + ["FUND_STATE_100", "FUND_AUX_400"])
        budget = round(gs.rng_org.uniform(95000.0, 950000.0), -2)
        depts.append(DeptDef(org_code, dept_name, dept_name[:40], col_code, col_name, fund, budget, None, base_ts))
    return funds, depts


def build_coa_rows(funds: list[FundDef], depts: list[DeptDef], static_ts: str) -> list[dict]:
    rows: list[dict] = []
    for f in funds:
        rows.append({
            "segment_type": "FUND", "segment_code": f.code, "segment_desc": f.desc,
            "dept_name": "", "college_code": "", "college_name": "", "university_name": "",
            "annual_budget_usd": "", "updated_at": f.updated_at,
        })
    for d in depts:
        rows.append({
            "segment_type": "ORGANIZATION", "segment_code": d.org_code, "segment_desc": d.org_name,
            "dept_name": d.dept_name, "college_code": d.college_code, "college_name": d.college_name,
            "university_name": UNIVERSITY_NAME, "annual_budget_usd": f"{d.budget_usd:.2f}", "updated_at": d.updated_at,
        })
    for seg_type, items in [("ACCOUNT", COA_ACCOUNTS), ("PROGRAM", COA_PROGRAMS), ("ACTIVITY", COA_ACTIVITIES), ("LOCATION", COA_LOCATIONS)]:
        for code, desc in items:
            rows.append({
                "segment_type": seg_type, "segment_code": code, "segment_desc": desc,
                "dept_name": "", "college_code": "", "college_name": "", "university_name": "",
                "annual_budget_usd": "", "updated_at": static_ts,
            })
    return rows


def write_coa_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def build_suppliers(gs: GlobalState, target_count: int) -> dict[str, list[SupplierDef]]:
    buckets: dict[str, list[SupplierDef]] = defaultdict(list)
    for city_info in US_CITIES + [(c, ci, p, r) for c, ci, p, _cur, r, _tt in INTL_CITIES]:
        country = city_info[0] if len(city_info[0]) == 2 and city_info[0] in ("GB", "CA", "DE") else "US"
        city, postal, tax_rate = city_info[1], city_info[2], city_info[3]
        curr = "CAD" if country == "CA" else ("GBP" if country == "GB" else ("EUR" if country == "DE" else "USD"))
        ttype = "HST" if country == "CA" else ("VAT" if country in ("GB", "DE") else "LODGING_TAX")
        for chain, mcc in HOTEL_CHAINS:
            buckets["LODGING"].append(SupplierDef(
                f"{chain} {city.upper()}", mcc, "90111500", "ACCT_6310", "ACTV_TRV", "T9",
                country, city, postal, max(tax_rate, 0.10), ttype, curr, 140.0, 850.0, 0.25,
            ))
        for chain, mcc in CAR_RENTAL_CHAINS:
            buckets["CAR_RENTAL"].append(SupplierDef(
                f"{chain} {city.upper()}", mcc, "78111808", "ACCT_6310", "ACTV_TRV", "T2",
                country, city, postal, max(tax_rate, 0.08),
                "RENTAL_TAX" if country == "US" else ttype, curr, 65.0, 420.0, 1.0,
            ))

    for nm, mcc, country, city, postal in AIRLINE_SPECS:
        curr = "GBP" if country == "GB" else "USD"
        ttype = "VAT" if country == "GB" else "AIR_TAX"
        buckets["TRAVEL_AIR"].append(SupplierDef(
            nm, mcc, "78111500", "ACCT_6310", "ACTV_TRV", "T14",
            country, city, postal, 0.075, ttype, curr, 220.0, 1650.0, 1.0,
        ))

    idx = 0
    while sum(len(v) for v in buckets.values()) < target_count:
        idx += 1
        mcc, unspsc, acct_code, actv_code, add_kind, low, high, bases = PROCUREMENT_SPECS[idx % len(PROCUREMENT_SPECS)]
        base = bases[idx % len(bases)]
        if base.endswith("*"):
            name = f"{base}{''.join(gs.rng_supp.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=5))}"
        elif idx <= len(PROCUREMENT_SPECS) * 4:
            name = base
        else:
            name = f"{base} #{idx}"

        if gs.rng_supp.random() < 0.08:
            country, city, postal, curr, trate, ttype = gs.rng_supp.choice(INTL_CITIES)
        else:
            _st, city, postal, trate = gs.rng_supp.choice(US_CITIES)
            country, curr, ttype = "US", "USD", ("NONE" if trate == 0.0 else "SALES_TAX")

        buckets["PROCUREMENT"].append(SupplierDef(
            name, mcc, unspsc, acct_code, actv_code, add_kind, country, city, postal,
            trate, ttype, curr, low, high, 1.0 / ((idx + 1) ** 0.85),
        ))
    return buckets


def build_employees_and_cards(gs: GlobalState, depts: list[DeptDef], num_cards: int, base_ts: str) -> tuple[list[dict], list[dict]]:
    employees, cards = [], []
    for d in depts:
        emp_id = gs.next_emp_id()
        fn, mn, ln = gs.rng_people.choice(FIRST_NAMES), gs.rng_people.choice(MIDDLE_NAMES), gs.rng_people.choice(LAST_NAMES)
        d.approver_id = emp_id
        employees.append({
            "employee_id": emp_id, "first_name": fn, "middle_name": mn, "last_name": ln,
            "email": f"{fn.lower()}.{ln.lower()}.{emp_id.split('-')[1]}@univ.edu",
            "org_code": d.org_code, "college_code": d.college_code,
            "default_fund": d.default_fund, "updated_at": base_ts, "active": True,
        })

    mix_weights = [w for *_, w in CARD_MIX]
    while len(cards) < num_cards:
        is_dept_card = gs.rng_people.random() < 0.04
        if is_dept_card:
            d = gs.rng_people.choice(depts)
            emp = next(e for e in employees if e["employee_id"] == d.approver_id)
        elif employees and gs.rng_people.random() < 0.12:
            emp = gs.rng_people.choice(employees)
        else:
            d = gs.rng_people.choice(depts)
            emp_id = gs.next_emp_id()
            fn, mn, ln = gs.rng_people.choice(FIRST_NAMES), gs.rng_people.choice(MIDDLE_NAMES), gs.rng_people.choice(LAST_NAMES)
            emp = {
                "employee_id": emp_id, "first_name": fn, "middle_name": mn, "last_name": ln,
                "email": f"{fn.lower()}.{ln.lower()}.{emp_id.split('-')[1]}@univ.edu",
                "org_code": d.org_code, "college_code": d.college_code,
                "default_fund": d.default_fund, "updated_at": base_ts, "active": True,
            }
            employees.append(emp)

        ctype, is_virt, clim, slim, _w = gs.rng_people.choices(CARD_MIX, weights=mix_weights, k=1)[0]
        r_status = gs.rng_people.random()
        status = "ACTIVE" if r_status < 0.94 else ("SUSPENDED" if r_status < 0.98 else "CLOSED")
        activity_w = 0.0 if gs.rng_people.random() < 0.20 else gs.rng_amt.paretovariate(1.6)
        cards.append({
            "card_number": gs.next_card_num(),
            "employee_id": emp["employee_id"],
            "org_code": emp["org_code"],
            "college_code": emp["college_code"],
            "default_fund": emp["default_fund"],
            "card_type_nm": ctype,
            "is_virtual_card": is_virt,
            "card_status": status,
            "credit_limit_usd": clim,
            "single_txn_limit_usd": slim,
            "updated_at": base_ts,
            "activity_weight": activity_w,
            "is_dept_card": is_dept_card,
        })
    return employees, cards


def realistic_amount(gs: GlobalState, low: float, high: float, limit: float) -> float:
    cap = min(high, limit * 0.96)
    if cap <= low:
        cap = max(low + 5.0, limit * 0.90)
    u = gs.rng_amt.betavariate(1.4, 4.5)
    raw = low + u * (cap - low)
    ending = gs.rng_amt.choice([0.00, 0.99, 0.95, 0.50, round(raw % 1, 2)])
    return round(min(cap, max(8.0, math.floor(raw) + ending)), 2)


def compute_tax(gs: GlobalState, bill_amt: float, supp: SupplierDef) -> tuple[float, str]:
    if supp.tax_rate == 0.0 or gs.rng_amt.random() < 0.12:
        return 0.00, ("NONE" if supp.tax_rate == 0.0 else "EXEMPT")
    return round(bill_amt * supp.tax_rate / (1.0 + supp.tax_rate), 2), supp.tax_type


def emit_addenda(
    gs: GlobalState, supp: SupplierDef, card_num: str, post_dt: date, txn_dt: date,
    txn_ref: str, seq_num: str, bill_amt: float, txn_tax: float, tax_type: str,
    route_override: tuple[str, str, str, str] | None = None, nights_override: int | None = None,
) -> list[str]:
    lines: list[str] = []
    abs_amt, abs_tax = abs(bill_amt), abs(txn_tax)
    sign = -1.0 if bill_amt < 0 else 1.0

    if supp.addendum_kind == "T7":
        n_items = 2 if abs_amt > 500 else 1
        net_total = round(abs_amt - abs_tax, 2)
        rem_net, rem_tax = net_total, abs_tax
        for seq in range(1, n_items + 1):
            if seq == n_items:
                qty, unit_cost, itax = 1, round(rem_net * sign, 2), round(rem_tax * sign, 2)
            else:
                qty = gs.rng_amt.randint(1, 5)
                unit_cost = round(round(net_total * 0.5, 2) / qty, 2)
                actual_net = round(unit_cost * qty, 2)
                itax = round(abs_tax * 0.5, 2)
                rem_net = round(rem_net - actual_net, 2)
                rem_tax = round(rem_tax - itax, 2)
                unit_cost, itax = round(unit_cost * sign, 2), round(itax * sign, 2)
            lines.append(fmt_vcf(
                "T7", card_num, post_dt.isoformat(), txn_ref, seq_num, seq,
                f"{supp.name} SKU-{100 + seq}", supp.unspsc, qty, f"{unit_cost:.2f}", f"{itax:.2f}", tax_type,
            ))
    elif supp.addendum_kind == "T9":
        nights = nights_override or gs.rng_amt.randint(2, 4)
        room_rate = round((abs_amt - abs_tax) / nights, 2)
        adj_tax = round((abs_amt - room_rate * nights) * sign, 2)
        lines.append(fmt_vcf(
            "T9", card_num, post_dt.isoformat(), txn_ref, seq_num, 1,
            supp.name, nights, f"{room_rate * sign:.2f}", f"{adj_tax:.2f}",
            tax_type, txn_dt.isoformat(), (txn_dt + timedelta(days=nights)).isoformat(), supp.city,
        ))
    elif supp.addendum_kind == "T2":
        days = nights_override or gs.rng_amt.randint(2, 5)
        daily_rate = round((abs_amt - abs_tax) / days, 2)
        adj_tax = round((abs_amt - daily_rate * days) * sign, 2)
        lines.append(fmt_vcf(
            "T2", card_num, post_dt.isoformat(), txn_ref, seq_num, 1,
            f"{supp.name} Midsize", days, f"{daily_rate * sign:.2f}", f"{adj_tax:.2f}",
            tax_type, txn_dt.isoformat(), (txn_dt + timedelta(days=days)).isoformat(), supp.city,
        ))
    elif supp.addendum_kind == "T14":
        orig, dest, _dcity, _dpost = route_override or gs.rng_amt.choice(AIRPORT_ROUTES)
        net_total = round(abs_amt - abs_tax, 2)
        leg1_fare, leg2_fare = round(net_total * 0.55, 2), round(net_total - round(net_total * 0.55, 2), 2)
        leg1_tax, leg2_tax = round(abs_tax * 0.55, 2), round(abs_tax - round(abs_tax * 0.55, 2), 2)
        ret_dt = txn_dt + timedelta(days=nights_override or 3)
        lines.append(fmt_vcf("T14", card_num, post_dt.isoformat(), txn_ref, seq_num, gs.next_ticket(), supp.name, orig, dest))
        lines.append(fmt_vcf("T15", card_num, post_dt.isoformat(), txn_ref, seq_num, 1, f"{supp.name} Leg 1 ({orig}->{dest})",
                             "ECONOMY", f"{leg1_fare * sign:.2f}", f"{leg1_tax * sign:.2f}", tax_type, txn_dt.isoformat(), txn_dt.isoformat(), orig, dest))
        lines.append(fmt_vcf("T15", card_num, post_dt.isoformat(), txn_ref, seq_num, 2, f"{supp.name} Leg 2 ({dest}->{orig})",
                             "ECONOMY", f"{leg2_fare * sign:.2f}", f"{leg2_tax * sign:.2f}", tax_type, ret_dt.isoformat(), ret_dt.isoformat(), dest, orig))
    return lines


def build_cruzfly_payload(
    gs: GlobalState, report_id: str, card: dict, dept_map: dict[str, DeptDef],
    supp: SupplierDef, txn_ref: str, seq_num: str, post_dt: date,
    bill_amt: float, card_num: str, defect_mode: str | None = None, force_sub_dt: date | None = None,
) -> list[str]:
    dept = dept_map[card["org_code"]]
    prog_code = "PROG_STDT" if card["card_type_nm"] == "Instant Card" else "PROG_RES"
    loc_code = "LOC_INTL" if supp.country != "US" else ("LOC_CONF" if supp.addendum_kind in ("T9", "T14") else "LOC_MAIN")
    fund_code = "BAD_FUND_999" if defect_mode == "BAD_FUND" else card["default_fund"]

    r_alloc = gs.rng_amt.random()
    if defect_mode == "BAD_SPLIT":
        allocs = [
            {"split_seq": 1, "fund_code": fund_code, "organization_code": card["org_code"], "account_code": supp.acct_code,
             "program_code": prog_code, "activity_code": supp.actv_code, "location_code": loc_code,
             "allocation_pct": 60.0, "allocated_amount_usd": round(bill_amt * 0.60, 2)},
            {"split_seq": 2, "fund_code": "FUND_STATE_100", "organization_code": card["org_code"], "account_code": supp.acct_code,
             "program_code": "PROG_INST", "activity_code": supp.actv_code, "location_code": loc_code,
             "allocation_pct": 30.0, "allocated_amount_usd": round(bill_amt * 0.30, 2)},
        ]
    elif r_alloc < 0.10:
        pcts = [33.33, 33.33, 33.34]
        amts = round_penny_splits(bill_amt, pcts)
        f_list = [fund_code, "FUND_STATE_100", "FUND_ENDOW_310"]
        allocs = [{
            "split_seq": s + 1, "fund_code": f_list[s], "organization_code": card["org_code"],
            "account_code": supp.acct_code, "program_code": prog_code, "activity_code": supp.actv_code,
            "location_code": loc_code, "allocation_pct": pcts[s], "allocated_amount_usd": amts[s],
        } for s in range(3)]
    elif r_alloc < 0.28:
        pcts = [60.0, 40.0]
        amts = round_penny_splits(bill_amt, pcts)
        allocs = [
            {"split_seq": 1, "fund_code": fund_code, "organization_code": card["org_code"], "account_code": supp.acct_code,
             "program_code": prog_code, "activity_code": supp.actv_code, "location_code": loc_code,
             "allocation_pct": 60.0, "allocated_amount_usd": amts[0]},
            {"split_seq": 2, "fund_code": "FUND_STATE_100", "organization_code": card["org_code"], "account_code": supp.acct_code,
             "program_code": "PROG_INST", "activity_code": supp.actv_code, "location_code": loc_code,
             "allocation_pct": 40.0, "allocated_amount_usd": amts[1]},
        ]
    else:
        allocs = [{
            "split_seq": 1, "fund_code": fund_code, "organization_code": card["org_code"], "account_code": supp.acct_code,
            "program_code": prog_code, "activity_code": supp.actv_code, "location_code": loc_code,
            "allocation_pct": 100.0, "allocated_amount_usd": bill_amt,
        }]

    sub_dt = force_sub_dt or (post_dt + timedelta(days=(-2 if defect_mode == "EARLY_REPORT" else gs.rng_date.randint(2, 30))))
    r_st = gs.rng_amt.random()
    status = "APPROVED" if r_st < 0.78 else ("SUBMITTED" if r_st < 0.90 else ("RETURNED" if r_st < 0.95 else "DRAFT"))
    if status == "DRAFT" and gs.rng_amt.random() < 0.30:
        allocs = []  # Draft report with unallocated FOAPAL

    out = [json.dumps({
        "expense_report_id": report_id, "employee_id": card["employee_id"], "approval_status": status,
        "approved_by": dept.approver_id, "submitted_at": f"{sub_dt.isoformat()}T16:30:00Z",
        "usbank_match_keys": {
            "account_number": card_num, "transaction_reference_number": txn_ref,
            "sequence_number": seq_num, "posting_date": post_dt.isoformat(),
        },
        "transaction_total_usd": bill_amt, "foapal_allocations": allocs,
    })]
    if status == "RETURNED" and allocs:
        resub_dt = sub_dt + timedelta(days=gs.rng_date.randint(2, 5))
        out.append(json.dumps({
            "expense_report_id": report_id, "employee_id": card["employee_id"], "approval_status": "APPROVED",
            "approved_by": dept.approver_id, "submitted_at": f"{resub_dt.isoformat()}T11:15:00Z",
            "usbank_match_keys": {
                "account_number": card_num, "transaction_reference_number": txn_ref,
                "sequence_number": seq_num, "posting_date": post_dt.isoformat(),
            },
            "transaction_total_usd": bill_amt, "foapal_allocations": allocs,
        }))
    return out


def generate_daily_stream(
    gs: GlobalState,
    batch_dir: Path,
    b_days: list[date],
    total_txns: int,
    employees: list[dict],
    cards: list[dict],
    depts: list[DeptDef],
    suppliers: dict[str, list[SupplierDef]],
    coa_rows: list[dict],
    file_seq_start: int,
    enabled_slugs: set[str],
    unallocated_rate: float = 0.08,
    inject_defects: bool = False,
    defect_rate: float = 0.05,
    record_unallocated: bool = False,
) -> tuple[int, int, float, int]:
    """Stream card-type-split VCF files + CruzFly NDJSON per business day."""
    batch_dir.mkdir(parents=True, exist_ok=True)
    write_coa_csv(batch_dir / "cruzfly_coa_segments.csv", coa_rows)

    dept_map = {d.org_code: d for d in depts}
    emp_map = {e["employee_id"]: e for e in employees}
    active_cards = [
        c for c in cards
        if c["card_status"] == "ACTIVE" and c["activity_weight"] > 0 and CARD_TYPE_SLUGS[c["card_type_nm"]] in enabled_slugs
    ]
    if not active_cards:
        return 0, 0, 0.0, 0
    card_weights = [c["activity_weight"] for c in active_cards]
    proc_weights = [s.weight for s in suppliers["PROCUREMENT"]]

    day_weights = [
        1.6 if d.month == 6 else (0.35 if ((d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 2)) else 1.0)
        for d in b_days
    ]
    w_sum = sum(day_weights)
    txns_per_day = [max(5, round(total_txns * w / w_sum)) for w in day_weights]

    prior_txns: list[tuple[dict, SupplierDef, float]] = []
    duplicate_pool: list[tuple[str, list[str], float]] = []
    cycle_spend: dict[str, float] = defaultdict(float)
    total_files, total_rows, total_spend, total_ndjson = 0, 0, 0.0, 0
    batch_end = b_days[-1]

    cards_by_slug = {
        slug: [c for c in cards if CARD_TYPE_SLUGS[c["card_type_nm"]] == slug]
        for slug in enabled_slugs
    }

    for day_idx, post_dt in enumerate(b_days):
        proc_dt = post_dt.strftime("%Y%m%d")
        cycle_id = post_dt.strftime("%Y-%m")
        cycle_start = post_dt.replace(day=1)
        cycle_end = (cycle_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        is_month_close = (day_idx == len(b_days) - 1) or (b_days[day_idx + 1].month != post_dt.month)
        fx = gs.step_fx()

        ndjson_path = batch_dir / f"cruzfly_expenses_{proc_dt}_180000.ndjson"
        v_handles, v_counts, v_sums, v_seqs = {}, {}, {}, {}

        for s_idx, slug in enumerate(sorted(enabled_slugs)):
            fseq = file_seq_start + day_idx * 10 + s_idx
            v_seqs[slug] = fseq
            v_counts[slug] = 0
            v_sums[slug] = 0.0
            vpath = batch_dir / f"usbank_{slug}_{proc_dt}_{CARD_TYPE_TIMES[slug]}.vcf"
            fh = vpath.open("w", encoding="utf-8")
            v_handles[slug] = fh
            total_files += 1

            fh.write(fmt_vcf("6", COMPANY_ID, f"{fseq:05d}", proc_dt, "00") + "\n")
            def _wh(line: str, s: str = slug) -> None:
                v_handles[s].write(line + "\n")
                v_counts[s] += 1

            _wh(fmt_vcf("T6", COMPANY_ID, UNIVERSITY_NAME, UNIVERSITY_TAX_ID))
            for d in depts:
                _wh(fmt_vcf("T10", d.org_code, COMPANY_ID, d.org_name, d.college_code))
            slug_emp_ids = {c["employee_id"] for c in cards_by_slug[slug]}
            for eid in sorted(slug_emp_ids):
                e = emp_map[eid]
                _wh(fmt_vcf("T4", e["employee_id"], e["first_name"], e["middle_name"], e["last_name"], e["email"], e["org_code"], e["updated_at"]))
            for c in cards_by_slug[slug]:
                _wh(fmt_vcf("T3", c["card_number"], c["employee_id"], c["card_type_nm"],
                            str(c["is_virtual_card"]).upper(), c["card_status"],
                            f"{c['credit_limit_usd']:.2f}", f"{c['single_txn_limit_usd']:.2f}", c["updated_at"]))
            _wh(fmt_vcf("T11", cycle_id, cycle_start.isoformat(), cycle_end.isoformat()))

        def wv(slug: str, line: str) -> None:
            v_handles[slug].write(line + "\n")
            v_counts[slug] += 1

        with ndjson_path.open("w", encoding="utf-8") as nf:
            if inject_defects and duplicate_pool:
                d_slug, dup_lines, dup_amt = duplicate_pool.pop(0)
                if d_slug in v_handles:
                    for dl in dup_lines:
                        wv(d_slug, dl)
                    v_sums[d_slug] += dup_amt

            n_day = txns_per_day[day_idx]
            i = 0
            while i < n_day:
                card = gs.rng_amt.choices(active_cards, weights=card_weights, k=1)[0]
                slug = CARD_TYPE_SLUGS[card["card_type_nm"]]
                is_trip = card["card_type_nm"] in ("CTE Card", "Instant Card") and gs.rng_amt.random() < 0.25
                is_split = card["card_type_nm"] == "P-Card" and gs.rng_amt.random() < 0.02

                if is_trip:
                    route = gs.rng_amt.choice(AIRPORT_ROUTES)
                    _o, _d, dest_city, _p = route
                    nights = gs.rng_amt.randint(2, 4)
                    txn_dt = post_dt - timedelta(days=gs.rng_date.randint(1, 3))
                    trip_rep_id = gs.next_report_id(post_dt.year)
                    air_s = gs.rng_supp.choice(suppliers["TRAVEL_AIR"])
                    hotel_s = next((h for h in suppliers["LODGING"] if h.city == dest_city), suppliers["LODGING"][0])
                    car_s = next((cr for cr in suppliers["CAR_RENTAL"] if cr.city == dest_city), suppliers["CAR_RENTAL"][0])
                    for supp in (air_s, hotel_s, car_s):
                        txn_ref, seq_num = gs.next_txn_ref()
                        bill_amt = realistic_amount(gs, supp.low, supp.high, card["single_txn_limit_usd"])
                        src_amt = round(bill_amt / fx[supp.currency], 2)
                        txn_tax, tax_type = compute_tax(gs, bill_amt, supp)
                        wv(slug, fmt_vcf("T5", card["card_number"], txn_ref, seq_num, post_dt.isoformat(), txn_dt.isoformat(),
                                         f"{src_amt:.2f}", supp.currency, f"{bill_amt:.2f}", "USD", f"{txn_tax:.2f}", tax_type,
                                         supp.name, supp.mcc, supp.country, supp.city, supp.postal, "ONLINE", ""))
                        for al in emit_addenda(gs, supp, card["card_number"], post_dt, txn_dt, txn_ref, seq_num,
                                               bill_amt, txn_tax, tax_type, route_override=route, nights_override=nights):
                            wv(slug, al)
                        cycle_spend[card["card_number"]] += bill_amt
                        v_sums[slug] += bill_amt
                        if (batch_end - post_dt).days >= 2 and gs.rng_date.random() >= unallocated_rate:
                            for nl in build_cruzfly_payload(gs, trip_rep_id, card, dept_map, supp, txn_ref, seq_num, post_dt, bill_amt, card["card_number"]):
                                nf.write(nl + "\n")
                                total_ndjson += 1
                        elif record_unallocated and len(gs.unallocated_manifest) < 250:
                            gs.unallocated_manifest.append(PendingAllocation(trip_rep_id, card, supp, txn_ref, seq_num, post_dt, bill_amt, card["card_number"]))
                    i += 3
                    continue

                if is_split:
                    supp = gs.rng_supp.choices(suppliers["PROCUREMENT"], weights=proc_weights, k=1)[0]
                    split_grp = gs.next_split_grp()
                    txn_dt = post_dt - timedelta(days=gs.rng_date.randint(1, 2))
                    for _ in range(2):
                        txn_ref, seq_num = gs.next_txn_ref()
                        bill_amt = round(card["single_txn_limit_usd"] * gs.rng_amt.uniform(0.88, 0.98), 2)
                        src_amt = round(bill_amt / fx[supp.currency], 2)
                        txn_tax, tax_type = compute_tax(gs, bill_amt, supp)
                        wv(slug, fmt_vcf("T5", card["card_number"], txn_ref, seq_num, post_dt.isoformat(), txn_dt.isoformat(),
                                         f"{src_amt:.2f}", supp.currency, f"{bill_amt:.2f}", "USD", f"{txn_tax:.2f}", tax_type,
                                         supp.name, supp.mcc, supp.country, supp.city, supp.postal, "ONLINE", split_grp))
                        for al in emit_addenda(gs, supp, card["card_number"], post_dt, txn_dt, txn_ref, seq_num, bill_amt, txn_tax, tax_type):
                            wv(slug, al)
                        cycle_spend[card["card_number"]] += bill_amt
                        v_sums[slug] += bill_amt
                    i += 2
                    continue

                is_refund = prior_txns and gs.rng_amt.random() < 0.03
                if is_refund:
                    card, supp, orig_amt = gs.rng_amt.choice(prior_txns)
                    slug = CARD_TYPE_SLUGS[card["card_type_nm"]]
                    bill_amt = -round(orig_amt * gs.rng_amt.uniform(0.5, 1.0), 2)
                else:
                    supp = gs.rng_supp.choices(suppliers["PROCUREMENT"], weights=proc_weights, k=1)[0]
                    bill_amt = realistic_amount(gs, supp.low, supp.high, card["single_txn_limit_usd"])
                    if len(prior_txns) < 500:
                        prior_txns.append((card, supp, bill_amt))

                txn_dt = post_dt - timedelta(days=gs.rng_date.randint(1, 3))
                if card["card_type_nm"] == "P-Card" and txn_dt.weekday() >= 5:
                    txn_dt -= timedelta(days=txn_dt.weekday() - 4)

                txn_ref, seq_num = gs.next_txn_ref()
                card_num, mcc, defect_mode = card["card_number"], supp.mcc, None

                if inject_defects and gs.rng_defect.random() < defect_rate:
                    defect_mode = gs.rng_defect.choice(["ORPHAN_CARD", "UNKNOWN_MCC", "LATE_TXN", "BAD_FUND", "BAD_SPLIT", "EARLY_REPORT", "DUP_TXN", "OVER_LIMIT"])
                    if defect_mode == "ORPHAN_CARD":
                        card_num = "4111990099999999"
                    elif defect_mode == "UNKNOWN_MCC":
                        mcc = "5998"
                    elif defect_mode == "LATE_TXN":
                        txn_dt = post_dt - timedelta(days=45)
                    elif defect_mode == "OVER_LIMIT" and not is_refund:
                        bill_amt = round(card["single_txn_limit_usd"] * 1.35, 2)

                src_amt = round(bill_amt / fx[supp.currency], 2)
                txn_tax, tax_type = compute_tax(gs, bill_amt, supp)
                t5_line = fmt_vcf("T5", card_num, txn_ref, seq_num, post_dt.isoformat(), txn_dt.isoformat(),
                                  f"{src_amt:.2f}", supp.currency, f"{bill_amt:.2f}", "USD", f"{txn_tax:.2f}", tax_type,
                                  supp.name, mcc, supp.country, supp.city, supp.postal, "ONLINE", "")
                wv(slug, t5_line)
                add_lines = emit_addenda(gs, supp, card_num, post_dt, txn_dt, txn_ref, seq_num, bill_amt, txn_tax, tax_type)
                for al in add_lines:
                    wv(slug, al)
                if defect_mode == "DUP_TXN":
                    duplicate_pool.append((slug, [t5_line] + add_lines, bill_amt))

                cycle_spend[card_num] += bill_amt
                v_sums[slug] += bill_amt

                days_since_post = (batch_end - post_dt).days
                should_emit_cf = ((days_since_post >= 2 and gs.rng_date.random() >= unallocated_rate)
                                  or defect_mode in ("BAD_FUND", "BAD_SPLIT", "EARLY_REPORT"))
                rep_id = gs.next_report_id(post_dt.year)
                if should_emit_cf:
                    for nl in build_cruzfly_payload(gs, rep_id, card, dept_map, supp, txn_ref, seq_num, post_dt, bill_amt, card_num, defect_mode):
                        nf.write(nl + "\n")
                        total_ndjson += 1
                elif record_unallocated and defect_mode is None and len(gs.unallocated_manifest) < 250:
                    gs.unallocated_manifest.append(PendingAllocation(rep_id, card, supp, txn_ref, seq_num, post_dt, bill_amt, card_num))
                i += 1

            for slug in sorted(enabled_slugs):
                if is_month_close:
                    for c in cards_by_slug[slug]:
                        cn = c["card_number"]
                        prev = gs.prev_balances[cn]
                        pmt = round(prev * 0.95, 2)
                        chg = round(cycle_spend[cn], 2)
                        end_bal = round(prev - pmt + chg, 2)
                        gs.prev_balances[cn] = end_bal
                        wv(slug, fmt_vcf("T1", cn, cycle_id, f"{prev:.2f}", f"{pmt:.2f}", f"{end_bal:.2f}", cycle_end.isoformat()))

                if inject_defects and day_idx == len(b_days) - 1 and slug == sorted(enabled_slugs)[0]:
                    wv(slug, fmt_vcf("T99", "UNKNOWN_CODE", "CORRUPT_PAYLOAD"))
                    wv(slug, fmt_vcf("T5", "4111990010000001", "REF-BROKEN"))
                    nf.write("{broken_json_payload: true\n")
                    v_sums[slug] += 123.45

                rep_sum = round(v_sums[slug], 2)
                v_handles[slug].write(fmt_vcf("7", COMPANY_ID, f"{v_seqs[slug]:05d}", proc_dt, "00", v_counts[slug], f"{rep_sum:.2f}") + "\n")
                v_handles[slug].close()
                total_rows += v_counts[slug]
                total_spend += rep_sum
            if is_month_close:
                cycle_spend.clear()

    return total_files, total_rows, total_spend, total_ndjson


def generate_late_data_batch(
    gs: GlobalState, batch_dir: Path, arrival_date: date,
    employees: list[dict], cards: list[dict], depts: list[DeptDef],
    suppliers: dict[str, list[SupplierDef]], coa_rows: list[dict], enabled_slugs: set[str],
) -> tuple[int, int, float, int]:
    """Emit delayed CruzFly allocations for earlier unallocated T5s + late-posting VCF transactions."""
    files, rows, spend, nd_cnt = generate_daily_stream(
        gs, batch_dir, [arrival_date], 40, employees, cards, depts, suppliers,
        coa_rows, file_seq_start=500, enabled_slugs=enabled_slugs,
        unallocated_rate=0.0, inject_defects=False,
    )
    dept_map = {d.org_code: d for d in depts}
    ndjson_path = batch_dir / f"cruzfly_expenses_{arrival_date.strftime('%Y%m%d')}_190000.ndjson"
    with ndjson_path.open("w", encoding="utf-8") as nf:
        for pend in gs.unallocated_manifest[:100]:
            for nl in build_cruzfly_payload(
                gs, pend.report_id, pend.card, dept_map, pend.supp, pend.txn_ref,
                pend.seq_num, pend.post_dt, pend.bill_amt, pend.card_num, force_sub_dt=arrival_date,
            ):
                nf.write(nl + "\n")
                nd_cnt += 1
    return files, rows, spend, nd_cnt


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate card-type-split University Credit Spend datasets.")
    parser.add_argument("--profile", choices=list(PROFILES), default="small")
    parser.add_argument("--batch", choices=["day1", "day2_scd", "day3_quality", "backfill", "late_data", "all"], default="all")
    parser.add_argument("--start-date", type=str, default=None, help="YYYY-MM-DD (used with --batch backfill)")
    parser.add_argument("--end-date", type=str, default=None, help="YYYY-MM-DD (used with --batch backfill)")
    parser.add_argument("--card-types", type=str, default="pcard,cte,instant", help="Comma-separated: pcard,cte,instant")
    parser.add_argument("--unallocated-rate", type=float, default=0.08)
    parser.add_argument("--defect-rate", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=BASE_DIR)
    args = parser.parse_args()

    enabled_slugs = {s.strip().lower() for s in args.card_types.split(",") if s.strip()}
    invalid = enabled_slugs - set(SLUG_TO_CARD_TYPE)
    if invalid:
        raise ValueError(f"Invalid --card-types {invalid}; choose from pcard, cte, instant")

    prof = PROFILES[args.profile]
    gs = GlobalState(args.seed)
    base_ts = "2026-11-01T08:00:00Z"

    funds, depts = build_funds_and_depts(gs, prof["depts"], base_ts)
    suppliers = build_suppliers(gs, prof["suppliers"])
    employees, cards = build_employees_and_cards(gs, depts, prof["cards"], base_ts)
    coa_d1 = build_coa_rows(funds, depts, base_ts)

    d1_end = date(2026, 11, 30)
    total_m = (d1_end.year * 12 + d1_end.month - 1) - (prof["months"] - 1)
    d1_start = date(total_m // 12, (total_m % 12) + 1, 1)
    d1_days = business_days_between(d1_start, d1_end)

    run_all = args.batch == "all"
    if run_all or args.batch in ("day1", "late_data", "day2_scd", "day3_quality"):
        f1, c1, s1, n1 = generate_daily_stream(
            gs, args.output_dir / "day1", d1_days, prof["txns"], employees, cards, depts,
            suppliers, coa_d1, file_seq_start=1, enabled_slugs=enabled_slugs,
            unallocated_rate=args.unallocated_rate, record_unallocated=True,
        )
        if run_all or args.batch == "day1":
            print(f"[{args.profile}] day1         : {f1} VCF files, {c1:,} rows, ${s1:,.2f}, {n1:,} CruzFly reports (unallocated pool={len(gs.unallocated_manifest)})")

    # Apply Day 2 SCD2 mutations
    scd_ts = "2026-12-10T09:30:00Z"
    funds[-1].desc += " [CLOSED]"
    funds[-1].updated_at = scd_ts
    depts[0].org_name += " & Robotics"
    depts[0].dept_name = depts[0].org_name[:40]
    depts[0].updated_at = scd_ts
    for d in depts[1:4]:
        d.budget_usd = round(d.budget_usd * 1.08, 2)
        d.updated_at = scd_ts
    depts.append(DeptDef("ORG_INF_NEW", "AI & Robotics Institute", "AI & Robotics", "COL_INF",
                         "School of Information & Data", "FUND_STATE_100", 420000.0, employees[0]["employee_id"], scd_ts))
    employees[0]["org_code"] = depts[1].org_code
    employees[0]["updated_at"] = scd_ts
    employees[1]["last_name"] = "Patel-Vance"
    employees[1]["email"] = f"{employees[1]['first_name'].lower()}.patel-vance@univ.edu"
    employees[1]["updated_at"] = scd_ts
    for c in cards[:4]:
        c["credit_limit_usd"] += 5000.0
        c["updated_at"] = scd_ts
    cards[4]["card_status"] = "SUSPENDED"
    cards[4]["updated_at"] = scd_ts
    cards[5]["card_status"] = "CLOSED"
    cards[5]["updated_at"] = scd_ts
    reissued = dict(cards[5])
    reissued["card_number"] = gs.next_card_num()
    reissued["card_status"] = "ACTIVE"
    reissued["updated_at"] = scd_ts
    cards.append(reissued)
    coa_d2 = build_coa_rows(funds, depts, base_ts)

    if run_all or args.batch == "day2_scd":
        d2_days = business_days_between(date(2026, 12, 1), date(2026, 12, 10))
        f2, c2, s2, n2 = generate_daily_stream(
            gs, args.output_dir / "day2_scd", d2_days, max(200, prof["txns"] // 5),
            employees, cards, depts, suppliers, coa_d2, file_seq_start=1000,
            enabled_slugs=enabled_slugs, unallocated_rate=args.unallocated_rate,
        )
        print(f"[{args.profile}] day2_scd     : {f2} VCF files, {c2:,} rows, ${s2:,.2f}, {n2:,} CruzFly reports")

    if run_all or args.batch == "day3_quality":
        d3_days = business_days_between(date(2026, 12, 11), date(2026, 12, 15))
        f3, c3, s3, n3 = generate_daily_stream(
            gs, args.output_dir / "day3_quality", d3_days, max(100, prof["txns"] // 15),
            employees, cards, depts, suppliers, coa_d2, file_seq_start=2000,
            enabled_slugs=enabled_slugs, unallocated_rate=args.unallocated_rate,
            inject_defects=True, defect_rate=args.defect_rate,
        )
        print(f"[{args.profile}] day3_quality : {f3} VCF files, {c3:,} rows, ${s3:,.2f} TRL, {n3:,} CruzFly reports")

    if run_all or args.batch == "late_data":
        fl, cl, sl, nl = generate_late_data_batch(
            gs, args.output_dir / "late_data", date(2026, 12, 16),
            employees, cards, depts, suppliers, coa_d2, enabled_slugs,
        )
        print(f"[{args.profile}] late_data    : {fl} VCF files, {cl:,} rows, ${sl:,.2f}, {nl:,} CruzFly reports (incl. delayed allocations)")

    if args.batch == "backfill":
        bs = datetime.strptime(args.start_date, "%Y-%m-%d").date() if args.start_date else date(2026, 10, 1)
        be = datetime.strptime(args.end_date, "%Y-%m-%d").date() if args.end_date else date(2026, 10, 7)
        bdays = business_days_between(bs, be)
        fb, cb, sb, nb = generate_daily_stream(
            gs, args.output_dir / "backfill", bdays, max(150, prof["txns"] // 4),
            employees, cards, depts, suppliers, coa_d1, file_seq_start=3000,
            enabled_slugs=enabled_slugs, unallocated_rate=args.unallocated_rate,
        )
        print(f"[{args.profile}] backfill     : {fb} VCF files ({bs}..{be}), {cb:,} rows, ${sb:,.2f}, {nb:,} CruzFly reports")


if __name__ == "__main__":
    main()
