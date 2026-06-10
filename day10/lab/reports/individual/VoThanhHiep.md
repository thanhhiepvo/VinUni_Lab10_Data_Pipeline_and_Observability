# Báo Cáo Cá Nhân — Lab Day 10: Data Pipeline & Data Observability

**Họ và tên:** Võ Thanh Hiệp  
**ID:** 2A202600836  
**Vai trò:** Cleaning & Quality Owner · Embed Owner · Monitoring (solo lab)  
**Lab run_id:** `final-clean`  
**Ngày nộp:** 10/06/2026  
**Độ dài yêu cầu:** 400–650 từ

> Viết **"tôi"**, đính kèm **run_id**, **tên file**, **đoạn log** hoặc **dòng CSV** thật.

---

## 1. Tôi phụ trách phần nào?

Tôi phụ trách phần lớn tầng dữ liệu trong lab Day 10:

- **`transform/cleaning_rules.py`** — mở rộng allowlist 5 nguồn (`access_control_sop`), quarantine stale HR/SLA/noisy export, normalize `exported_at`, enrich canonical text cho P1 escalation.
- **`quality/expectations.py`** — thêm E7 `all_required_doc_ids_present`, E8 `no_noisy_content_marker`, E9 `access_control_sop_present`.
- **Embed & grading** — chạy `python etl_pipeline.py run --run-id final-clean`, verify idempotent upsert/prune, và `python grading_run.py` → `instructor_quick_check.py` 10/10 PASS.

**Bằng chứng:** `artifacts/logs/run_final-clean.log`, `artifacts/eval/grading_run.jsonl`, commit trên `cleaning_rules.py` và `expectations.py`.

---

## 2. Một quyết định kỹ thuật

Tôi chọn **halt** cho stale marker (`refund 14d`, `HR 10d`, `noisy_content_marker`, `all_required_doc_ids_present`) vì đây là lỗi dữ liệu không được publish lên vector store. **Warn** cho `access_control_sop_present` và `chunk_min_length_8` — thiếu access control đã bị chặn bởi E7 halt, nhưng warn giúp log sớm khi chỉ thiếu một nguồn phụ.

Về **idempotency**, pipeline upsert theo `chunk_id` và prune id không còn trong cleaned — rerun `final-clean` không phình collection (`embed_upsert count=35` ổn định).

Cutoff HR/SLA đọc từ env (`HR_LEAVE_MIN_EFFECTIVE_DATE`, `SLA_MIN_EFFECTIVE_DATE`) thay vì hard-code — đổi env → đổi `quarantine_records` mà không sửa code.

---

## 3. Một lỗi hoặc anomaly đã xử lý

**Triệu chứng:** `python eval_retrieval.py` báo `Collection [day10_kb] does not exist`.

**Phát hiện:** Log pipeline: `expectation[hr_leave_no_stale_10d_annual] FAIL (halt) :: violations=2` → embed không chạy, Chroma collection chưa được tạo.

**Fix:** Thêm rule `stale_hr_annual_leave_10d` (quarantine chunk HR còn `"10 ngày phép năm"`) và bổ sung `access_control_sop` vào `ALLOWED_DOC_IDS`. Sau fix: `violations=0`, `PIPELINE_OK`, `embed_upsert count=35`.

**Evidence:** `artifacts/logs/run_final-clean.log`, `artifacts/manifests/manifest_final-clean.json`.

---

## 4. Bằng chứng trước / sau

| Run | `q_refund_window` hits_forbidden | grading `gq_d10_06` |
|-----|----------------------------------|---------------------|
| `inject-bad` | yes | FAIL |
| `final-clean` | no | OK |

Trích `artifacts/eval/after_inject_bad.csv`: `Yêu cầu hoàn tiền được chấp nhận trong vòng 14 ngày làm việc`.  
Trích `artifacts/eval/eval_after_fix.csv`: `Yêu cầu được gửi trong vòng 7 ngày làm việc`.

Số liệu khớp bảng `metric_impact` trong `reports/group_report.md`: `quarantine_records` 207→212, grading 10/10 sau `final-clean`.

---

## 5. Cải tiến tiếp theo (2 giờ)

Tích hợp **pydantic model** validate schema cleaned ngay sau `clean_rows()` — map trực tiếp `contracts/data_contract.yaml` → fail halt trước embed, thay vì chỉ dict-based expectations.
