"""
prompt_manager.py
#8 프롬프트 관리 시스템

세그먼트별 Ollama 프롬프트를 DB에 저장하고 버전으로 관리합니다.
성과 데이터(CVR)를 기반으로 최고 성능 프롬프트를 자동 선택합니다.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "marketing.db"

# 기본 프롬프트 템플릿 (시드 데이터)
DEFAULT_PROMPTS = {
    "price_sensitive": {
        "system": "당신은 가성비를 극도로 중시하는 소비자를 위한 마케팅 전문가입니다. 할인, 절약, 가격 대비 효용을 강조하십시오.",
        "user_template": '제품 "{product}"에 대해 가격 민감형 고객을 위한 한국어 랜딩 카피를 JSON으로 작성하세요: {{"headline":"...","subheadline":"...","cta_text":"...","body_copy":"..."}}',
        "notes": "할인·가성비 강조 기본 템플릿",
    },
    "quality_focused": {
        "system": "당신은 최고 품질과 프리미엄 경험을 원하는 소비자를 위한 마케팅 전문가입니다. 장인 정신, 내구성, 탁월함을 강조하십시오.",
        "user_template": '제품 "{product}"에 대해 품질 중시형 고객을 위한 한국어 랜딩 카피를 JSON으로 작성하세요: {{"headline":"...","subheadline":"...","cta_text":"...","body_copy":"..."}}',
        "notes": "품질·프리미엄 강조 기본 템플릿",
    },
    "celebrity_influenced": {
        "system": "당신은 트렌드와 인플루언서에 민감한 소비자를 위한 마케팅 전문가입니다. 사회적 증거, 인기도, 라이프스타일을 강조하십시오.",
        "user_template": '제품 "{product}"에 대해 트렌드 민감형 고객을 위한 한국어 랜딩 카피를 JSON으로 작성하세요: {{"headline":"...","subheadline":"...","cta_text":"...","body_copy":"..."}}',
        "notes": "인플루언서·트렌드 강조 기본 템플릿",
    },
    "general": {
        "system": "당신은 폭넓은 소비자층을 위한 마케팅 전문가입니다. 범용적이고 설득력 있는 문구를 작성하십시오.",
        "user_template": '제품 "{product}"에 대한 한국어 랜딩 카피를 JSON으로 작성하세요: {{"headline":"...","subheadline":"...","cta_text":"...","body_copy":"..."}}',
        "notes": "범용 기본 템플릿",
    },
}


def init_prompt_db():
    """프롬프트 테이블을 초기화하고 기본 프롬프트를 시드합니다."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prompts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                prompt_id       TEXT    NOT NULL UNIQUE,
                segment         TEXT    NOT NULL,
                version         INTEGER NOT NULL DEFAULT 1,
                system_prompt   TEXT    NOT NULL,
                user_template   TEXT    NOT NULL,
                notes           TEXT    DEFAULT NULL,
                performance_cvr REAL    DEFAULT NULL,  -- 이 프롬프트로 생성된 카피의 평균 CVR
                usage_count     INTEGER DEFAULT 0,
                is_active       INTEGER DEFAULT 1,
                created_at      TEXT    NOT NULL
            )
        """)
        conn.commit()

        # 기본 프롬프트가 없으면 시드 데이터 삽입
        for segment, data in DEFAULT_PROMPTS.items():
            existing = conn.execute(
                "SELECT id FROM prompts WHERE segment = ? AND version = 1", (segment,)
            ).fetchone()

            if not existing:
                now = datetime.now().isoformat()
                prompt_id = f"{segment}-v1"
                conn.execute(
                    """
                    INSERT INTO prompts (prompt_id, segment, version, system_prompt, user_template, notes, created_at)
                    VALUES (?, ?, 1, ?, ?, ?, ?)
                    """,
                    (prompt_id, segment, data["system"], data["user_template"], data["notes"], now),
                )
        conn.commit()
    print("[PromptManager] DB ready with default prompts.")


def get_best_prompt(segment: str) -> dict:
    """
    해당 세그먼트에서 성과(CVR)가 가장 높은 활성 프롬프트를 반환합니다.
    성과 데이터가 없으면 최신 버전을 반환합니다.
    """
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row

        # CVR 기준 최고 성능 프롬프트
        row = conn.execute(
            """
            SELECT * FROM prompts
            WHERE segment = ? AND is_active = 1
            ORDER BY performance_cvr DESC NULLS LAST, version DESC
            LIMIT 1
            """,
            (segment,),
        ).fetchone()

    if not row:
        # 폴백: 기본 프롬프트 반환
        default = DEFAULT_PROMPTS.get(segment, DEFAULT_PROMPTS["general"])
        return {
            "prompt_id": f"{segment}-default",
            "segment": segment,
            "version": 0,
            "system_prompt": default["system"],
            "user_template": default["user_template"],
        }

    return dict(row)


def create_prompt_version(
    segment: str,
    system_prompt: str,
    user_template: str,
    notes: str = "",
) -> dict:
    """새 프롬프트 버전을 생성합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        # 현재 최대 버전 조회
        max_ver = conn.execute(
            "SELECT MAX(version) FROM prompts WHERE segment = ?", (segment,)
        ).fetchone()[0] or 0

        new_version = max_ver + 1
        prompt_id = f"{segment}-v{new_version}"
        now = datetime.now().isoformat()

        conn.execute(
            """
            INSERT INTO prompts (prompt_id, segment, version, system_prompt, user_template, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (prompt_id, segment, new_version, system_prompt, user_template, notes, now),
        )
        conn.commit()

    print(f"[PromptManager] 새 버전 생성: {prompt_id}")
    return get_prompt_by_id(prompt_id)


def update_prompt_performance(prompt_id: str, cvr: float, usage_delta: int = 1):
    """프롬프트의 성과(CVR)와 사용 횟수를 업데이트합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        existing = conn.execute(
            "SELECT performance_cvr, usage_count FROM prompts WHERE prompt_id = ?", (prompt_id,)
        ).fetchone()

        if existing:
            old_cvr, old_count = existing
            # 이동 평균으로 CVR 업데이트
            if old_cvr is None:
                new_cvr = cvr
            else:
                new_cvr = round((old_cvr * old_count + cvr * usage_delta) / (old_count + usage_delta), 4)

            conn.execute(
                "UPDATE prompts SET performance_cvr = ?, usage_count = usage_count + ? WHERE prompt_id = ?",
                (new_cvr, usage_delta, prompt_id),
            )
            conn.commit()


def list_prompts(segment: str | None = None) -> list[dict]:
    """프롬프트 목록 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if segment:
            rows = conn.execute(
                "SELECT * FROM prompts WHERE segment = ? ORDER BY version DESC", (segment,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM prompts ORDER BY segment, version DESC"
            ).fetchall()

    return [dict(r) for r in rows]


def get_prompt_by_id(prompt_id: str) -> dict | None:
    """ID로 프롬프트 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM prompts WHERE prompt_id = ?", (prompt_id,)).fetchone()
    return dict(row) if row else None


def build_prompt(segment: str, product_context: str) -> tuple[str, str, str]:
    """
    최고 성능 프롬프트를 가져와 제품 컨텍스트를 채워 반환합니다.

    Returns:
        (system_prompt, user_message, prompt_id)
    """
    prompt = get_best_prompt(segment)
    user_msg = prompt["user_template"].format(product=product_context)
    return prompt["system_prompt"], user_msg, prompt["prompt_id"]
