-- ============================================================================
-- 03_snowpark_vcf_parser_streams_tasks.sql
-- Stream + Snowpark Python Stored Procedure + Task to route U.S. Bank VCF 4.0
-- record codes (6/7 Set, T1, T2, T3, T4, T5, T6, T7, T9, T10, T11, T14, T15),
-- validate Set sequence & control totals, and quarantine malformed lines.
-- ============================================================================

USE ROLE UNIV_LOADER_ROLE;
USE DATABASE UNIV_SPEND_DEV;
USE SCHEMA RAW;
USE WAREHOUSE INGEST_WH;

CREATE STREAM IF NOT EXISTS UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES
  ON TABLE UNIV_SPEND_DEV.RAW.USBANK_VCF_RAW_LINES
  APPEND_ONLY = TRUE;

CREATE OR REPLACE PROCEDURE UNIV_SPEND_DEV.RAW.SP_PARSE_VCF_BATCH()
RETURNS VARCHAR
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('snowflake-snowpark-python')
HANDLER = 'run'
AS
$$
from collections import defaultdict
from decimal import Decimal, InvalidOperation

EXPECTED_COLS = {
    "6": 5, "7": 7,
    "T6": 4, "T10": 5, "T4": 8, "T3": 9, "T11": 4, "T1": 7,
    "T5": 19, "T7": 12, "T9": 14, "T2": 14, "T14": 9, "T15": 15,
}

TABLE_COLS = {
    "USBANK_VCF_T6_COMPANY": ["COMPANY_ID", "UNIVERSITY_NAME", "TAX_ID", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T10_ORG": ["ORG_CODE", "COMPANY_ID", "ORG_NAME", "COLLEGE_CODE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T4_CARDHOLDERS": ["EMPLOYEE_ID", "FIRST_NAME", "MIDDLE_NAME", "LAST_NAME", "EMAIL", "ORG_CODE", "SOURCE_UPDATED_AT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T3_ACCOUNTS": ["CARD_NUMBER", "EMPLOYEE_ID", "CARD_TYPE_NM", "IS_VIRTUAL_CARD", "CARD_STATUS", "CREDIT_LIMIT_USD", "SINGLE_TXN_LIMIT_USD", "SOURCE_UPDATED_AT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T11_PERIOD": ["PERIOD", "BILLING_START_DATE", "BILLING_END_DATE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T1_BALANCES": ["CARD_NUMBER", "PERIOD", "PREV_BALANCE_USD", "PAYMENT_AMOUNT_USD", "ENDING_BALANCE_USD", "AS_OF_DATE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T5_TRANSACTIONS": [
        "ACCOUNT_NUMBER", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "POSTING_DATE", "TRANSACTION_DATE",
        "SOURCE_AMOUNT", "SOURCE_CURRENCY", "BILLING_AMOUNT", "CURRENCY_CODE", "TAX_AMOUNT", "TAX_TYPE",
        "SUPPLIER_NM", "MCC_CODE", "COUNTRY_CODE", "MERCHANT_CITY", "MERCHANT_POSTAL_CODE",
        "PAYMENT_CHANNEL", "SPLIT_TXN_GROUP", "SOURCE_FILE", "FILE_ROW_NUMBER",
    ],
    "USBANK_VCF_T7_LINE_ITEMS": ["ACCOUNT_NUMBER", "POSTING_DATE", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "ITEM_SEQUENCE_NUM", "DETAIL_DESC", "COMMODITY_CODE", "QUANTITY", "UNIT_COST_USD", "TAX_AMOUNT", "TAX_TYPE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T9_LODGING": ["ACCOUNT_NUMBER", "POSTING_DATE", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "ITEM_SEQUENCE_NUM", "PROPERTY_DESC", "NIGHTS", "ROOM_RATE_USD", "TAX_AMOUNT", "TAX_TYPE", "CHECK_IN_DATE", "CHECK_OUT_DATE", "CITY_NAME", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T2_CAR_RENTAL": ["ACCOUNT_NUMBER", "POSTING_DATE", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "ITEM_SEQUENCE_NUM", "RENTAL_DESC", "RENTAL_DAYS", "DAILY_RATE_USD", "TAX_AMOUNT", "TAX_TYPE", "PICKUP_DATE", "RETURN_DATE", "PICKUP_CITY", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T14_ITINERARY": ["ACCOUNT_NUMBER", "POSTING_DATE", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "TICKET_NUMBER", "CARRIER_NM", "ORIGIN_AIRPORT", "DEST_AIRPORT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    "USBANK_VCF_T15_ITINERARY_LEGS": ["ACCOUNT_NUMBER", "POSTING_DATE", "TRANSACTION_REFERENCE_NUMBER", "SEQUENCE_NUMBER", "LEG_SEQUENCE_NUM", "LEG_DESC", "CABIN_CLASS", "LEG_FARE_USD", "TAX_AMOUNT", "TAX_TYPE", "DEPART_DATE", "ARRIVE_DATE", "ORIGIN_AIRPORT", "DEST_AIRPORT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
}


def _dec(val: str):
    try:
        return Decimal(val).quantize(Decimal("0.01")) if val not in (None, "") else None
    except (InvalidOperation, ValueError):
        return None


def _safe_int(val: str):
    try:
        return int(val) if val not in (None, "") else None
    except (TypeError, ValueError):
        return None


def run(session) -> str:
    rows = session.table("UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES").select(
        "SOURCE_FILE", "FILE_ROW_NUMBER", "RAW_LINE"
    ).collect()
    if not rows:
        return "NO_NEW_VCF_ROWS"

    buckets = defaultdict(list)
    quarantine = []
    stats = defaultdict(lambda: {
        "company_id": None, "seq_num": None, "proc_date": None,
        "expected_cnt": None, "reported_sum": None,
        "parsed_cnt": 0, "quarantined_cnt": 0, "computed_sum": Decimal("0.00"),
    })

    for r in rows:
        src, row_num, raw = r["SOURCE_FILE"], r["FILE_ROW_NUMBER"], r["RAW_LINE"] or ""
        p = raw.split("\t")
        code = p[0].strip() if p else ""

        if code not in EXPECTED_COLS:
            quarantine.append((src, row_num, code[:30], f"UNKNOWN_APP_CODE:{code}", raw))
            stats[src]["quarantined_cnt"] += 1
            continue
        if len(p) < EXPECTED_COLS[code]:
            quarantine.append((src, row_num, code, f"COLUMN_COUNT_MISMATCH: expected {EXPECTED_COLS[code]}, got {len(p)}", raw))
            stats[src]["quarantined_cnt"] += 1
            continue

        if code == "6":
            stats[src]["company_id"] = p[1]
            stats[src]["seq_num"] = _safe_int(p[2])
            stats[src]["proc_date"] = p[3]
        elif code == "7":
            stats[src]["expected_cnt"] = _safe_int(p[5])
            stats[src]["reported_sum"] = _dec(p[6])
        elif code == "T6":
            buckets["USBANK_VCF_T6_COMPANY"].append((p[1], p[2], p[3], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T10":
            buckets["USBANK_VCF_T10_ORG"].append((p[1], p[2], p[3], p[4], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T4":
            buckets["USBANK_VCF_T4_CARDHOLDERS"].append((p[1], p[2], p[3], p[4], p[5], p[6], p[7], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T3":
            buckets["USBANK_VCF_T3_ACCOUNTS"].append((p[1], p[2], p[3], p[4].upper() == "TRUE", p[5], _dec(p[6]), _dec(p[7]), p[8], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T11":
            buckets["USBANK_VCF_T11_PERIOD"].append((p[1], p[2], p[3], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T1":
            buckets["USBANK_VCF_T1_BALANCES"].append((p[1], p[2], _dec(p[3]), _dec(p[4]), _dec(p[5]), p[6], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T5":
            bill_amt = _dec(p[8])
            if bill_amt is None:
                quarantine.append((src, row_num, code, "INVALID_BILLING_AMOUNT", raw))
                stats[src]["quarantined_cnt"] += 1
                continue
            buckets["USBANK_VCF_T5_TRANSACTIONS"].append((
                p[1], p[2], p[3], p[4], p[5], _dec(p[6]), p[7], bill_amt, p[9], _dec(p[10]), p[11],
                p[12], p[13], p[14], p[15], p[16], p[17], p[18], src, row_num
            ))
            stats[src]["parsed_cnt"] += 1
            stats[src]["computed_sum"] += bill_amt
        elif code == "T7":
            buckets["USBANK_VCF_T7_LINE_ITEMS"].append((p[1], p[2], p[3], p[4], int(p[5]), p[6], p[7], _dec(p[8]), _dec(p[9]), _dec(p[10]), p[11], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T9":
            buckets["USBANK_VCF_T9_LODGING"].append((p[1], p[2], p[3], p[4], int(p[5]), p[6], _dec(p[7]), _dec(p[8]), _dec(p[9]), p[10], p[11], p[12], p[13], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T2":
            buckets["USBANK_VCF_T2_CAR_RENTAL"].append((p[1], p[2], p[3], p[4], int(p[5]), p[6], _dec(p[7]), _dec(p[8]), _dec(p[9]), p[10], p[11], p[12], p[13], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T14":
            buckets["USBANK_VCF_T14_ITINERARY"].append((p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], src, row_num))
            stats[src]["parsed_cnt"] += 1
        elif code == "T15":
            buckets["USBANK_VCF_T15_ITINERARY_LEGS"].append((p[1], p[2], p[3], p[4], int(p[5]), p[6], p[7], _dec(p[8]), _dec(p[9]), p[10], p[11], p[12], p[13], p[14], src, row_num))
            stats[src]["parsed_cnt"] += 1

    for tbl, recs in buckets.items():
        if recs:
            session.create_dataframe(recs, schema=TABLE_COLS[tbl]).write.mode("append").save_as_table(f"UNIV_SPEND_DEV.RAW.{tbl}", column_order="name")

    if quarantine:
        session.create_dataframe(
            quarantine,
            schema=["SOURCE_FILE", "FILE_ROW_NUMBER", "RECORD_TYPE", "ERROR_REASON", "RAW_LINE"],
        ).write.mode("append").save_as_table("UNIV_SPEND_DEV.RAW.DLQ_VCF_QUARANTINE", column_order="name")

    audit = []
    for src, st in stats.items():
        comp = st["computed_sum"].quantize(Decimal("0.01"))
        rep = st["reported_sum"].quantize(Decimal("0.01")) if st["reported_sum"] is not None else None
        status = "MATCH" if (st["quarantined_cnt"] == 0 and st["expected_cnt"] == st["parsed_cnt"] and rep == comp) else "MISMATCH_OR_QUARANTINE"
        audit.append((src, st["company_id"], st["seq_num"], st["proc_date"], st["expected_cnt"], st["parsed_cnt"], st["quarantined_cnt"], rep, comp, status))

    if audit:
        session.create_dataframe(
            audit,
            schema=["SOURCE_FILE", "COMPANY_ID", "SET_SEQUENCE_NUM", "PROCESSING_DATE", "EXPECTED_DATA_RECORDS", "PARSED_DATA_RECORDS", "QUARANTINED_RECORDS", "REPORTED_T5_SPEND_USD", "COMPUTED_T5_SPEND_USD", "RECONCILIATION_STATUS"],
        ).write.mode("append").save_as_table("UNIV_SPEND_DEV.RAW.CTRL_BATCH_AUDIT", column_order="name")

    return f"PARSED={sum(len(v) for v in buckets.values())}, QUARANTINED={len(quarantine)}, FILES={len(audit)}"
$$;

-- Parent Task: poll S3 stage every 1 minute and load any new .vcf files (COPY INTO tracks loaded files automatically)
CREATE OR REPLACE TASK UNIV_SPEND_DEV.RAW.TSK_COPY_FROM_S3
  WAREHOUSE = INGEST_WH
  SCHEDULE = '1 MINUTE'
AS
  COPY INTO UNIV_SPEND_DEV.RAW.USBANK_VCF_RAW_LINES (RAW_LINE, SOURCE_FILE, FILE_ROW_NUMBER)
  FROM (
    SELECT $1, METADATA$FILENAME, METADATA$FILE_ROW_NUMBER
    FROM @UNIV_SPEND_DEV.RAW.STG_S3_LANDING
  )
  PATTERN = '.*\.vcf$'
  FILE_FORMAT = (FORMAT_NAME = 'UNIV_SPEND_DEV.RAW.FF_VCF_RAW_LINE')
  ON_ERROR = 'CONTINUE';

-- Child Task: runs right after TSK_COPY_FROM_S3 whenever the Stream has new rows
CREATE OR REPLACE TASK UNIV_SPEND_DEV.RAW.TSK_PARSE_VCF_STREAM
  WAREHOUSE = INGEST_WH
  AFTER UNIV_SPEND_DEV.RAW.TSK_COPY_FROM_S3
  WHEN SYSTEM$STREAM_HAS_DATA('UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES')
AS
  CALL UNIV_SPEND_DEV.RAW.SP_PARSE_VCF_BATCH();

-- Resume child task first, then root task
ALTER TASK UNIV_SPEND_DEV.RAW.TSK_PARSE_VCF_STREAM RESUME;
ALTER TASK UNIV_SPEND_DEV.RAW.TSK_COPY_FROM_S3 RESUME;
