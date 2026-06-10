# Quality report — Lab Day 10

**run_id:** final-clean  
**Ngày:** 2026-06-10

---

## 1. Tóm tắt số liệu

| Chỉ số | Trước (baseline) | Sau (final-clean) | Ghi chú |
|--------|----------------|-------------------|---------|
| raw_records | 247 | 247 | Không đổi |
| cleaned_records | 40 | 35 | Giảm do quarantine thêm noisy/stale/P2 |
| quarantine_records | 207 | 212 | +5 (access_control recovered, + stale rules) |
| Expectation halt? | YES (`hr_leave_no_stale_10d_annual` ×2) | NO | Tất cả halt pass |

---

## 2. Before / after retrieval

**File:** `artifacts/eval/after_inject_bad.csv` (trước) vs `artifacts/eval/eval_after_fix.csv` (sau)

### Refund window (`q_refund_window`)

| | top-1 preview | contains_expected | hits_forbidden |
|--|---------------|-------------------|----------------|
| **Trước (inject-bad)** | `...14 ngày làm việc...` | yes | **yes** |
| **Sau (final-clean)** | `...7 ngày làm việc...` | yes | **no** |

### HR versioning (`q_hr_annual_leave_under3`)

| | top-1 | contains_expected | hits_forbidden |
|--|-------|-------------------|----------------|
| **Trước** | `12 ngày phép năm` | yes | no |
| **Sau** | `12 ngày phép năm` | yes | no |

> Inject-bad không ảnh hưởng HR; thay đổi chính ở refund forbidden hit.

### Grading (`grading_run.jsonl`)

`python instructor_quick_check.py` → **10/10 PASS** (`gq_d10_01` … `gq_d10_10`).

---

## 3. Freshness & monitor

```bash
python etl_pipeline.py freshness --manifest artifacts/manifests/manifest_final-clean.json
# FAIL — age_hours≈1448, sla_hours=24
```

**Giải thích:** CSV mẫu có `exported_at` tháng 4/2026 — snapshot cố ý cũ. SLA 24h áp cho **production ingest**; lab ghi nhận FAIL và document trong runbook. Parser đã hỗ trợ cả `2026/04/11T...` (slash) sau rule normalize.

---

## 4. Corruption inject (Sprint 3)

```bash
python etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
```

- Bỏ fix refund 14→7 → `expectation[refund_no_stale_14d_window] FAIL (violations=2)`.
- `--skip-validate` embed dữ liệu xấu → eval `hits_forbidden=yes` trên `q_refund_window`.
- Chạy lại `final-clean` → grading 10/10.

---

## 5. Hạn chế & việc chưa làm

- `eval_retrieval.py` dùng top-k=3; một số câu SLA (vd `q_p1_escalation`) pass grading (top-k=5) nhưng fail self-check top-3.
- Chưa tích hợp Great Expectations / pydantic validate (bonus).
- Freshness chưa đo boundary ingest riêng (chỉ publish manifest).
