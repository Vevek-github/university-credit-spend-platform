# Python for 5-Year Data Engineers — Progress Tracker

**Project Context:** University Credit Spend Platform (U.S. Bank VCF 4.4, CruzFly NDJSON, COA CSV, AWS S3, Snowflake)  
**Legend:** `✅` Completed | `🔄` In Progress | `⬜` Not Started

---

## Current Status
- **Active Level:** Level 1 — Data Types & Safe Transformations
- **Active Module:** `1B` — Spend Aggregation by Department/College
- **Completed Modules:** `1 / 12`

---

## Curriculum & Module Checklist

### Level 1 — Data Types & Safe Transformations
- ✅ **1A:** Safe `T5` VCF Line Parser (`split`, `Decimal`, `try/except`, guard clauses)
- 🔄 **1B:** Spend Aggregation by Department/College (`dict.get()`, `defaultdict`)
- ⬜ **1C:** Deduplication & Orphan Card Detection (`set` $O(1)$ lookups vs `list`)

### Level 2 — File Handling (VCF, CSV, NDJSON) & Streaming
- ⬜ **2A:** Line-by-Line `.vcf` Reader & App Code Counter (`with open`)
- ⬜ **2B:** Filter & Write `cruzfly_coa_segments.csv` (`csv.DictReader` / `csv.DictWriter`)
- ⬜ **2C:** Stream `cruzfly_expenses_*.ndjson` with `yield` Generators (`json.loads`, batching)

### Level 3 — Classes, Methods, `@property` & Context Managers
- ⬜ **3A:** `VCFRecord` Class (`__init__`, instance methods, `@property`)
- ⬜ **3B:** `BatchUploader` + Inheritance (`S3Uploader`, `super()`, class vs. instance attributes)
- ⬜ **3C:** Custom Context Manager (`__enter__`, `__exit__`, execution timer)

### Level 4 — Production Resilience & Idempotency
- ⬜ **4A:** Custom Exceptions (`TrailerMismatchError`) & Structured `logging`
- ⬜ **4B:** Idempotent Batch Tracker (MD5 / processed-file guard)

### Level 5 — Testing & Concurrency
- ⬜ **5A:** `pytest` Unit Tests & `unittest.mock` (mocking S3/Snowflake)
- ⬜ **5B:** Parallel File Processing with `ThreadPoolExecutor`

---

## Scorecard & Feedback Log

| Module | Status | Date | Key Takeaway / Reviewer Notes |
| :--- | :---: | :--- | :--- |
| 1A | ✅ | 2026-12-17 | Fixed `isinstance` types, off-by-one indices, and `return`; remember specific `except` + `Decimal` for money |
| 1B | 🔄 | 2026-12-17 | Assigned — awaiting solution |
