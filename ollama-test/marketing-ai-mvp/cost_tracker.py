"""
cost_tracker.py
#10 비용 최적화 모듈

Ollama API 호출당 토큰 수와 비용(로컬은 0원이지만 GPU 전기료 환산)을 기록하고,
세그먼트별 "토큰 비용 대비 CVR 효율"을 계산하여 최적 조합을 추천합니다.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "marketing.db"

# 전기료 기반 GPU 비용 환산 (임의값, 설정 가능)
# RTX 4090 기준: 약 350W, kWh당 130원 → 시간당 약 45원
# 토큰 생성 속도 약 30 tokens/sec → 1000 tokens ≈ 33초 ≈ 0.4원
KRW_PER_1K_TOKENS = float(0.4)


def init_cost_db():
    """비용 추적 테이블 초기화."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_calls (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                call_type       TEXT    NOT NULL,   -- copy_gen | ab_test | persona | video
                segment         TEXT    DEFAULT NULL,
                product_id      TEXT    DEFAULT NULL,
                prompt_id       TEXT    DEFAULT NULL,
                prompt_tokens   INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens    INTEGER DEFAULT 0,
                estimated_krw   REAL    DEFAULT 0.0,
                duration_ms     INTEGER DEFAULT 0,
                success         INTEGER DEFAULT 1,
                timestamp       TEXT    NOT NULL
            )
        """)
        conn.commit()
    print("[CostTracker] DB table ready.")


def record_call(
    call_type: str,
    prompt_tokens: int,
    completion_tokens: int,
    segment: str | None = None,
    product_id: str | None = None,
    prompt_id: str | None = None,
    duration_ms: int = 0,
    success: bool = True,
) -> dict:
    """API 호출을 기록합니다."""
    total = prompt_tokens + completion_tokens
    cost_krw = round(total / 1000 * KRW_PER_1K_TOKENS, 4)
    now = datetime.now().isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO api_calls
            (call_type, segment, product_id, prompt_id, prompt_tokens, completion_tokens,
             total_tokens, estimated_krw, duration_ms, success, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (call_type, segment, product_id, prompt_id, prompt_tokens, completion_tokens,
             total, cost_krw, duration_ms, 1 if success else 0, now),
        )
        conn.commit()

    return {
        "id": cursor.lastrowid,
        "call_type": call_type,
        "total_tokens": total,
        "estimated_krw": cost_krw,
        "timestamp": now,
    }


def get_cost_summary() -> dict:
    """전체 비용 요약을 반환합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        totals = conn.execute("""
            SELECT
                COUNT(*) AS total_calls,
                SUM(total_tokens) AS total_tokens,
                SUM(estimated_krw) AS total_krw,
                AVG(duration_ms) AS avg_duration_ms
            FROM api_calls WHERE success = 1
        """).fetchone()

        by_type = conn.execute("""
            SELECT call_type,
                COUNT(*) AS calls,
                SUM(total_tokens) AS tokens,
                SUM(estimated_krw) AS krw
            FROM api_calls WHERE success = 1
            GROUP BY call_type
        """).fetchall()

        by_segment = conn.execute("""
            SELECT segment,
                COUNT(*) AS calls,
                SUM(total_tokens) AS tokens,
                SUM(estimated_krw) AS krw
            FROM api_calls WHERE success = 1 AND segment IS NOT NULL
            GROUP BY segment
        """).fetchall()

    return {
        "total_calls": totals["total_calls"] or 0,
        "total_tokens": totals["total_tokens"] or 0,
        "total_krw": round(totals["total_krw"] or 0.0, 2),
        "avg_duration_ms": round(totals["avg_duration_ms"] or 0, 1),
        "by_type": [dict(r) for r in by_type],
        "by_segment": [dict(r) for r in by_segment],
    }


def get_efficiency_report() -> list[dict]:
    """
    세그먼트별 "토큰 비용 대비 CVR" 효율을 계산합니다.

    CVR 데이터(events 테이블)와 비용 데이터(api_calls 테이블)를 조인합니다.

    Returns:
        세그먼트별 효율 리스트 (효율 높은 순 정렬)
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        # 세그먼트별 CVR
        cvr_rows = conn.execute("""
            SELECT
                segment,
                COUNT(CASE WHEN event_type='view'    THEN 1 END) AS views,
                COUNT(CASE WHEN event_type='click'   THEN 1 END) AS clicks,
                COUNT(CASE WHEN event_type='convert' THEN 1 END) AS converts
            FROM events
            GROUP BY segment
        """).fetchall()

        # 세그먼트별 비용
        cost_rows = conn.execute("""
            SELECT segment, SUM(estimated_krw) AS total_krw
            FROM api_calls WHERE segment IS NOT NULL
            GROUP BY segment
        """).fetchall()

    cost_map = {r["segment"]: r["total_krw"] for r in cost_rows}

    report = []
    for row in cvr_rows:
        seg = row["segment"]
        views = row["views"] or 0
        converts = row["converts"] or 0
        cvr = round(converts / views * 100, 2) if views else 0.0
        krw = cost_map.get(seg, 0.0) or 0.0
        # 효율 = CVR / 비용 (비용 0이면 무한 효율 → 높게 설정)
        efficiency = round(cvr / krw, 2) if krw > 0 else (cvr * 100)

        report.append({
            "segment": seg,
            "views": views,
            "converts": converts,
            "cvr": cvr,
            "total_krw": round(krw, 4),
            "efficiency_score": efficiency,
        })

    # 효율 높은 순 정렬
    report.sort(key=lambda x: x["efficiency_score"], reverse=True)
    return report


def get_recommendation() -> dict:
    """비용 효율 기반 최적 세그먼트와 절감 팁을 반환합니다."""
    report = get_efficiency_report()
    summary = get_cost_summary()

    if not report:
        return {
            "best_segment": "general",
            "reason": "데이터 부족 — 랜딩 페이지를 방문시켜 데이터를 축적하세요.",
            "tips": [],
            "summary": summary,
        }

    best = report[0]
    tips = []

    if summary["total_krw"] > 1.0:
        tips.append(f"총 비용 {summary['total_krw']}원 발생 — 배치 카피 생성으로 중복 호출 최소화 권장")

    if len(report) > 1 and report[-1]["cvr"] == 0:
        tips.append(f"'{report[-1]['segment']}' 세그먼트 CVR 0% — 프롬프트 교체 또는 세그먼트 제거 권장")

    return {
        "best_segment": best["segment"],
        "best_cvr": best["cvr"],
        "efficiency_score": best["efficiency_score"],
        "reason": f"CVR {best['cvr']}%, 효율 점수 {best['efficiency_score']}",
        "all_segments": report,
        "tips": tips,
        "summary": summary,
    }
