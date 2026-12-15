"""Upload generated VCF & FOAPAL batches to AWS S3 (or Snowflake Internal Stage) and load RAW.

Usage:
  python data_generator/upload_and_ingest.py --batch day1 --env DEV --mode s3
  python data_generator/upload_and_ingest.py --batch day1 --env DEV --mode internal
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import boto3
import snowflake.connector

ROOT_DIR = Path(__file__).resolve().parent / "output"


def upload_to_s3(batch_dir: Path, batch_name: str, bucket: str, prefix: str, region: str) -> tuple[str, str]:
    s3 = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
    )
    vcf_files = sorted(batch_dir.glob("*.vcf"))
    if not vcf_files:
        raise FileNotFoundError(f"No .vcf file found in {batch_dir}")

    vcf_path = vcf_files[0]
    foapal_path = batch_dir / "foapal_hierarchy.csv"

    vcf_key = f"{prefix.strip('/')}/{batch_name}/{vcf_path.name}"
    foapal_key = f"{prefix.strip('/')}/{batch_name}/{foapal_path.name}"

    s3.upload_file(str(vcf_path), bucket, vcf_key)
    s3.upload_file(str(foapal_path), bucket, foapal_key)
    print(f"Uploaded to S3: s3://{bucket}/{vcf_key} & s3://{bucket}/{foapal_key}")
    return vcf_key, foapal_key


def run_snowflake_load(batch_dir: Path, batch_name: str, env: str, mode: str) -> None:
    db_name = f"UNIV_SPEND_{env.upper()}"
    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.environ.get("SNOWFLAKE_LOADER_ROLE", os.environ.get("SNOWFLAKE_ROLE", "UNIV_LOADER_ROLE")),
        warehouse=os.environ.get("SNOWFLAKE_INGEST_WH", "INGEST_WH"),
        database=db_name,
        schema="RAW",
    )
    cur = conn.cursor()
    try:
        vcf_files = sorted(batch_dir.glob("*.vcf"))
        vcf_path = vcf_files[0]
        foapal_path = batch_dir / "foapal_hierarchy.csv"

        if mode == "s3":
            bucket = os.environ["AWS_S3_BUCKET"]
            prefix = os.environ.get("AWS_S3_PREFIX", "usbank/vcf")
            region = os.environ.get("AWS_REGION", "us-east-1")
            upload_to_s3(batch_dir, batch_name, bucket, prefix, region)
            stage_vcf = f"@RAW.VCF_S3_STAGE/{batch_name}/{vcf_path.name}"
            stage_foapal = f"@RAW.VCF_S3_STAGE/{batch_name}/{foapal_path.name}"
        else:
            cur.execute(f"PUT 'file://{vcf_path.as_posix()}' @RAW.VCF_INTERNAL_STAGE/{batch_name}/ AUTO_COMPRESS=FALSE OVERWRITE=TRUE")
            cur.execute(f"PUT 'file://{foapal_path.as_posix()}' @RAW.VCF_INTERNAL_STAGE/{batch_name}/ AUTO_COMPRESS=FALSE OVERWRITE=TRUE")
            stage_vcf = f"@RAW.VCF_INTERNAL_STAGE/{batch_name}/{vcf_path.name}"
            stage_foapal = f"@RAW.VCF_INTERNAL_STAGE/{batch_name}/{foapal_path.name}"
            print(f"Uploaded to Snowflake Internal Stage: {stage_vcf}")

        # 1. Schema-agnostic VCF line ingestion with lineage metadata
        cur.execute(
            f"""
            COPY INTO {db_name}.RAW.VCF_RAW_LINES (SOURCE_FILE, FILE_ROW_NUMBER, RAW_LINE, BATCH_TAG)
            FROM (
                SELECT
                    METADATA$FILENAME,
                    METADATA$FILE_ROW_NUMBER,
                    $1,
                    '{batch_name}'
                FROM {stage_vcf}
            )
            FILE_FORMAT = (FORMAT_NAME = '{db_name}.RAW.FF_VCF_RAW_LINE')
            FORCE = TRUE
            """
        )

        # 2. Load University FOAPAL ERP reference CSV
        cur.execute(
            f"""
            COPY INTO {db_name}.RAW.FOAPAL_HIERARCHY (
                FOAPAL_KEY, FUND_CODE, FUND_DESC, ORG_CODE, ORG_NAME, DEPT_NAME,
                COLLEGE_CODE, COLLEGE_NAME, UNIVERSITY_NAME, ACCOUNT_CODE, ACCOUNT_DESC,
                PROGRAM_CODE, ACTIVITY_CODE, LOCATION_CODE, ANNUAL_BUDGET_USD, UPDATED_AT,
                SOURCE_FILE
            )
            FROM (
                SELECT
                    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14,
                    TRY_TO_DECIMAL($15, 18, 2), TRY_TO_TIMESTAMP_NTZ($16), METADATA$FILENAME
                FROM {stage_foapal}
            )
            FILE_FORMAT = (FORMAT_NAME = '{db_name}.RAW.FF_FOAPAL_CSV')
            FORCE = TRUE
            """
        )

        # 3. Trigger Snowpark VCF Parser Stored Procedure immediately (in addition to scheduled Task)
        cur.execute(f"CALL {db_name}.RAW.SP_PARSE_VCF_BATCH()")
        res = cur.fetchall()
        print("Snowpark VCF parser result:", res)
    finally:
        cur.close()
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload and ingest VCF + FOAPAL batches into Snowflake RAW.")
    parser.add_argument("--batch", required=True, choices=["day1", "day2_scd", "day3_quality"])
    parser.add_argument("--env", default="DEV", choices=["DEV", "TEST", "PROD"])
    parser.add_argument("--mode", default=os.environ.get("INGEST_MODE", "s3"), choices=["s3", "internal"])
    args = parser.parse_args()

    batch_dir = ROOT_DIR / args.batch
    run_snowflake_load(batch_dir, args.batch, args.env, args.mode)


if __name__ == "__main__":
    main()
