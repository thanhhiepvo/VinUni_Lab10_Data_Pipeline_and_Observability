# Kiến trúc pipeline — Lab Day 10

**Nhóm:** CS + IT Helpdesk Data Platform  
**Cập nhật:** 2026-06-10

---

## 1. Sơ đồ luồng

```mermaid
flowchart LR
  RAW["data/raw/policy_export_dirty.csv\n247 records · 5 nguồn + noise"]
  CLEAN["transform/cleaning_rules.py\nallowlist · parse date · quarantine"]
  QUAR["artifacts/quarantine/\n212 records"]
  EXP["quality/expectations.py\nhalt / warn"]
  EMBED["ChromaDB day10_kb\nupsert chunk_id + prune"]
  MAN["artifacts/manifests/\nrun_id + latest_exported_at"]
  FRESH["monitoring/freshness_check.py\nSLA 24h"]
  SERV["Day 08/09 retrieval\ngrading_run.py"]

  RAW --> CLEAN
  CLEAN --> QUAR
  CLEAN --> EXP
  EXP -->|PASS| EMBED
  EXP -->|HALT| QUAR
  EMBED --> MAN
  MAN --> FRESH
  EMBED --> SERV
```

**Điểm đo freshness:** boundary **publish** — đọc `latest_exported_at` từ manifest sau embed.  
**run_id:** UTC timestamp (`2026-06-10T07-46Z`) ghi trong log, manifest, và metadata Chroma.

---

## 2. Ranh giới trách nhiệm

| Thành phần | Input | Output | Owner nhóm |
|------------|-------|--------|--------------|
| Ingest | `policy_export_dirty.csv` | raw row dicts + log counts | Ingestion Owner |
| Transform | raw rows | `cleaned_*.csv`, `quarantine_*.csv` | Cleaning Owner |
| Quality | cleaned rows | expectation results (halt/warn) | Quality Owner |
| Embed | cleaned CSV | Chroma collection `day10_kb` | Embed Owner |
| Monitor | manifest JSON | PASS/WARN/FAIL freshness | Monitoring Owner |

---

## 3. Idempotency & rerun

- Embed **upsert** theo `chunk_id` — rerun cùng dữ liệu không nhân đôi vector.
- **Prune:** xóa id có trong Chroma nhưng không còn trong cleaned run hiện tại (`embed_prune_removed` trong log).
- Rerun `final-clean` 2 lần: `cleaned_records=35`, `embed_upsert count=35`, không phình collection.

---

## 4. Liên hệ Day 09

- Cùng corpus CS + IT Helpdesk (`data/docs/`).
- Day 10 xử lý **export bẩn** (CSV) trước khi embed; Day 09 agent đọc vector store.
- Collection tách biệt: `day10_kb` (không ghi đè `day09` collection).
- Sau pipeline Day 10 pass, retrieval trả đúng version policy → agent Day 09 không cần sửa prompt.

---

## 5. Rủi ro đã biết

- `exported_at` trong CSV mẫu là snapshot tháng 4/2026 → freshness **FAIL** với SLA 24h (dữ liệu cố ý cũ).
- Embedding `all-MiniLM-L6-v2` có thể xếp hạng chunk IT FAQ cao hơn SLA escalation nếu không enrich canonical text.
