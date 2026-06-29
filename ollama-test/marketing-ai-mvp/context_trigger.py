"""
context_trigger.py
컨텍스트 트리거 하이퍼 스케일러

외부 데이터(날씨, 트렌드 등)를 모니터링하고, 임계값 초과 시
마케팅 캠페인을 자동으로 활성화합니다.
"""

import os
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Seoul")
WEATHER_API_BASE = "https://api.openweathermap.org/data/2.5/weather"


def get_current_weather(city: str = DEFAULT_CITY) -> dict | None:
    """
    OpenWeatherMap API에서 현재 날씨 데이터를 가져옵니다.
    API 키가 없으면 Mock 데이터를 반환합니다.
    """
    if not OPENWEATHER_API_KEY or OPENWEATHER_API_KEY == "YOUR_API_KEY_HERE":
        print("[ContextTrigger] API 키 없음 - Mock 날씨 데이터 사용")
        return _mock_weather_data(city)
    
    try:
        url = f"{WEATHER_API_BASE}?q={city}&appid={OPENWEATHER_API_KEY}&units=metric&lang=kr"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"[ContextTrigger] 날씨 API 오류: {e}. Mock 데이터 사용.")
        return _mock_weather_data(city)


def _mock_weather_data(city: str) -> dict:
    """실제 API 없이 테스트할 수 있는 Mock 날씨 데이터."""
    import random
    mock_temp = round(random.uniform(18.0, 38.0), 1)
    return {
        "name": city,
        "main": {
            "temp": mock_temp,
            "humidity": random.randint(30, 80),
        },
        "weather": [{"description": "맑음 (Mock)"}],
        "_is_mock": True,
    }


def check_weather_and_trigger(
    city: str = DEFAULT_CITY,
    threshold_temp: float = 30.0,
    on_trigger_callback=None,
) -> dict:
    """
    현재 기온이 임계값 이상이면 광고 캠페인 트리거를 활성화합니다.
    
    Args:
        city: 확인할 도시명
        threshold_temp: 트리거 임계 온도 (기본값: 30도)
        on_trigger_callback: 트리거 시 실행할 콜백 함수
    
    Returns:
        dict with trigger result info
    """
    weather = get_current_weather(city)
    
    if not weather:
        return {"triggered": False, "error": "날씨 데이터 수집 실패"}
    
    current_temp = weather["main"]["temp"]
    description = weather.get("weather", [{}])[0].get("description", "알 수 없음")
    is_mock = weather.get("_is_mock", False)
    
    result = {
        "triggered": False,
        "city": city,
        "current_temp": current_temp,
        "threshold_temp": threshold_temp,
        "weather_description": description,
        "is_mock_data": is_mock,
        "timestamp": datetime.now().isoformat(),
    }
    
    if current_temp >= threshold_temp:
        print(f"🔥 [{city}] 현재 기온 {current_temp}°C! (임계값: {threshold_temp}°C)")
        print("   → 광고 입찰가 상향 및 여름 캠페인 활성화!")
        result["triggered"] = True
        result["action"] = "summer_campaign_activated"
        result["message"] = f"기온 {current_temp}°C 감지 — 여름 마케팅 캠페인 가동"
        
        if on_trigger_callback:
            on_trigger_callback(result)
    else:
        print(f"🌤️ [{city}] 현재 기온 {current_temp}°C (임계값 {threshold_temp}°C 미만 — 대기 중)")
        result["message"] = f"기온 {current_temp}°C — 임계값 미달, 캠페인 유지"
    
    return result


def check_multiple_triggers(cities: list[str] = None, threshold_temp: float = 30.0) -> list[dict]:
    """여러 도시를 동시에 모니터링합니다."""
    if cities is None:
        cities = [DEFAULT_CITY, "Busan", "Incheon"]
    
    results = []
    for city in cities:
        result = check_weather_and_trigger(city, threshold_temp)
        results.append(result)
    
    triggered_cities = [r["city"] for r in results if r.get("triggered")]
    if triggered_cities:
        print(f"\n✅ 트리거 활성화 도시: {', '.join(triggered_cities)}")
    else:
        print("\n⏳ 트리거 활성화된 도시 없음 — 다음 체크 대기")
    
    return results


if __name__ == "__main__":
    print("=== 컨텍스트 트리거 테스트 ===\n")
    result = check_weather_and_trigger(threshold_temp=25.0)
    import json
    print(json.dumps(result, ensure_ascii=False, indent=2))
