# Runbook — Lab Day 10 (incident tối giản)

---

## Symptom

Agent / retrieval trả lời **"14 ngày làm việc"** thay vì **7 ngày** cho policy refund, hoặc **"10 ngày phép năm"** thay vì **12 ngày** (HR 2026).

---

## Detection

| Signal | Cách phát hiện |
|--------|----------------|
| Expectation halt | Log: `expectation[refund_no_stale_14d_window] FAIL` hoặc `hr_leave_no_stale_10d_annual FAIL` |
| Eval forbidden hit | `artifacts/eval/*.csv` — cột `hits_forbidden=yes` |
| Grading fail | `python instructor_quick_check.py --grading artifacts/eval/grading_run.jsonl` |
| Freshness | `python etl_pipeline.py freshness --manifest artifacts/manifests/manifest_<run_id>.json` |

---

## Diagnosis

| Bước | Việc làm | Kết quả mong đợi |
|------|----------|------------------|
| 1 | Kiểm tra `artifacts/manifests/manifest_final-clean.json` | `cleaned_records=35`, `run_id` khớp log |
| 2 | Mở `artifacts/quarantine/quarantine_final-clean.csv` | Thấy `stale_hr_annual_leave_10d`, `unknown_doc_id` |
| 3 | Chạy `python eval_retrieval.py --out artifacts/eval/debug.csv` | Xác định câu fail + `top1_doc_id` |
| 4 | Chạy `python grading_run.py` | 10 dòng `gq_d10_01`…`10` |

---

## Mitigation

```bash
cd day10/lab && source ../.venv/bin/activate
python etl_pipeline.py run --run-id recovery-$(date -u +%Y%m%d)
python grading_run.py --out artifacts/eval/grading_run.jsonl
```

- Nếu vector cũ còn sót: rerun pipeline chuẩn (prune tự xóa id lạc).
- Sprint 3 inject: `python etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate` — **chỉ demo**, sau đó chạy lại pipeline chuẩn trước khi nộp grading.

---

## Prevention

1. Thêm expectation **halt** cho stale marker (refund 14d, HR 10d).
2. Đồng bộ `allowed_doc_ids` với `contracts/data_contract.yaml`.
3. Freshness SLA: `FRESHNESS_SLA_HOURS=24` — **FAIL hợp lý** trên CSV mẫu (snapshot 2026-04); production cần watermark ingest mới.
4. Alert qua `slack:#data-pipeline-alerts` khi `freshness_check=FAIL` hoặc expectation halt.
