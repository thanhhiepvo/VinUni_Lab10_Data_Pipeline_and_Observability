# Data contract — Lab Day 10

> Đồng bộ với `contracts/data_contract.yaml`

---

## 1. Nguồn dữ liệu (source map)

| Nguồn | Phương thức ingest | Failure mode chính | Metric / alert |
|-------|-------------------|-------------------|----------------|
| `policy_refund_v4` | CSV export CRM | Stale cửa sổ 14 ngày, duplicate | `refund_no_stale_14d_window` halt; quarantine duplicate |
| `sla_p1_2026` | CSV export ITSM | P2 chunk lẫn P1, ngày cũ, noisy marker | `stale_sla_effective_date`; `sla_p2_out_of_scope` |
| `it_helpdesk_faq` | CSV export wiki | Duplicate, missing date | `duplicate_chunk_text`; `missing_effective_date` |
| `hr_leave_policy` | CSV export HRIS | Version 10 vs 12 ngày phép, ngày < 2026 | `stale_hr_annual_leave_10d`; `hr_leave_no_stale_10d_annual` |
| `access_control_sop` | CSV export IAM | **Baseline thiếu allowlist** → `unknown_doc_id` | `access_control_sop_present` warn |
| `invalid_doc_*` | Export lỗi | Catalog sai | `unknown_doc_id` quarantine |

---

## 2. Schema cleaned

| Cột | Kiểu | Bắt buộc | Ghi chú |
|-----|------|----------|---------|
| chunk_id | string | Có | SHA256 ổn định: `doc_id_seq_hash` |
| doc_id | string | Có | Một trong 5 `allowed_doc_ids` |
| chunk_text | string | Có | min 8 ký tự; không noisy marker |
| effective_date | date | Có | ISO `YYYY-MM-DD` sau normalize |
| exported_at | datetime | Có | ISO-like sau rule normalize slash |

---

## 3. Quy tắc quarantine vs drop

- Record lỗi → `artifacts/quarantine/quarantine_<run_id>.csv` với cột `reason`.
- **Không drop im lặng** — mọi row bị loại đều có reason traceable.
- Merge lại: owner review quarantine CSV, sửa upstream export, rerun pipeline.

---

## 4. Phiên bản & canonical

| Tài liệu | Source of truth | Cutoff |
|----------|-----------------|--------|
| Refund policy v4 | `data/docs/policy_refund_v4.txt` | 7 ngày làm việc (fix 14→7) |
| HR leave 2026 | `data/docs/hr_leave_policy.txt` | `HR_LEAVE_MIN_EFFECTIVE_DATE=2026-01-01` |
| SLA P1 2026 | `data/docs/sla_p1_2026.txt` | `SLA_MIN_EFFECTIVE_DATE=2026-01-01` |

Cutoff đọc từ **env** (không hard-code trong code) — xem `.env.example`.
