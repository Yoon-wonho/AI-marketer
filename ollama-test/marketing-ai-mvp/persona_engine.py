"""
persona_engine.py
#5 초개인화 세그먼트 엔진

가상 고객 프로필(나이, 관심사, 구매력, 행동 패턴)을 입력받아
로컬 Ollama(gemma4:e2b)가 최적의 마케팅 세그먼트를 추천하고
해당 세그먼트에 맞는 개인화 카피를 즉시 생성합니다.
"""

import os
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

DB_PATH = Path(__file__).parent / "data" / "marketing.db"

# @local Ollama
client = OpenAI(
    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
)
LOCAL_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e2b")

VALID_SEGMENTS = ["price_sensitive", "quality_focused", "celebrity_influenced", "general"]


def init_persona_db():
    """페르소나 테이블 초기화."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS personas (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                persona_id      TEXT    NOT NULL UNIQUE,
                name            TEXT    NOT NULL,
                age             INTEGER NOT NULL,
                gender          TEXT    DEFAULT '미지정',
                interests       TEXT    NOT NULL,  -- JSON array
                purchase_power  TEXT    NOT NULL,  -- low | medium | high
                behavior_tags   TEXT    DEFAULT NULL,  -- JSON array
                recommended_seg TEXT    DEFAULT NULL,
                created_at      TEXT    NOT NULL
            )
        """)
        conn.commit()


def recommend_segment(
    age: int,
    interests: list[str],
    purchase_power: str = "medium",
    behavior_tags: list[str] | None = None,
    product_context: str = "혁신적인 제품",
) -> dict:
    """
    Ollama가 고객 프로필을 분석하여 최적 마케팅 세그먼트를 추천합니다.

    Args:
        age: 고객 나이
        interests: 관심사 목록 (예: ["음악", "여행", "패션"])
        purchase_power: 구매력 "low" | "medium" | "high"
        behavior_tags: 행동 태그 (예: ["충동구매", "리뷰확인", "할인탐색"])
        product_context: 제품 정보 문자열

    Returns:
        {
          "recommended_segment": str,
          "confidence": float,
          "reasoning": str,
          "alternative_segment": str,
          "personalized_hook": str  -- 한 줄 마케팅 훅
        }
    """
    behavior_str = ", ".join(behavior_tags or ["일반 소비"])
    interests_str = ", ".join(interests)

    prompt = f"""
다음 고객 프로필을 분석하여 최적의 마케팅 세그먼트를 추천하세요.

[고객 프로필]
- 나이: {age}세
- 관심사: {interests_str}
- 구매력: {purchase_power} (low=절약형 / medium=일반 / high=프리미엄 선호)
- 행동 패턴: {behavior_str}
- 대상 제품: {product_context}

[선택 가능한 세그먼트]
- price_sensitive: 가격·할인·가성비를 최우선으로 하는 소비자
- quality_focused: 품질·내구성·브랜드를 최우선으로 하는 소비자
- celebrity_influenced: 트렌드·SNS·인플루언서에 민감한 소비자
- general: 특별한 성향 없이 균형 잡힌 소비자

반드시 순수 JSON만 응답하세요:
{{
  "recommended_segment": "세그먼트명",
  "confidence": 0.0~1.0,
  "reasoning": "30자 이내 추천 이유",
  "alternative_segment": "차선 세그먼트명",
  "personalized_hook": "이 고객을 위한 30자 이내 마케팅 훅 문장"
}}
""".strip()

    try:
        response = client.chat.completions.create(
            model=LOCAL_MODEL,
            messages=[
                {"role": "system", "content": "당신은 마케팅 심리학 전문가입니다. 순수 JSON만 출력하세요."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = "\n".join(l for l in raw.split("\n") if not l.startswith("```")).strip()

        result = json.loads(raw)

        # 유효성 검사
        if result.get("recommended_segment") not in VALID_SEGMENTS:
            result["recommended_segment"] = "general"

        return result

    except Exception as e:
        print(f"[PersonaEngine] Ollama 오류: {e}")
        # 규칙 기반 폴백
        if purchase_power == "low":
            seg = "price_sensitive"
        elif purchase_power == "high":
            seg = "quality_focused"
        elif age < 30:
            seg = "celebrity_influenced"
        else:
            seg = "general"

        return {
            "recommended_segment": seg,
            "confidence": 0.6,
            "reasoning": "구매력·나이 기반 기본 추천",
            "alternative_segment": "general",
            "personalized_hook": f"{product_context}로 일상을 업그레이드하세요!",
        }


def create_persona(
    name: str,
    age: int,
    interests: list[str],
    purchase_power: str = "medium",
    gender: str = "미지정",
    behavior_tags: list[str] | None = None,
    product_context: str = "혁신적인 제품",
) -> dict:
    """페르소나를 생성하고 Ollama로 세그먼트를 자동 추천합니다."""
    persona_id = f"persona-{name}-{datetime.now().strftime('%H%M%S')}"

    recommendation = recommend_segment(age, interests, purchase_power, behavior_tags, product_context)

    now = datetime.now().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO personas
            (persona_id, name, age, gender, interests, purchase_power, behavior_tags, recommended_seg, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                persona_id, name, age, gender,
                json.dumps(interests, ensure_ascii=False),
                purchase_power,
                json.dumps(behavior_tags or [], ensure_ascii=False),
                recommendation["recommended_segment"],
                now,
            ),
        )
        conn.commit()

    return {
        "persona_id": persona_id,
        "name": name,
        "age": age,
        "gender": gender,
        "interests": interests,
        "purchase_power": purchase_power,
        "behavior_tags": behavior_tags or [],
        "recommendation": recommendation,
        "created_at": now,
    }


def list_personas() -> list[dict]:
    """저장된 페르소나 목록 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM personas ORDER BY created_at DESC").fetchall()

    result = []
    for row in rows:
        p = dict(row)
        p["interests"]     = json.loads(p.get("interests") or "[]")
        p["behavior_tags"] = json.loads(p.get("behavior_tags") or "[]")
        result.append(p)
    return result
