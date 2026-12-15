-- ============================================================================
-- 03_snowpark_vcf_parser_streams_tasks.sql
-- Stream + Snowpark Python Stored Procedure + Serverless/WH Task to parse
-- tab-delimited U.S. Bank VCF lines by application/record type code, validate
-- HDR/TRL control totals, and quarantine malformed or unknown record types.
-- ============================================================================

USE ROLE UNIV_LOADER_ROLE;
USE DATABASE UNIV_SPEND_DEV;
USE SCHEMA RAW;
USE WAREHOUSE INGEST_WH;

-- 1. Append-only Stream on Raw VCF Landing Table
CREATE STREAM IF NOT EXISTS UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES
  ON TABLE UNIV_SPEND_DEV.RAW.VCF_RAW_LINES
  APPEND_ONLY = TRUE;

-- 2. Snowpark Python Stored Procedure: Application-Code Router & Audit Gate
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
    "HDR": 5,
    "T6": 4,
    "T10": 6,
    "T4": 8,
    "T3": 8,
    "T11": 4,
    "T1": 7,
    "T5": 11,
    "T7": 7,
    "TRL": 4,
}


def _to_dec(val: str):
    try:
        return float(Decimal(val)) if val not in (None, "") else None
    except (InvalidOperation, ValueError):
        return None


def run(session) -> str:
    stream_df = session.table("UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES")
    rows = stream_df.select("SOURCE_FILE", "FILE_ROW_NUMBER", "RAW_LINE").collect()

    if not rows:
        return "NO_NEW_VCF_ROWS"

    buckets = defaultdict(list)
    quarantine = []
    file_stats = defaultdict(lambda: {
        "file_id": None,
        "file_date": None,
        "expected_count": None,
        "reported_sum": None,
        "parsed_count": 0,
        "quarantined_count": 0,
        "computed_t5_sum": 0.0,
    })

    for r in rows:
        src = r["SOURCE_FILE"]
        row_num = r["FILE_ROW_NUMBER"]
        raw = r["RAW_LINE"] or ""
        parts = raw.split("\t")
        rec_type = parts[0].strip() if parts else ""

        if rec_type not in EXPECTED_COLS:
            quarantine.append((src, row_num, rec_type[:30], f"UNKNOWN_APP_CODE:{rec_type}", raw))
            file_stats[src]["quarantined_count"] += 1
            continue

        if len(parts) < EXPECTED_COLS[rec_type]:
            quarantine.append((
                src, row_num, rec_type,
                f"COLUMN_COUNT_MISMATCH: expected {EXPECTED_COLS[rec_type]}, got {len(parts)}",
                raw,
            ))
            file_stats[src]["quarantined_count"] += 1
            continue

        if rec_type == "HDR":
            file_stats[src]["file_id"] = parts[1]
            file_stats[src]["file_date"] = parts[2]
        elif rec_type == "TRL":
            file_stats[src]["file_id"] = file_stats[src]["file_id"] or parts[1]
            file_stats[src]["expected_count"] = int(parts[2])
            file_stats[src]["reported_sum"] = _to_dec(parts[3])
        elif rec_type == "T6":
            buckets["RAW_T6_COMPANY"].append((parts[1], parts[2], parts[3], src, row_num))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T10":
            buckets["RAW_T10_ORG"].append((parts[1], parts[2], parts[3], parts[4], parts[5], src, row_num))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T4":
            buckets["RAW_T4_CARDHOLDERS"].append((
                parts[1], parts[2], parts[3], parts[4], parts[5], parts[6], parts[7], src, row_num
            ))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T3":
            buckets["RAW_T3_ACCOUNTS"].append((
                parts[1], parts[2], parts[3], parts[4], _to_dec(parts[5]), parts[6], parts[7], src, row_num
            ))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T11":
            buckets["RAW_T11_CYCLES"].append((parts[1], parts[2], parts[3], src, row_num))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T1":
            buckets["RAW_T1_BALANCES"].append((
                parts[1], parts[2], _to_dec(parts[3]), _to_dec(parts[4]), _to_dec(parts[5]), parts[6], src, row_num
            ))
            file_stats[src]["parsed_count"] += 1
        elif rec_type == "T5":
            amt = _to_dec(parts[5])
            if amt is None:
                quarantine.append((src, row_num, rec_type, "INVALID_BILLING_AMOUNT", raw))
                file_stats[src]["quarantined_count"] += 1
                continue
            buckets["RAW_T5_TRANSACTIONS"].append((
                parts[1], parts[2], parts[3], parts[4], amt, parts[6],
                parts[7], parts[8], parts[9], parts[10], src, row_num
            ))
            file_stats[src]["parsed_count"] += 1
            file_stats[src]["computed_t5_sum"] += amt
        elif rec_type == "T7":
            buckets["RAW_T7_LINE_ITEMS"].append((
                parts[1], int(parts[2]), parts[3], _to_dec(parts[4]), _to_dec(parts[5]), _to_dec(parts[6]), src, row_num
            ))
            file_stats[src]["parsed_count"] += 1

    table_cols = {
        "RAW_T6_COMPANY": ["COMPANY_ID", "UNIVERSITY_NAME", "TAX_ID", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T10_ORG": ["ORG_CODE", "COMPANY_ID", "ORG_NAME", "COLLEGE_CODE", "FOAPAL_DEFAULT_KEY", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T4_CARDHOLDERS": ["CARDHOLDER_ID", "CARDHOLDER_TYPE", "FIRST_NAME", "LAST_NAME", "EMAIL", "ORG_CODE", "SOURCE_UPDATED_AT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T3_ACCOUNTS": ["CARD_TOKEN", "CARDHOLDER_ID", "MASKED_PAN", "CARD_STATUS", "CREDIT_LIMIT_USD", "FOAPAL_KEY", "SOURCE_UPDATED_AT", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T11_CYCLES": ["CYCLE_ID", "CYCLE_START_DATE", "CYCLE_END_DATE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T1_BALANCES": ["CARD_TOKEN", "CYCLE_ID", "PREV_BALANCE_USD", "PAYMENT_AMOUNT_USD", "ENDING_BALANCE_USD", "AS_OF_DATE", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T5_TRANSACTIONS": ["TXN_ID", "CARD_TOKEN", "POSTING_DATE", "TXN_DATE", "BILLING_AMOUNT_USD", "CURRENCY", "MERCHANT_NAME", "MCC_CODE", "FOAPAL_OVERRIDE_KEY", "SPLIT_TXN_GROUP", "SOURCE_FILE", "FILE_ROW_NUMBER"],
        "RAW_T7_LINE_ITEMS": ["TXN_ID", "LINE_SEQ", "ITEM_DESC", "QUANTITY", "UNIT_COST_USD", "TAX_AMOUNT_USD", "SOURCE_FILE", "FILE_ROW_NUMBER"],
    }

    for tbl, recs in buckets.items():
        if recs:
            df = session.create_dataframe(recs, schema=table_cols[tbl])
            df.write.mode("append").save_as_table(f"UNIV_SPEND_DEV.RAW.{tbl}")

    if quarantine:
        q_df = session.create_dataframe(
            quarantine,
            schema=["SOURCE_FILE", "FILE_ROW_NUMBER", "RECORD_TYPE", "ERROR_REASON", "RAW_LINE"],
        )
        q_df.write.mode("append").save_as_table("UNIV_SPEND_DEV.RAW.VCF_QUARANTINE")

    audit_rows = []
    for src, st in file_stats.items():
        computed_sum = round(st["computed_t5_sum"], 2)
        reported_sum = round(st["reported_sum"], 2) if st["reported_sum"] is not None else None
        status = (
            "MATCH"
            if (
                st["quarantined_count"] == 0
                and st["expected_count"] == st["parsed_count"]
                and reported_sum == computed_sum
            )
            else "MISMATCH_OR_QUARANTINE"
        )
        audit_rows.append((
            src, st["file_id"], st["file_date"],
            st["expected_count"], st["parsed_count"], st["quarantined_count"],
            reported_sum, computed_sum, status,
        ))

    if audit_rows:
        a_df = session.create_dataframe(
            audit_rows,
            schema=[
                "SOURCE_FILE", "FILE_ID", "FILE_DATE",
                "EXPECTED_DATA_RECORDS", "PARSED_DATA_RECORDS", "QUARANTINED_RECORDS",
                "REPORTED_T5_SPEND_USD", "COMPUTED_T5_SPEND_USD", "RECONCILIATION_STATUS",
            ],
        )
        a_df.write.mode("append").save_as_table("UNIV_SPEND_DEV.RAW.BATCH_CONTROL_AUDIT")

    return f"PARSED={sum(len(v) for v in buckets.values())}, QUARANTINED={len(quarantine)}, FILES={len(audit_rows)}"
$$;

-- 3. Automated Task triggered only when Stream has unconsumed VCF lines
CREATE OR REPLACE TASK UNIV_SPEND_DEV.RAW.TSK_PARSE_VCF_STREAM
  WAREHOUSE = INGEST_WH
  SCHEDULE = '1 MINUTE'
  WHEN SYSTEM$STREAM_HAS_DATA('UNIV_SPEND_DEV.RAW.STR_VCF_RAW_LINES')
AS
  CALL UNIV_SPEND_DEV.RAW.SP_PARSE_VCF_BATCH();

-- Note: Resume task when running live automated drops (suspend to save credits when idle)
-- ALTER TASK UNIV_SPEND_DEV.RAW.TSK_PARSE_VCF_STREAM RESUME;
