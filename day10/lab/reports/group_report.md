# Báo Cáo Nhóm — Lab Day 10: Data Pipeline & Data Observability

**Tên nhóm:** CS + IT Helpdesk Data Platform  
**Thành viên:**

| Tên | Vai trò (Day 10) | Email |
|-----|------------------|-------|
| Võ Thanh Hiệp (2A202600836) | Cleaning & Quality · Embed · Monitoring | VoThanhHiep.md |

**Ngày nộp:** 2026-06-10  
**Repo:** Lecture-Day-08-09-10/day10/lab  
**run_id chính:** `final-clean`

---

## 1. Pipeline tổng quan

Nguồn raw là `data/raw/policy_export_dirty.csv` — 247 dòng export từ 5 hệ thống (refund, SLA, FAQ, HR, access control) cộng noise (`invalid_doc_*`). Pipeline đọc CSV → `cleaning_rules.py` → `expectations.py` → embed Chroma `day10_kb` → ghi manifest + log.

`run_id` lấy từ tham số `--run-id` hoặc UTC timestamp in ở dòng đầu log (`artifacts/logs/run_final-clean.log`).

**Lệnh chạy một dòng:**

```bash
cd day10/lab && source ../.venv/bin/activate && python etl_pipeline.py run --run-id final-clean && python grading_run.py --out artifacts/eval/grading_run.jsonl
```

---

## 2. Cleaning & expectation

Baseline halt vì 2 chunk HR còn `"10 ngày phép năm"` và `access_control_sop` bị quarantine `unknown_doc_id`. Nhóm thêm **6 rule mới** và **3 expectation mới**.

### 2a. Bảng metric_impact

| Rule / Expectation mới | Trước | Sau / inject | Chứng cứ |
|------------------------|-------|--------------|----------|
| `access_control_sop` allowlist | 0 chunk access_control trong cleaned | 6 chunk | `cleaned_final-clean.csv` |
| `stale_hr_annual_leave_10d` quarantine | `hr_leave_no_stale_10d_annual` FAIL ×2 | PASS | log `run_final-clean.log` |
| `noisy_content_marker` quarantine | 14 noisy rows trong cleaned | 0 | `quarantine_records` 207→212 |
| `stale_sla_effective_date` | 3 SLA rows ngày cũ trong cleaned | 0 | quarantine reason column |
| `sla_p2_out_of_scope` | P2 chunk rank #1 retrieval escalation | quarantined | eval `q_p1_escalation` |
| `all_required_doc_ids_present` (E7) | N/A baseline | PASS missing=none | log expectation |
| `no_noisy_content_marker` (E8) | N/A | PASS violations=0 | log |
| `access_control_sop_present` (E9) | N/A | PASS rows=6 | log |
| inject `--no-refund-fix` | refund expectation PASS | FAIL violations=2 | `run_inject-bad.log` |

**Expectation halt:** E1–E3, E5–E8. **Warn:** E4, E9.

**Ví dụ fail:** Baseline `expectation[hr_leave_no_stale_10d_annual] FAIL (halt) :: violations=2` → thêm rule quarantine `stale_hr_annual_leave_10d` → pipeline exit 0.

---

## 3. Before / after retrieval

**Kịch bản inject:**

```bash
python etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
python eval_retrieval.py --out artifacts/eval/after_inject_bad.csv
```

**Kết quả định lượng:**

| Câu | Metric | inject-bad | final-clean |
|-----|--------|------------|-------------|
| `q_refund_window` | hits_forbidden | **yes** (14 ngày trong top-k) | **no** |
| `q_refund_window` | top-1 | 14 ngày làm việc | 7 ngày làm việc |
| Grading 10 câu | instructor_quick_check | 9/10 (refund fail) | **10/10 PASS** |

Artifact: `artifacts/eval/after_inject_bad.csv`, `artifacts/eval/eval_after_fix.csv`, `artifacts/eval/grading_run.jsonl`.

---

## 4. Freshness & monitoring

SLA: `FRESHNESS_SLA_HOURS=24` (`.env`). Manifest `final-clean` → **FAIL** (`age_hours≈1448`) vì CSV snapshot tháng 4/2026. Đây là hành vi đúng trên data mẫu — runbook ghi rõ SLA áp cho production ingest, không phải lab snapshot.

---

## 5. Liên hệ Day 09

Dùng collection riêng `day10_kb`. Sau pipeline pass, corpus embed đúng version (refund 7 ngày, HR 12 ngày, access control) — agent Day 09 chỉ cần trỏ retrieval sang collection này thay vì export thô.

---

## 6. Rủi ro còn lại

- Freshness FAIL trên mẫu — cần watermark ingest thật ở production.
- Self-check `eval_retrieval.py` (top-k=3) khác grading (top-k=5) trên một số câu SLA.

---

## Peer review (3 câu hỏi)

1. Rule `sla_p2_out_of_scope` có làm mất thông tin P2 cần thiết không?
2. Cutoff HR/SLA từ env — inject ngày 2025 có đổi quarantine count không?
3. Prune embed có xóa vector cũ sau inject-bad trước khi nộp grading không?
