"""
product_manager.py
제품 관리 시스템

마케팅 캠페인의 중심이 되는 제품을 등록·조회·수정·삭제합니다.
모든 기능(A/B 테스트, 영상 생성, 채널 배포 등)은 product_id 기반으로 연결됩니다.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

import os
DB_DIR = os.getenv("PERSISTENT_DIR", str(Path(__file__).parent / "data"))
DB_PATH = Path(DB_DIR) / "marketing.db"


def init_product_db():
    """제품 테이블 초기화 및 마이그레이션."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id   TEXT    NOT NULL UNIQUE,
                name         TEXT    NOT NULL,
                description  TEXT    NOT NULL DEFAULT '',
                price        REAL    NOT NULL DEFAULT 0.0,
                category     TEXT    NOT NULL DEFAULT '기타',
                image_url    TEXT    DEFAULT NULL,
                target_age   TEXT    DEFAULT '20-40',
                keywords     TEXT    DEFAULT NULL,  -- JSON array
                active       INTEGER NOT NULL DEFAULT 1,
                created_at   TEXT    NOT NULL,
                updated_at   TEXT    NOT NULL
            )
        """)
        
        # custom_rules, last_published_at, original_url 컬럼 존재 검사 후 자동 추가
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(products)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if "custom_rules" not in columns:
            conn.execute("ALTER TABLE products ADD COLUMN custom_rules TEXT DEFAULT NULL")
            print("[ProductManager] products 테이블에 custom_rules 컬럼 마이그레이션 완료.")
            
        if "last_published_at" not in columns:
            conn.execute("ALTER TABLE products ADD COLUMN last_published_at TEXT DEFAULT NULL")
            print("[ProductManager] products 테이블에 last_published_at 컬럼 마이그레이션 완료.")
            
        if "original_url" not in columns:
            conn.execute("ALTER TABLE products ADD COLUMN original_url TEXT DEFAULT NULL")
            print("[ProductManager] products 테이블에 original_url 컬럼 마이그레이션 완료.")
            
        conn.commit()
    print("[ProductManager] DB table ready.")


def create_product(
    name: str,
    description: str,
    price: float,
    category: str = "기타",
    image_url: str | None = None,
    target_age: str = "20-40",
    keywords: list[str] | None = None,
    product_id: str | None = None,
    custom_rules: str | None = None,
    original_url: str | None = None,
) -> dict:
    """제품을 등록합니다."""
    now = datetime.now().isoformat()
    if not product_id:
        # 이름 기반 자동 ID 생성
        slug = name.lower().replace(" ", "-").replace("_", "-")[:20]
        product_id = f"{slug}-{now[11:19].replace(':', '')}"

    kw_json = json.dumps(keywords or [], ensure_ascii=False)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO products
            (product_id, name, description, price, category, image_url, target_age, keywords, custom_rules, original_url, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (product_id, name, description, price, category, image_url, target_age, kw_json, custom_rules, original_url, now, now),
        )
        conn.commit()

    product = get_product(product_id)
    print(f"[ProductManager] 제품 등록: {name} (ID: {product_id})")
    return product


def get_product(product_id: str) -> dict | None:
    """제품 단건 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM products WHERE product_id = ?", (product_id,)
        ).fetchone()

    if not row:
        return None

    p = dict(row)
    p["keywords"] = json.loads(p.get("keywords") or "[]")
    return p


def list_products(active_only: bool = True) -> list[dict]:
    """제품 목록 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        query = "SELECT * FROM products"
        if active_only:
            query += " WHERE active = 1"
        query += " ORDER BY created_at DESC"
        rows = conn.execute(query).fetchall()

    products = []
    for row in rows:
        p = dict(row)
        p["keywords"] = json.loads(p.get("keywords") or "[]")
        products.append(p)
    return products


def update_product(product_id: str, **kwargs) -> dict | None:
    """제품 정보를 수정합니다."""
    allowed = {"name", "description", "price", "category", "image_url", "target_age", "keywords", "active", "custom_rules", "last_published_at", "original_url"}
    updates = {k: v for k, v in kwargs.items() if k in allowed}

    if not updates:
        return get_product(product_id)

    if "keywords" in updates and isinstance(updates["keywords"], list):
        updates["keywords"] = json.dumps(updates["keywords"], ensure_ascii=False)

    updates["updated_at"] = datetime.now().isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [product_id]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            f"UPDATE products SET {set_clause} WHERE product_id = ?", values
        )
        conn.commit()

    print(f"[ProductManager] 제품 수정: {product_id}")
    return get_product(product_id)


def delete_product(product_id: str) -> bool:
    """제품을 비활성화(소프트 삭제)합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            "UPDATE products SET active = 0, updated_at = ? WHERE product_id = ?",
            (datetime.now().isoformat(), product_id),
        )
        conn.commit()
    print(f"[ProductManager] 제품 비활성화: {product_id}")
    return cursor.rowcount > 0


def get_product_context(product_id: str) -> str:
    """Ollama 프롬프트에 삽입할 제품 컨텍스트 문자열을 반환합니다."""
    p = get_product(product_id)
    if not p:
        return "혁신적인 제품"

    parts = [f"제품명: {p['name']}"]
    if p.get("description"):
        parts.append(f"설명: {p['description']}")
    if p.get("price"):
        parts.append(f"가격: {p['price']:,.0f}원")
    if p.get("category"):
        parts.append(f"카테고리: {p['category']}")
    if p.get("target_age"):
        parts.append(f"타겟 연령: {p['target_age']}대")
    if p.get("keywords"):
        parts.append(f"핵심 키워드: {', '.join(p['keywords'])}")

    return " | ".join(parts)
