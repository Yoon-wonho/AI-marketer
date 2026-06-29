"""
funnel_engine.py
개인화 퍼널 생성 AI

OpenAI SDK를 사용하지만, 실제 요청은 로컬 Ollama 엔드포인트
(http://localhost:11434/v1) 의 gemma4:e2b 모델로 라우팅됩니다.
"""

import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# @local: 로컬 Ollama 엔드포인트로 라우팅
client = OpenAI(
    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("OLLAMA_API_KEY", "ollama"),  # Ollama는 키 미검증
)

LOCAL_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e2b")

# 세그먼트별 한국어 시스템 프롬프트
SEGMENT_CONTEXT = {
    "price_sensitive": "당신은 가성비를 극도로 중시하는 소비자를 위한 마케팅 전문가입니다. 할인, 절약, 가격 대비 효용을 강조하십시오.",
    "quality_focused": "당신은 최고 품질과 프리미엄 경험을 원하는 소비자를 위한 마케팅 전문가입니다. 장인 정신, 내구성, 탁월함을 강조하십시오.",
    "celebrity_influenced": "당신은 트렌드와 인플루언서에 민감한 소비자를 위한 마케팅 전문가입니다. 사회적 증거, 인기도, 라이프스타일을 강조하십시오.",
    "general": "당신은 폭넓은 소비자층을 위한 마케팅 전문가입니다. 범용적이고 설득력 있는 문구를 작성하십시오.",
}


def generate_personalized_copy(user_segment: str, product_context: str = "혁신적인 제품", product_id: str | None = None) -> dict:
    """
    사용자의 세그먼트에 따라 개인화된 랜딩 페이지 카피를 생성합니다.
    
    Args:
        user_segment: 'price_sensitive' | 'quality_focused' | 'celebrity_influenced' | 'general'
        product_context: 제품 설명 (기본값: '혁신적인 제품')
        product_id: 최적화를 위한 제품 ID
    
    Returns:
        dict with keys: headline, subheadline, cta_text, body_copy
    """
    system_prompt = SEGMENT_CONTEXT.get(user_segment, SEGMENT_CONTEXT["general"])
    
    import random
    themes = [
        "유머러스하고 재치있는 톤",
        "전문적이고 객관적인 수치 강조 톤",
        "소비자의 결핍이나 문제를 짚어주는 공감형 감성 톤",
        "직설적이고 긴박감을 주는 기회 제시형 톤",
        "라이프스타일과 트렌디함을 뽐내는 세련된 톤"
    ]
    selected_theme = random.choice(themes)
    
    # A/B 테스트 최우수 성과 피드백 분석
    performance_feedback = ""
    if product_id:
        try:
            import ab_test
            results = ab_test.get_ab_results(product_id)
            if results:
                best_var = None
                best_cvr = -1.0
                best_seg = ""
                
                for r in results:
                    cvr_a = r["variant_a"]["stats"]["cvr"]
                    if cvr_a > best_cvr and cvr_a > 0:
                        best_cvr = cvr_a
                        best_var = r["variant_a"]
                        best_seg = r["variant_a"]["segment"]
                    
                    cvr_b = r["variant_b"]["stats"]["cvr"]
                    if cvr_b > best_cvr and cvr_b > 0:
                        best_cvr = cvr_b
                        best_var = r["variant_b"]
                        best_seg = r["variant_b"]["segment"]
                
                if best_var and best_cvr > 0:
                    performance_feedback = f"""
[과거 성과 데이터 피드백 (Performance Feedback)]
- 이 상품의 과거 테스트 결과, '{best_seg}' 고객층의 광고 성과(전환율 {best_cvr}%)가 가장 뛰어났습니다.
- 당시의 최우수 성과 광고 문안:
  * 메인 헤드라인: "{best_var['copy'].get('headline', '')}"
  * 서브 헤드라인: "{best_var['copy'].get('subheadline', '')}"
  * 본문 설명: "{best_var['copy'].get('body_copy', '')}"

반드시 이 성공적인 문안의 세일즈 강점과 소구 포인트를 계승하고, 이를 한층 보완하여 전환 성과가 더욱 증폭되도록 개량하여 작성하십시오.
"""
        except Exception as ex:
            print(f"[FunnelEngine] 성과 피드백 조회 실패: {ex}")
            
    user_prompt = f"""
다음 제품에 대해 고전환율 랜딩페이지 카피를 한국어로 작성하십시오.
제품 설명: {product_context}
대상 고객 유형: {user_segment}
마케팅 컨셉/톤앤매너: {selected_theme} (뻔한 광고 문구에서 탈피하여, 독창적이고 참신한 표현으로 매력을 극대화하십시오.)
{performance_feedback}

반드시 아래 JSON 형식으로만 응답하십시오. 다른 텍스트나 마크다운 코드블록 없이 순수 JSON만 출력하십시오:
{{
  "headline": "메인 헤드라인 (30자 이내, 강렬한 문장)",
  "subheadline": "서브 헤드라인 (50자 이내, 헤드라인 보완)",
  "cta_text": "클릭 유도 버튼 텍스트 (10자 이내)",
  "body_copy": "본문 설명 (100자 이내, 세 가지 핵심 이점 포함)"
}}
""".strip()

    try:
        response = client.chat.completions.create(
            model=LOCAL_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.75,
            max_tokens=1000,
        )
        
        raw_content = response.choices[0].message.content.strip()
        
        # JSON 파싱 (마크다운 코드블록 제거)
        if raw_content.startswith("```"):
            lines = raw_content.split("\n")
            raw_content = "\n".join(
                line for line in lines if not line.startswith("```")
            ).strip()
        
        import json
        parsed = json.loads(raw_content)
        return parsed
        
    except Exception as e:
        print(f"[FunnelEngine] Ollama 호출 오류: {e}")
        # 폴백 카피
        return {
            "headline": f"{product_context} - 지금 바로 경험하세요!",
            "subheadline": "오늘만의 특별한 기회를 놓치지 마세요.",
            "cta_text": "지금 구매하기",
            "body_copy": "탁월한 품질, 합리적인 가격, 빠른 배송으로 여러분의 일상을 혁신합니다.",
        }


def batch_generate_copies(product_context: str) -> dict:
    """모든 세그먼트에 대해 카피를 일괄 생성합니다."""
    segments = ["price_sensitive", "quality_focused", "celebrity_influenced", "general"]
    results = {}
    for seg in segments:
        print(f"[FunnelEngine] '{seg}' 세그먼트 카피 생성 중...")
        results[seg] = generate_personalized_copy(seg, product_context)
    return results


if __name__ == "__main__":
    import json
    print("=== 퍼널 엔진 테스트 (Ollama gemma4:e2b) ===\n")
    copy = generate_personalized_copy("price_sensitive", "초경량 무선 노이즈캔슬링 이어폰")
    print(json.dumps(copy, ensure_ascii=False, indent=2))
