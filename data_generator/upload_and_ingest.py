"""Upload U.S. Bank VCF (.vcf), CruzFly (.ndjson), & COA Master (.csv) to S3 or Internal Stage and load RAW."""

from __future__ import annotations

import argparse        ## Helps run the python file with argumets from the command line
import os         ## interact with the os / 
from pathlib import Path

import boto3
import snowflake.connector
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

ROOT_DIR = Path(__file__).resolve().parent / "output"


def _find_batch_files(batch_dir: Path) -> tuple[Path, Path, Path]:
    vcf = sorted(batch_dir.glob("*.vcf"))[0]
    ndjson = sorted(batch_dir.glob("*.ndjson"))[0]
    coa = batch_dir / "cruzfly_coa_segments.csv"
    return vcf, ndjson, coa


def upload_to_s3(files: tuple[Path, Path, Path], batch_name: str, bucket: str, prefix: str, region: str) -> None:
    s3 = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
    )
    for fpath in files:
        key = f"{prefix.strip('/')}/{batch_name}/{fpath.name}"
        s3.upload_file(str(fpath), bucket, key)
        print(f"Uploaded s3://{bucket}/{key}")


def run_snowflake_load(batch_dir: Path, batch_name: str, env: str, mode: str) -> None:
    db = f"UNIV_SPEND_{env.upper()}"
    vcf, ndjson, coa = _find_batch_files(batch_dir)

    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_LOADER_ROLE", "UNIV_LOADER_ROLE"),
        warehouse=os.environ.get("SNOWFLAKE_INGEST_WH", "INGEST_WH"),
        database=db,
        schema="RAW",
    )
    cur = conn.cursor()
    try:
        if mode == "s3":
            upload_to_s3(
                (vcf, ndjson, coa),
                batch_name,
                os.environ["AWS_S3_BUCKET"],
                os.environ.get("AWS_S3_PREFIX", "usbank/vcf"),
                os.environ.get("AWS_REGION", "us-east-1"),
            )
            stage_base = f"@{db}.RAW.STG_S3_LANDING/{batch_name}"
        else:
            for fpath in (vcf, ndjson, coa):
                cur.execute(
                    f"PUT 'file://{fpath.as_posix()}' @{db}.RAW.STG_INTERNAL_LANDING/{batch_name}/ "
                    "AUTO_COMPRESS=FALSE OVERWRITE=TRUE"
                )
            stage_base = f"@{db}.RAW.STG_INTERNAL_LANDING/{batch_name}"
            print(f"Staged files under {stage_base}")

        # 1. Load U.S. Bank VCF raw lines
        cur.execute(
            f"""
            COPY INTO {db}.RAW.USBANK_VCF_RAW_LINES (SOURCE_FILE, FILE_ROW_NUMBER, RAW_LINE, BATCH_TAG)
            FROM (
                SELECT METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, $1, '{batch_name}'
                FROM {stage_base}/{vcf.name}
            )
            FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_VCF_RAW_LINE')
            FORCE = TRUE
            """
        )

        # 2. Load CruzFly NDJSON into VARIANT column
        cur.execute(
            f"""
            COPY INTO {db}.RAW.CRUZFLY_EXPENSE_REPORTS (SOURCE_FILE, FILE_ROW_NUMBER, RAW_JSON, BATCH_TAG)
            FROM (
                SELECT METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, $1, '{batch_name}'
                FROM {stage_base}/{ndjson.name}
            )
            FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_CRUZFLY_NDJSON')
            FORCE = TRUE
            """
        )

        # 3. Load CruzFly COA Master Segments CSV
        cur.execute(
            f"""
            COPY INTO {db}.RAW.CRUZFLY_COA_SEGMENTS (
                SEGMENT_TYPE, SEGMENT_CODE, SEGMENT_DESC, DEPT_NAME,
                COLLEGE_CODE, COLLEGE_NAME, UNIVERSITY_NAME, ANNUAL_BUDGET_USD,
                UPDATED_AT, SOURCE_FILE
            )
            FROM (
                SELECT $1, $2, $3, NULLIF($4, ''), NULLIF($5, ''), NULLIF($6, ''), NULLIF($7, ''),
                       TRY_TO_DECIMAL($8, 18, 2), TRY_TO_TIMESTAMP_NTZ($9), METADATA$FILENAME
                FROM {stage_base}/{coa.name}
            )
            FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_COA_CSV')
            FORCE = TRUE
            """
        )

        # 4. Trigger Snowpark VCF Parser
        cur.execute(f"CALL {db}.RAW.SP_PARSE_VCF_BATCH()")
        print("Snowpark VCF parser:", cur.fetchall())
    finally:
        cur.close()
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload and ingest VCF + CruzFly NDJSON + COA batches.")
    parser.add_argument("--batch", required=True, choices=["day1", "day2_scd", "day3_quality"])
    parser.add_argument("--env", default="DEV", choices=["DEV", "TEST", "PROD"])
    parser.add_argument("--mode", default=os.environ.get("INGEST_MODE", "s3"), choices=["s3", "internal"])
    args = parser.parse_args()
    run_snowflake_load(ROOT_DIR / args.batch, args.batch, args.env, args.mode)


if __name__ == "__main__":
    main()
