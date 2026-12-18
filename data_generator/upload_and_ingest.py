"""Upload card-type-split U.S. Bank VCF (.vcf), CruzFly (.ndjson), & COA Master (.csv) to S3 (or Internal Stage).

Supports --s3-only (leaves Snowflake/dbt untouched) and --dry-run, partitioned S3 keys
by card type and date, and concurrent multi-file uploads via ThreadPoolExecutor.
"""

from __future__ import annotations

import argparse
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import boto3
from boto3.s3.transfer import TransferConfig
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

ROOT_DIR = Path(__file__).resolve().parent / "output"
VCF_RE = re.compile(r"^usbank_(pcard|cte|instant)_(\d{4})(\d{2})(\d{2})_(\d{6})\.vcf$")
NDJSON_RE = re.compile(r"^cruzfly_expenses_(\d{4})(\d{2})(\d{2})_(\d{6})\.ndjson$")


def _find_batch_files(batch_dir: Path) -> list[Path]:
    if not batch_dir.exists():
        raise FileNotFoundError(f"Batch directory not found: {batch_dir}")
    vcfs = sorted(batch_dir.glob("*.vcf"))
    ndjsons = sorted(batch_dir.glob("*.ndjson"))
    coa = batch_dir / "cruzfly_coa_segments.csv"
    files = [*vcfs, *ndjsons]
    if coa.exists():
        files.append(coa)
    return files


def build_s3_key(fpath: Path, batch_name: str, prefix: str) -> str:
    base = prefix.strip("/")
    m_vcf = VCF_RE.match(fpath.name)
    if m_vcf:
        card_type, yyyy, mm, dd, _hms = m_vcf.groups()
        return f"{base}/usbank/{card_type}/{yyyy}/{mm}/{dd}/{fpath.name}"
    m_nd = NDJSON_RE.match(fpath.name)
    if m_nd:
        yyyy, mm, dd, _hms = m_nd.groups()
        return f"{base}/cruzfly/{yyyy}/{mm}/{dd}/{fpath.name}"
    return f"{base}/coa/{batch_name}/{fpath.name}"


def upload_to_s3(
    files: list[Path],
    batch_name: str,
    bucket: str,
    prefix: str,
    region: str,
    dry_run: bool = False,
    max_workers: int = 8,
) -> list[str]:
    plan = [(f, build_s3_key(f, batch_name, prefix)) for f in files]
    if dry_run:
        for fpath, key in plan:
            print(f"[DRY-RUN] {fpath.name} -> s3://{bucket}/{key}")
        return [k for _, k in plan]

    s3 = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY"),
    )
    t_cfg = TransferConfig(multipart_threshold=8 * 1024 * 1024, max_concurrency=4)

    def _put(item: tuple[Path, str]) -> str:
        fp, key = item
        s3.upload_file(str(fp), bucket, key, Config=t_cfg)
        return key

    uploaded: list[str] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_put, item): item[1] for item in plan}
        for fut in as_completed(futures):
            k = fut.result()
            uploaded.append(k)
            print(f"Uploaded s3://{bucket}/{k}")
    return uploaded


def run_snowflake_load(batch_dir: Path, batch_name: str, env: str, mode: str) -> None:
    import snowflake.connector

    db = f"UNIV_SPEND_{env.upper()}"
    all_files = _find_batch_files(batch_dir)
    coa = batch_dir / "cruzfly_coa_segments.csv"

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
                all_files,
                batch_name,
                os.environ["AWS_S3_BUCKET"],
                os.environ.get("AWS_S3_PREFIX", "usbank/vcf"),
                os.environ.get("AWS_REGION", "us-east-1"),
            )
            stage_base = f"@{db}.RAW.STG_S3_LANDING"
        else:
            for fpath in all_files:
                cur.execute(
                    f"PUT 'file://{fpath.as_posix()}' @{db}.RAW.STG_INTERNAL_LANDING/{batch_name}/ "
                    "AUTO_COMPRESS=FALSE OVERWRITE=TRUE"
                )
            stage_base = f"@{db}.RAW.STG_INTERNAL_LANDING/{batch_name}"

        cur.execute(
            f"""
            COPY INTO {db}.RAW.USBANK_VCF_RAW_LINES (SOURCE_FILE, FILE_ROW_NUMBER, RAW_LINE, BATCH_TAG)
            FROM (SELECT METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, $1, '{batch_name}' FROM {stage_base})
            PATTERN = '.*\\.vcf$'
            FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_VCF_RAW_LINE')
            FORCE = TRUE
            """
        )
        cur.execute(
            f"""
            COPY INTO {db}.RAW.CRUZFLY_EXPENSE_REPORTS (SOURCE_FILE, FILE_ROW_NUMBER, RAW_JSON, BATCH_TAG)
            FROM (SELECT METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, $1, '{batch_name}' FROM {stage_base})
            PATTERN = '.*\\.ndjson$'
            FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_CRUZFLY_NDJSON')
            ON_ERROR = 'CONTINUE'
            FORCE = TRUE
            """
        )
        if coa.exists():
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
                    FROM {stage_base}
                )
                PATTERN = '.*cruzfly_coa_segments\\.csv$'
                FILE_FORMAT = (FORMAT_NAME = '{db}.RAW.FF_COA_CSV')
                FORCE = TRUE
                """
            )
        cur.execute(f"CALL {db}.RAW.SP_PARSE_VCF_BATCH()")
        print("Snowpark VCF parser:", cur.fetchall())
    finally:
        cur.close()
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload and ingest card-type VCF + CruzFly NDJSON + COA batches.")
    parser.add_argument("--batch", required=True, choices=["day1", "day2_scd", "day3_quality", "backfill", "late_data"])
    parser.add_argument("--env", default="DEV", choices=["DEV", "TEST", "PROD"])
    parser.add_argument("--mode", default=os.environ.get("INGEST_MODE", "s3"), choices=["s3", "internal"])
    parser.add_argument("--s3-only", action="store_true", help="Upload to S3 only (skip Snowflake COPY/Snowpark)")
    parser.add_argument("--dry-run", action="store_true", help="Print S3 destination keys without uploading")
    args = parser.parse_args()

    batch_dir = ROOT_DIR / args.batch
    if args.s3_only or args.dry_run:
        files = _find_batch_files(batch_dir)
        upload_to_s3(
            files,
            args.batch,
            os.environ.get("AWS_S3_BUCKET", "univ-credit-spend-vcf-landing-vk"),
            os.environ.get("AWS_S3_PREFIX", "usbank/vcf"),
            os.environ.get("AWS_REGION", "us-east-1"),
            dry_run=args.dry_run,
        )
    else:
        run_snowflake_load(batch_dir, args.batch, args.env, args.mode)


if __name__ == "__main__":
    main()
