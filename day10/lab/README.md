# Day 10 Lab — Data Pipeline & Data Observability

**Author:** Võ Thanh Hiệp · ID `2A202600836`  
**Course:** (AICB-P1)  
**Case:** CS + IT Helpdesk knowledge base (refund, SLA P1, FAQ, HR leave, access control)

Pipeline ETL hoàn chỉnh: **ingest → clean → validate → embed → monitor**, có bằng chứng before/after và grading **10/10**.

> Rubric & lab brief gốc: [`README_LAB_ASSIGNMENT.md`](README_LAB_ASSIGNMENT.md) · [`SCORING.md`](SCORING.md) · Slide: [`../lecture-10.html`](../lecture-10.html)

---

## Tóm tắt dự án

Dữ liệu raw (`data/raw/policy_export_dirty.csv`, 247 dòng) mô phỏng export bẩn từ 5 hệ thống nguồn. Pipeline:

1. **Clean** — allowlist `doc_id`, quarantine stale/noisy/duplicate, fix refund 14→7 ngày
2. **Validate** — expectation suite (halt/warn) trước khi embed
3. **Embed** — ChromaDB collection `day10_kb`, upsert idempotent + prune vector cũ
4. **Evaluate** — retrieval keyword + grading 10 câu chính thức
5. **Monitor** — freshness check từ manifest

**Kết quả chính:** `run_id=final-clean` → `cleaned_records=35`, `quarantine_records=212`, grading **10/10 PASS**.

```mermaid
flowchart LR
  CSV[Raw CSV] --> Clean[cleaning_rules.py]
  Clean --> Quar[quarantine CSV]
  Clean --> Exp[expectations.py]
  Exp -->|PASS| Chroma[Chroma day10_kb]
  Chroma --> Eval[grading_run.py]
  Chroma --> Man[manifest JSON]
  Man --> Fresh[freshness_check]
```

---

## Yêu cầu hệ thống

| Thành phần | Phiên bản gợi ý |
|------------|-----------------|
| Python | 3.10+ (đã test 3.12) |
| RAM | ≥ 4 GB (embedding CPU) |
| Disk | ~500 MB (model `all-MiniLM-L6-v2` + Chroma) |
| Mạng | Cần lần đầu tải model Hugging Face (~90 MB) |

---

## Cài đặt nhanh

```bash
# 1. Vào thư mục lab
cd day10/lab

# 2. Tạo virtualenv (dùng .venv trong day10/ hoặc lab/)
python -m venv ../.venv
source ../.venv/bin/activate        # Windows: ..\.venv\Scripts\activate

# 3. Cài dependency
pip install -r requirements.txt

# 4. Cấu hình môi trường
cp .env.example .env
# Tuỳ chọn: thêm HF_TOKEN vào .env nếu tải model bị rate-limit
```

---

## Chạy dự án (lệnh chính)

### 1. Pipeline đầy đủ (khuyến nghị)

```bash
python etl_pipeline.py run --run-id final-clean
```

**Kỳ vọng:** exit code `0`, cuối log có `PIPELINE_OK`, `embed_upsert count=35`.

Artifact tạo ra:

| Output | Đường dẫn |
|--------|-----------|
| Log | `artifacts/logs/run_final-clean.log` |
| Cleaned | `artifacts/cleaned/cleaned_final-clean.csv` |
| Quarantine | `artifacts/quarantine/quarantine_final-clean.csv` |
| Manifest | `artifacts/manifests/manifest_final-clean.json` |
| Vector DB | `chroma_db/` (gitignored, tạo lại khi chạy) |

### 2. Grading chính thức (10 câu)

```bash
python grading_run.py --out artifacts/eval/grading_run.jsonl
python instructor_quick_check.py --grading artifacts/eval/grading_run.jsonl
```

**Kỳ vọng:** 10 dòng `GRADE_CHECK[gq_d10_01]` … `gq_d10_10` → **OK**.

### 3. Eval tự kiểm (21 câu)

```bash
python eval_retrieval.py --out artifacts/eval/eval_after_fix.csv
```

### 4. Freshness check

```bash
python etl_pipeline.py freshness --manifest artifacts/manifests/manifest_final-clean.json
```

**Lưu ý:** Trên CSV mẫu (snapshot tháng 4/2026), kết quả thường là **FAIL** (`age_hours` >> `sla_hours=24`). Đây là hành vi đúng — xem giải thích trong [`docs/runbook.md`](docs/runbook.md).

### 5. Demo before/after (Sprint 3 — tuỳ chọn)

```bash
# Embed dữ liệu "xấu" (bỏ fix refund, bỏ qua halt)
python etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
python eval_retrieval.py --out artifacts/eval/after_inject_bad.csv

# Chạy lại pipeline chuẩn
python etl_pipeline.py run --run-id final-clean
python eval_retrieval.py --out artifacts/eval/eval_after_fix.csv
```

So sánh `hits_forbidden` trên câu `q_refund_window`: **yes** (inject) → **no** (clean).

---

## Một lệnh chạy tất cả

```bash
cd day10/lab && source ../.venv/bin/activate && \
python etl_pipeline.py run --run-id final-clean && \
python grading_run.py --out artifacts/eval/grading_run.jsonl && \
python instructor_quick_check.py --grading artifacts/eval/grading_run.jsonl
```

---

## Cấu trúc thư mục

```
lab/
├── etl_pipeline.py          # Entrypoint: run | freshness
├── grading_run.py           # Grading 10 câu → JSONL
├── eval_retrieval.py        # Eval 21 câu → CSV
├── instructor_quick_check.py
│
├── transform/
│   └── cleaning_rules.py    # ★ Cleaning rules + quarantine
├── quality/
│   └── expectations.py      # ★ Expectation suite (halt/warn)
├── monitoring/
│   └── freshness_check.py   # SLA freshness từ manifest
│
├── contracts/data_contract.yaml
├── data/
│   ├── raw/policy_export_dirty.csv   # Input bẩn
│   ├── docs/                         # Canonical reference (5 files)
│   ├── grading_questions.json        # 10 câu grading
│   └── test_questions.json           # 21 câu self-check
│
├── artifacts/               # Log, CSV, manifest, eval (tạo khi chạy)
├── docs/                    # Architecture, contract, runbook, quality report
└── reports/
    ├── group_report.md
    └── individual/VoThanhHiep.md
```

---

## Điểm nổi bật trong code

### Cleaning rules mới (`transform/cleaning_rules.py`)

| Rule | Mục đích |
|------|----------|
| `access_control_sop` allowlist | Nguồn thứ 5 bị baseline bỏ qua |
| `stale_hr_annual_leave_10d` | Loại HR 2025 (10 ngày phép năm) |
| `noisy_content_marker` | Quarantine tiền tố `Nội dung không rõ ràng` |
| `stale_sla_effective_date` | SLA snapshot trước 2026-01-01 |
| `sla_p2_out_of_scope` | Tách P2 khỏi export P1 |
| `corrupt_export_prefix` | Quarantine `!!!` |
| `normalize exported_at` | Sửa `2026/04/11T...` → ISO cho freshness |
| P1 escalation canonical | Cải thiện retrieval `gq_d10_06` |

Cutoff HR/SLA đọc từ `.env`: `HR_LEAVE_MIN_EFFECTIVE_DATE`, `SLA_MIN_EFFECTIVE_DATE`.

### Expectations mới (`quality/expectations.py`)

| ID | Tên | Severity |
|----|-----|----------|
| E7 | `all_required_doc_ids_present` | halt |
| E8 | `no_noisy_content_marker` | halt |
| E9 | `access_control_sop_present` | warn |

---

## Biến môi trường (`.env`)

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `CHROMA_DB_PATH` | `./chroma_db` | Thư mục Chroma persistent |
| `CHROMA_COLLECTION` | `day10_kb` | Tên collection |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Model SentenceTransformers |
| `FRESHNESS_SLA_HOURS` | `24` | SLA freshness (giờ) |
| `HR_LEAVE_MIN_EFFECTIVE_DATE` | `2026-01-01` | Cutoff HR policy |
| `SLA_MIN_EFFECTIVE_DATE` | `2026-01-01` | Cutoff SLA snapshot |
| `HF_TOKEN` | (tuỳ chọn) | Token Hugging Face |

---

## Tài liệu đọc thêm

| File | Nội dung |
|------|----------|
| [`docs/pipeline_architecture.md`](docs/pipeline_architecture.md) | Sơ đồ, ranh giới, idempotency |
| [`docs/data_contract.md`](docs/data_contract.md) | Source map, schema, quarantine |
| [`docs/runbook.md`](docs/runbook.md) | Symptom → Detection → Mitigation |
| [`docs/quality_report.md`](docs/quality_report.md) | Số liệu before/after, inject |
| [`reports/group_report.md`](reports/group_report.md) | Báo cáo nhóm + `metric_impact` |
| [`reports/individual/VoThanhHiep.md`](reports/individual/VoThanhHiep.md) | Báo cáo cá nhân |

---

## Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|-------------|-------------|------------|
| `Collection [day10_kb] does not exist` | Pipeline chưa chạy hoặc đã HALT | Chạy `etl_pipeline.py run` trước; đọc log expectation |
| `PIPELINE_HALT: expectation suite failed` | Dữ liệu cleaned chưa đạt chuẩn | Xem dòng `expectation[...] FAIL` trong log |
| `unauthenticated requests to HF Hub` | Chưa set `HF_TOKEN` | Thêm token vào `.env` hoặc `export HF_TOKEN=...` |
| Freshness `FAIL` | CSV mẫu có `exported_at` cũ | Bình thường trên lab data — xem runbook |
| Grading `gq_d10_06` FAIL | Vector cũ / chưa enrich escalation | Rerun `final-clean` sau khi pull code mới nhất |

**Thứ tự debug (Day 10):**

```
Freshness / version → Volume & errors → Schema & contract → Lineage / run_id → model/prompt
```

---

## Liên hệ Day 08 / Day 09

- **Day 08:** Cùng corpus policy/SLA/FAQ — Day 10 làm sạch **tầng export** trước embed.
- **Day 09:** Multi-agent đọc vector store; collection `day10_kb` tách biệt, không ghi đè Day 09.

---

## License & attribution

Lab materials — VinUni. Implementation & reports by Võ Thanh Hiệp (`2A202600836`), June 2026.
