"""
tracking.py
Phase 1: 피드백 루프 — SQLite 기반 이벤트 추적 모듈

랜딩 페이지의 View / Click / Convert 이벤트를 DB에 기록하고
세그먼트별 CTR, CVR 통계를 계산합니다.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

import os
DB_DIR = os.getenv("PERSISTENT_DIR", str(Path(__file__).parent / "data"))
DB_PATH = Path(DB_DIR) / "marketing.db"


def init_db():
    """DB와 테이블을 초기화합니다. 서버 시작 시 1회 실행."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id  TEXT    NOT NULL,
                segment     TEXT    NOT NULL DEFAULT 'general',
                event_type  TEXT    NOT NULL,   -- view | click | convert
                variant_id  TEXT    DEFAULT NULL,  -- A/B 테스트 변형 ID
                meta        TEXT    DEFAULT NULL,  -- JSON 메타데이터 (선택)
                timestamp   TEXT    NOT NULL
            )
        """)
        conn.commit()
    print(f"[Tracking] DB initialized at {DB_PATH}")


def record_event(
    product_id: str,
    event_type: str,
    segment: str = "general",
    variant_id: str | None = None,
    meta: dict | None = None,
) -> dict:
    """
    이벤트를 DB에 기록합니다.

    Args:
        product_id: 제품 ID
        event_type: 'view' | 'click' | 'convert'
        segment: 사용자 세그먼트
        variant_id: A/B 테스트 변형 ID (없으면 None)
        meta: 추가 메타데이터 dict

    Returns:
        기록된 이벤트 dict
    """
    now = datetime.now().isoformat()
    meta_str = json.dumps(meta, ensure_ascii=False) if meta else None

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO events (product_id, segment, event_type, variant_id, meta, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (product_id, segment, event_type, variant_id, meta_str, now),
        )
        event_id = cursor.lastrowid
        conn.commit()

    event = {
        "id": event_id,
        "product_id": product_id,
        "segment": segment,
        "event_type": event_type,
        "variant_id": variant_id,
        "timestamp": now,
    }
    print(f"[Tracking] {event_type.upper()} | {product_id} | seg={segment} | var={variant_id}")
    return event


def get_stats(product_id: str | None = None) -> dict:
    """
    전체 또는 특정 제품의 이벤트 통계를 반환합니다.

    Returns:
        {
          "total_views": int,
          "total_clicks": int,
          "total_converts": int,
          "overall_ctr": float,   # click-through rate (클릭/노출)
          "overall_cvr": float,   # conversion rate (전환/노출)
          "by_segment": { segment: { views, clicks, converts, ctr, cvr } },
          "recent_events": [ ... ]  # 최근 20건
        }
    """
    where = "WHERE product_id = ?" if product_id else ""
    params = (product_id,) if product_id else ()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        # 전체 집계
        totals = conn.execute(
            f"""
            SELECT
                COUNT(CASE WHEN event_type='view'    THEN 1 END) AS views,
                COUNT(CASE WHEN event_type='click'   THEN 1 END) AS clicks,
                COUNT(CASE WHEN event_type='convert' THEN 1 END) AS converts
            FROM events {where}
            """,
            params,
        ).fetchone()

        views = totals["views"] or 0
        clicks = totals["clicks"] or 0
        converts = totals["converts"] or 0

        # 세그먼트별 집계
        seg_rows = conn.execute(
            f"""
            SELECT
                segment,
                COUNT(CASE WHEN event_type='view'    THEN 1 END) AS views,
                COUNT(CASE WHEN event_type='click'   THEN 1 END) AS clicks,
                COUNT(CASE WHEN event_type='convert' THEN 1 END) AS converts
            FROM events {where}
            GROUP BY segment
            """,
            params,
        ).fetchall()

        by_segment = {}
        for row in seg_rows:
            seg_views = row["views"] or 0
            seg_clicks = row["clicks"] or 0
            seg_converts = row["converts"] or 0
            by_segment[row["segment"]] = {
                "views": seg_views,
                "clicks": seg_clicks,
                "converts": seg_converts,
                "ctr": round(seg_clicks / seg_views * 100, 2) if seg_views else 0.0,
                "cvr": round(seg_converts / seg_views * 100, 2) if seg_views else 0.0,
            }

        # 최근 이벤트 20건
        recent = conn.execute(
            f"""
            SELECT id, product_id, segment, event_type, variant_id, timestamp
            FROM events {where}
            ORDER BY id DESC LIMIT 20
            """,
            params,
        ).fetchall()

        recent_events = [dict(r) for r in recent]

    return {
        "product_id": product_id or "all",
        "total_views": views,
        "total_clicks": clicks,
        "total_converts": converts,
        "overall_ctr": round(clicks / views * 100, 2) if views else 0.0,
        "overall_cvr": round(converts / views * 100, 2) if views else 0.0,
        "by_segment": by_segment,
        "recent_events": recent_events,
    }


def get_recent_events(limit: int = 30) -> list[dict]:
    """SSE 스트리밍용 최신 이벤트 리스트를 반환합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, product_id, segment, event_type, variant_id, timestamp
            FROM events
            ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def export_training_data_jsonl(product_id: str | None = None) -> str:
    """
    성과(CVR)가 측정된 A/B 테스트 카피 데이터를 Ollama 학습용 JSONL 형식으로 내보냅니다.
    """
    where_test = "WHERE product_id = ?" if product_id else ""
    params = (product_id,) if product_id else ()

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        tests = conn.execute(
            f"SELECT test_id, product_id, product_name, segment_a, segment_b, copy_a, copy_b FROM ab_tests {where_test}",
            params
        ).fetchall()

    jsonl_lines = []
    
    for test in tests:
        t_id = test["test_id"]
        prod_id = test["product_id"]
        prod_name = test["product_name"]
        
        # A, B 각각의 이벤트 수 집계
        for var in ["a", "b"]:
            seg = test[f"segment_{var}"]
            copy_data = json.loads(test[f"copy_{var}"])
            
            with sqlite3.connect(DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                stats = conn.execute(
                    """
                    SELECT 
                        COUNT(CASE WHEN event_type='view' THEN 1 END) AS views,
                        COUNT(CASE WHEN event_type='convert' THEN 1 END) AS converts
                    FROM events
                    WHERE product_id = ? AND variant_id = ? AND segment = ?
                    """,
                    (prod_id, var, seg)
                ).fetchone()
                
            views = stats["views"] or 0
            converts = stats["converts"] or 0
            cvr = (converts / views) if views > 0 else 0.0
            
            # 성과 등급 판정
            if cvr >= 0.05:
                performance = "Excellent"
            elif cvr >= 0.02:
                performance = "Good"
            elif views > 5 and cvr < 0.01:
                performance = "Poor"
            else:
                performance = "Average"
                
            # Chat Fine-Tuning Format 생성
            system_prompt = f"당신은 {seg} 세그먼트를 타겟팅하는 마케팅 카피라이팅 AI 전문가입니다."
            user_prompt = f"제품: {prod_name}\n타겟 고객: {seg}\n요청: CVR {performance} 수준의 마케팅 헤드라인과 본문을 작성하세요."
            
            assistant_response = json.dumps({
                "headline": copy_data.get("headline", ""),
                "subheadline": copy_data.get("subheadline", ""),
                "cta_text": copy_data.get("cta_text", ""),
                "body_copy": copy_data.get("body_copy", "")
            }, ensure_ascii=False)
            
            row_dict = {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                    {"role": "assistant", "content": assistant_response}
                ],
                "meta": {
                    "cvr": round(cvr * 100, 2),
                    "views": views,
                    "converts": converts,
                    "performance": performance
                }
            }
            jsonl_lines.append(json.dumps(row_dict, ensure_ascii=False))
            
    return "\n".join(jsonl_lines)

