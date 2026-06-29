"""
ab_test.py
Phase 2: A/B 테스트 자동화 — Ollama 기반 변형 카피 생성 및 관리

같은 제품에 대해 두 가지 세그먼트 변형(variant_a, variant_b)을 로컬
Ollama(gemma4:e2b)로 생성하고, 방문자에게 50/50으로 배분하여
어느 쪽이 더 높은 CTR/CVR을 보이는지 자동 비교합니다.
"""

import os
import json
import random
import sqlite3
from datetime import datetime
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

DB_DIR = os.getenv("PERSISTENT_DIR", str(Path(__file__).parent / "data"))
DB_PATH = Path(DB_DIR) / "marketing.db"

# @local: 로컬 Ollama 엔드포인트
client = OpenAI(
    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
)
LOCAL_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e2b")

SEGMENT_PAIRS = [
    ("price_sensitive", "quality_focused"),
    ("price_sensitive", "celebrity_influenced"),
    ("quality_focused", "celebrity_influenced"),
    ("general", "price_sensitive"),
]


def init_ab_db():
    """A/B 테스트 테이블을 초기화합니다."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ab_tests (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id     TEXT    NOT NULL UNIQUE,
                product_id  TEXT    NOT NULL,
                product_name TEXT   NOT NULL,
                segment_a   TEXT    NOT NULL,
                segment_b   TEXT    NOT NULL,
                copy_a      TEXT    NOT NULL,  -- JSON
                copy_b      TEXT    NOT NULL,  -- JSON
                status      TEXT    NOT NULL DEFAULT 'running',  -- running | completed
                winner      TEXT    DEFAULT NULL,  -- 'a' | 'b' | 'tie'
                created_at  TEXT    NOT NULL
            )
        """)
        conn.commit()
    print("[ABTest] DB table ready.")


def _generate_copy_for_segment(segment: str, product_name: str) -> dict:
    """Ollama로 특정 세그먼트의 카피를 생성합니다."""
    SEGMENT_CONTEXT = {
        "price_sensitive": "가성비, 할인, 절약을 극도로 강조하는 마케터",
        "quality_focused": "최고 품질, 장인 정신, 프리미엄을 강조하는 마케터",
        "celebrity_influenced": "트렌드, 인플루언서, 소셜 증거를 강조하는 마케터",
        "general": "폭넓은 고객층을 위한 범용 마케터",
    }

    system_prompt = f"당신은 {SEGMENT_CONTEXT.get(segment, '마케터')}입니다. 순수 JSON만 출력하고 다른 텍스트는 절대 쓰지 마세요."
    user_prompt = f"""
제품 "{product_name}"에 대한 랜딩 카피를 한국어로 작성하세요.
다음 JSON 형식으로만 응답하세요:
{{
  "headline": "30자 이내 메인 헤드라인",
  "subheadline": "50자 이내 서브 헤드라인",
  "cta_text": "10자 이내 버튼 텍스트",
  "body_copy": "100자 이내 본문 (핵심 이점 3가지 포함)"
}}
""".strip()

    try:
        response = client.chat.completions.create(
            model=LOCAL_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.5,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = "\n".join(
                l for l in raw.split("\n") if not l.startswith("```")
            ).strip()
        return json.loads(raw)
    except Exception as e:
        print(f"[ABTest] Ollama 오류 ({segment}): {e}")
        return {
            "headline": f"[{segment}] {product_name} — 지금 바로!",
            "subheadline": "최고의 선택을 내려보세요.",
            "cta_text": "구매하기",
            "body_copy": "탁월한 제품으로 일상을 혁신하세요.",
        }


def create_ab_test(product_id: str, product_name: str, segment_pair: tuple | None = None) -> dict:
    """
    A/B 테스트를 생성합니다. Ollama로 두 세그먼트의 카피를 각각 생성합니다.

    Args:
        product_id: 제품 ID
        product_name: 제품명
        segment_pair: (segment_a, segment_b) 튜플. None이면 자동 선택

    Returns:
        생성된 A/B 테스트 정보 dict
    """
    if segment_pair is None:
        segment_pair = random.choice(SEGMENT_PAIRS)

    seg_a, seg_b = segment_pair
    test_id = f"{product_id}_{seg_a}_vs_{seg_b}_{datetime.now().strftime('%H%M%S')}"

    print(f"[ABTest] 테스트 생성 중: {test_id}")
    print(f"         Variant A: {seg_a}")
    print(f"         Variant B: {seg_b}")

    # Ollama로 두 변형 카피 생성
    copy_a = _generate_copy_for_segment(seg_a, product_name)
    print(f"[ABTest] Variant A 생성 완료: {copy_a.get('headline', '')}")

    copy_b = _generate_copy_for_segment(seg_b, product_name)
    print(f"[ABTest] Variant B 생성 완료: {copy_b.get('headline', '')}")

    now = datetime.now().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO ab_tests
            (test_id, product_id, product_name, segment_a, segment_b,
             copy_a, copy_b, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?)
            """,
            (
                test_id, product_id, product_name, seg_a, seg_b,
                json.dumps(copy_a, ensure_ascii=False),
                json.dumps(copy_b, ensure_ascii=False),
                now,
            ),
        )
        conn.commit()

    return {
        "test_id": test_id,
        "product_id": product_id,
        "product_name": product_name,
        "variant_a": {"segment": seg_a, "copy": copy_a},
        "variant_b": {"segment": seg_b, "copy": copy_b},
        "status": "running",
        "created_at": now,
    }


def get_ab_variant(test_id: str) -> dict | None:
    """50/50 랜덤으로 A 또는 B 변형을 반환합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM ab_tests WHERE test_id = ?", (test_id,)
        ).fetchone()

    if not row:
        return None

    variant_key = random.choice(["a", "b"])
    copy = json.loads(row[f"copy_{variant_key}"])
    segment = row[f"segment_{variant_key}"]

    return {
        "test_id": test_id,
        "variant_id": variant_key,
        "segment": segment,
        "copy": copy,
    }


def get_ab_results(product_id: str) -> list[dict]:
    """특정 제품의 모든 A/B 테스트 결과를 반환합니다 (이벤트 통계 포함)."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        tests = conn.execute(
            "SELECT * FROM ab_tests WHERE product_id = ? ORDER BY created_at DESC",
            (product_id,),
        ).fetchall()

    results = []
    for test in tests:
        test_id = test["test_id"]

        # 이벤트 통계 조회
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            for var in ["a", "b"]:
                stats = conn.execute(
                    """
                    SELECT
                        COUNT(CASE WHEN event_type='view'    THEN 1 END) AS views,
                        COUNT(CASE WHEN event_type='click'   THEN 1 END) AS clicks,
                        COUNT(CASE WHEN event_type='convert' THEN 1 END) AS converts
                    FROM events
                    WHERE product_id = ? AND variant_id = ?
                    """,
                    (product_id, var),
                ).fetchone()

                views = stats["views"] or 0
                clicks = stats["clicks"] or 0
                converts = stats["converts"] or 0

                if var == "a":
                    stats_a = {
                        "views": views, "clicks": clicks, "converts": converts,
                        "ctr": round(clicks / views * 100, 2) if views else 0.0,
                        "cvr": round(converts / views * 100, 2) if views else 0.0,
                    }
                else:
                    stats_b = {
                        "views": views, "clicks": clicks, "converts": converts,
                        "ctr": round(clicks / views * 100, 2) if views else 0.0,
                        "cvr": round(converts / views * 100, 2) if views else 0.0,
                    }

        # 승자 판정
        winner = None
        if stats_a["views"] > 0 and stats_b["views"] > 0:
            if stats_a["cvr"] > stats_b["cvr"]:
                winner = "a"
            elif stats_b["cvr"] > stats_a["cvr"]:
                winner = "b"
            else:
                winner = "tie"

        results.append({
            "test_id": test_id,
            "product_id": product_id,
            "product_name": test["product_name"],
            "variant_a": {
                "segment": test["segment_a"],
                "copy": json.loads(test["copy_a"]),
                "stats": stats_a,
            },
            "variant_b": {
                "segment": test["segment_b"],
                "copy": json.loads(test["copy_b"]),
                "stats": stats_b,
            },
            "winner": winner,
            "status": test["status"],
            "created_at": test["created_at"],
        })

    return results


def list_all_tests() -> list[dict]:
    """모든 A/B 테스트 목록을 반환합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT test_id, product_id, product_name, segment_a, segment_b, status, created_at FROM ab_tests ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]
