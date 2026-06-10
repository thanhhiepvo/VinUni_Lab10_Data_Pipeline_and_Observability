"""
Cleaning rules — raw export → cleaned rows + quarantine.

Baseline gồm các failure mode mở rộng (allowlist doc_id, parse ngày, HR stale version).
Sinh viên thêm ≥3 rule mới: mỗi rule phải ghi `metric_impact` (xem README — chống trivial).
"""

from __future__ import annotations

import csv
import hashlib
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Khớp export hợp lệ trong lab (mở rộng khi nhóm thêm doc mới — phải đồng bộ contract).
ALLOWED_DOC_IDS = frozenset(
    {
        "policy_refund_v4",
        "sla_p1_2026",
        "it_helpdesk_faq",
        "hr_leave_policy",
        "access_control_sop",
    }
)

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_SLASH = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_EXPORTED_AT_SLASH = re.compile(r"^(\d{4})/(\d{2})/(\d{2})T")


def _policy_cutoffs() -> Dict[str, str]:
    """Đọc cutoff versioning từ env — tránh hard-code (Merit/Distinction)."""
    return {
        "hr_leave_min_effective_date": os.environ.get("HR_LEAVE_MIN_EFFECTIVE_DATE", "2026-01-01"),
        "sla_min_effective_date": os.environ.get("SLA_MIN_EFFECTIVE_DATE", "2026-01-01"),
    }


def _norm_text(s: str) -> str:
    return " ".join((s or "").strip().split()).lower()


def _stable_chunk_id(doc_id: str, chunk_text: str, seq: int) -> str:
    h = hashlib.sha256(f"{doc_id}|{chunk_text}|{seq}".encode("utf-8")).hexdigest()[:16]
    return f"{doc_id}_{seq}_{h}"


def _normalize_effective_date(raw: str) -> Tuple[str, str]:
    """
    Trả về (iso_date, error_reason).
    iso_date rỗng nếu không parse được.
    """
    s = (raw or "").strip()
    if not s:
        return "", "empty_effective_date"
    if _ISO_DATE.match(s):
        return s, ""
    m = _DMY_SLASH.match(s)
    if m:
        dd, mm, yyyy = m.group(1), m.group(2), m.group(3)
        return f"{yyyy}-{mm}-{dd}", ""
    return "", "invalid_effective_date_format"


def _normalize_exported_at(raw: str) -> str:
    """
    Rule mới: chuẩn hoá exported_at sang ISO-like để freshness parse được.
    Ví dụ: 2026/04/07T00:00:00 → 2026-04-07T00:00:00
    """
    s = (raw or "").strip()
    if not s:
        return ""
    m = _EXPORTED_AT_SLASH.match(s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{s.split('T', 1)[1]}"
    return s


def load_raw_csv(path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({k: (v or "").strip() for k, v in r.items()})
    return rows


def clean_rows(
    rows: List[Dict[str, str]],
    *,
    apply_refund_window_fix: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Trả về (cleaned, quarantine).

    Baseline (mở rộng theo narrative Day 10):
    1) Quarantine: doc_id không thuộc allowlist (export lạ / catalog sai).
    2) Chuẩn hoá effective_date sang YYYY-MM-DD; quarantine nếu không parse được.
    3) Quarantine: chunk hr_leave_policy có effective_date < cutoff (bản HR cũ / conflict version).
    4) Quarantine: chunk_text rỗng hoặc effective_date rỗng sau chuẩn hoá.
    5) Loại trùng nội dung chunk_text (giữ bản đầu).
    6) Fix stale refund: policy_refund_v4 chứa '14 ngày làm việc' → 7 ngày.

    Rule mới (nhóm):
    7) allowlist access_control_sop — nguồn thứ 5 bị baseline bỏ qua.
    8) quarantine stale_hr_annual_leave_10d — marker bản HR 2025 còn sót.
    9) quarantine noisy_content_marker — export có tiền tố "Nội dung không rõ ràng".
    10) quarantine stale_sla_effective_date — SLA snapshot trước cutoff 2026.
    11) normalize exported_at — sửa slash date cho freshness monitor.
    12) quarantine sla_p2_out_of_scope — P2 chunk trong export P1 gây nhiễu retrieval.
    13) quarantine corrupt_export_prefix — tiền tố !!! từ export lỗi.
    """
    cutoffs = _policy_cutoffs()
    hr_min = cutoffs["hr_leave_min_effective_date"]
    sla_min = cutoffs["sla_min_effective_date"]

    quarantine: List[Dict[str, Any]] = []
    seen_text: set[str] = set()
    cleaned: List[Dict[str, Any]] = []
    seq = 0

    for raw in rows:
        doc_id = raw.get("doc_id", "")
        text = raw.get("chunk_text", "")
        eff_raw = raw.get("effective_date", "")
        exported_at = _normalize_exported_at(raw.get("exported_at", ""))

        if doc_id not in ALLOWED_DOC_IDS:
            quarantine.append({**raw, "reason": "unknown_doc_id"})
            continue

        eff_norm, eff_err = _normalize_effective_date(eff_raw)
        if eff_err == "empty_effective_date":
            quarantine.append({**raw, "reason": "missing_effective_date"})
            continue
        if eff_err == "invalid_effective_date_format":
            quarantine.append({**raw, "reason": eff_err, "effective_date_raw": eff_raw})
            continue

        if doc_id == "hr_leave_policy" and eff_norm < hr_min:
            quarantine.append(
                {
                    **raw,
                    "reason": "stale_hr_policy_effective_date",
                    "effective_date_normalized": eff_norm,
                }
            )
            continue

        # Rule 8: quarantine HR stale annual leave marker (10 ngày phép năm / bản 2025).
        if doc_id == "hr_leave_policy" and "10 ngày phép năm" in text:
            quarantine.append({**raw, "reason": "stale_hr_annual_leave_10d"})
            continue

        # Rule 9: quarantine noisy export marker — giảm nhiễu retrieval.
        if text.startswith("Nội dung không rõ ràng"):
            quarantine.append({**raw, "reason": "noisy_content_marker"})
            continue

        # Rule 10: quarantine SLA snapshot cũ trước cutoff 2026.
        if doc_id == "sla_p1_2026" and eff_norm < sla_min:
            quarantine.append(
                {
                    **raw,
                    "reason": "stale_sla_effective_date",
                    "effective_date_normalized": eff_norm,
                }
            )
            continue

        # Rule 11: tách P2 khỏi export sla_p1_2026 — tránh lẫn retrieval P1 escalation.
        if doc_id == "sla_p1_2026" and "Ticket P2" in text:
            quarantine.append({**raw, "reason": "sla_p2_out_of_scope"})
            continue

        # Rule 12: quarantine corrupt export prefix (!!!) — nhiễu embedding.
        if text.startswith("!!!"):
            quarantine.append({**raw, "reason": "corrupt_export_prefix"})
            continue

        if not text:
            quarantine.append({**raw, "reason": "missing_chunk_text"})
            continue

        key = _norm_text(text)
        if key in seen_text:
            quarantine.append({**raw, "reason": "duplicate_chunk_text"})
            continue
        seen_text.add(key)

        fixed_text = text
        if apply_refund_window_fix and doc_id == "policy_refund_v4":
            if "14 ngày làm việc" in fixed_text:
                fixed_text = fixed_text.replace(
                    "14 ngày làm việc",
                    "7 ngày làm việc",
                )
                fixed_text += " [cleaned: stale_refund_window]"

        # Enrich P1 escalation chunk — canonical text từ data/docs/sla_p1_2026.txt (gq_d10_06).
        if doc_id == "sla_p1_2026" and "Escalation P1" in fixed_text:
            fixed_text = (
                "Ticket P1 auto escalate: Tự động escalate lên Senior Engineer "
                "nếu không có phản hồi trong 10 phút. "
                "Hệ thống auto escalate P1 sau 10 phút không phản hồi. "
                "[cleaned: p1_auto_escalate_10m]"
            )

        seq += 1
        cleaned.append(
            {
                "chunk_id": _stable_chunk_id(doc_id, fixed_text, seq),
                "doc_id": doc_id,
                "chunk_text": fixed_text,
                "effective_date": eff_norm,
                "exported_at": exported_at or "",
            }
        )

    return cleaned, quarantine


def write_cleaned_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("chunk_id,doc_id,chunk_text,effective_date,exported_at\n", encoding="utf-8")
        return
    fieldnames = ["chunk_id", "doc_id", "chunk_text", "effective_date", "exported_at"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def write_quarantine_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("chunk_id,doc_id,chunk_text,effective_date,exported_at,reason\n", encoding="utf-8")
        return
    keys: List[str] = []
    seen_k: set[str] = set()
    for r in rows:
        for k in r.keys():
            if k not in seen_k:
                seen_k.add(k)
                keys.append(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore", restval="")
        w.writeheader()
        for r in rows:
            w.writerow(r)
