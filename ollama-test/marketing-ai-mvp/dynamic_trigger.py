"""
dynamic_trigger.py
#2 동적 트리거 고도화

날씨 기온 외에 SNS 트렌드 점수(Mock)와 경쟁사 가격 변동(Mock)을
복합 스코어링하여 캠페인 우선순위를 자동 결정합니다.
.env에 실제 API 키 설정 시 자동 전환됩니다.
"""

import os
import random
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Seoul")


# ─── 날씨 데이터 ─────────────────────────────────────────────
def get_weather(city: str = DEFAULT_CITY) -> dict:
    if not OPENWEATHER_API_KEY or OPENWEATHER_API_KEY == "YOUR_API_KEY_HERE":
        temp = round(random.uniform(15.0, 38.0), 1)
        return {"city": city, "temp": temp, "desc": "맑음 (Mock)", "_mock": True}

    try:
        url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric&lang=kr"
        r = requests.get(url, timeout=8).json()
        return {"city": city, "temp": r["main"]["temp"], "desc": r["weather"][0]["description"], "_mock": False}
    except Exception:
        temp = round(random.uniform(15.0, 38.0), 1)
        return {"city": city, "temp": temp, "desc": "맑음 (Mock)", "_mock": True}


# ─── SNS 트렌드 점수 (Mock / Google Trends API 연동 가능) ────
TREND_KEYWORDS = {
    "여름": lambda: random.uniform(0.3, 1.0) if datetime.now().month in [6, 7, 8] else random.uniform(0.1, 0.4),
    "겨울": lambda: random.uniform(0.3, 1.0) if datetime.now().month in [11, 12, 1] else random.uniform(0.1, 0.4),
    "할인": lambda: random.uniform(0.5, 0.9),
    "신제품": lambda: random.uniform(0.4, 0.85),
    "트렌드": lambda: random.uniform(0.3, 0.8),
}


def get_trend_score(keywords: list[str]) -> dict:
    """
    키워드별 SNS 트렌드 점수를 반환합니다 (0.0~1.0).
    실제 Google Trends / Naver DataLab API로 교체 가능합니다.
    """
    scores = {}
    for kw in keywords:
        if kw in TREND_KEYWORDS:
            scores[kw] = round(TREND_KEYWORDS[kw](), 3)
        else:
            scores[kw] = round(random.uniform(0.2, 0.7), 3)

    avg = round(sum(scores.values()) / len(scores), 3) if scores else 0.5
    return {
        "keywords": scores,
        "average_score": avg,
        "_mock": True,
    }


# ─── 경쟁사 가격 모니터링 (Mock / 쿠팡 파트너스 API 연동 가능) ─
def get_competitor_price_signal(product_name: str, our_price: float) -> dict:
    """
    경쟁사 가격 변동 신호를 반환합니다.
    실제 쿠팡/네이버쇼핑 API로 교체 가능합니다.
    """
    # Mock: 경쟁사 가격을 우리 가격의 ±30% 범위에서 랜덤 생성
    competitor_price = round(our_price * random.uniform(0.7, 1.3), 0)
    price_diff_pct = round((our_price - competitor_price) / competitor_price * 100, 1)

    if price_diff_pct > 10:
        signal = "우리가 비쌈 — 할인 캠페인 추천"
        urgency = 0.85
    elif price_diff_pct < -10:
        signal = "우리가 저렴 — 가격 비교 광고 강조 추천"
        urgency = 0.75
    else:
        signal = "가격 동등 — 품질 차별화 캠페인 권장"
        urgency = 0.5

    return {
        "product_name": product_name,
        "our_price": our_price,
        "competitor_price": competitor_price,
        "price_diff_pct": price_diff_pct,
        "signal": signal,
        "urgency_score": urgency,
        "_mock": True,
    }


# ─── 복합 트리거 스코어링 ────────────────────────────────────
def composite_trigger_score(
    city: str = DEFAULT_CITY,
    keywords: list[str] | None = None,
    product_name: str = "제품",
    our_price: float = 50000.0,
    temp_threshold: float = 28.0,
) -> dict:
    """
    날씨 + 트렌드 + 경쟁가 신호를 종합하여 캠페인 우선순위 점수를 계산합니다.

    Returns:
        {
          "total_score": 0.0~1.0,
          "should_trigger": bool,
          "recommended_segment": str,
          "signals": {...}
        }
    """
    weather = get_weather(city)
    trend = get_trend_score(keywords or ["신제품", "트렌드"])
    price_signal = get_competitor_price_signal(product_name, our_price)

    # 점수 계산
    temp_score = min(1.0, max(0.0, (weather["temp"] - 15) / 25))  # 15도=0, 40도=1
    trend_score = trend["average_score"]
    price_score = price_signal["urgency_score"]

    total_score = round(temp_score * 0.35 + trend_score * 0.35 + price_score * 0.30, 3)
    should_trigger = total_score >= 0.55

    # 세그먼트 추천 로직
    if price_signal["price_diff_pct"] > 10:
        recommended_seg = "price_sensitive"  # 우리가 비쌈 → 할인 강조
    elif price_signal["price_diff_pct"] < -10:
        recommended_seg = "quality_focused"   # 우리가 저렴 → 품질 강조
    elif trend_score > 0.7:
        recommended_seg = "celebrity_influenced"  # 트렌드 강함 → 인플루언서
    else:
        recommended_seg = "general"

    return {
        "total_score": total_score,
        "should_trigger": should_trigger,
        "recommended_segment": recommended_seg,
        "trigger_reason": _build_reason(total_score, weather, trend, price_signal),
        "signals": {
            "weather": weather,
            "trend": trend,
            "price": price_signal,
        },
        "scores": {
            "temp_score": round(temp_score, 3),
            "trend_score": trend_score,
            "price_score": price_score,
        },
        "timestamp": datetime.now().isoformat(),
    }


def _build_reason(score, weather, trend, price) -> str:
    reasons = []
    if weather["temp"] >= 28:
        reasons.append(f"기온 {weather['temp']}°C (고온)")
    if trend["average_score"] >= 0.6:
        reasons.append(f"트렌드 점수 {trend['average_score']}")
    if price["urgency_score"] >= 0.7:
        reasons.append(price["signal"])
    return " + ".join(reasons) if reasons else f"복합 스코어 {score} (임계값 미달)"
