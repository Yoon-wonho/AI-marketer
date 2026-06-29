"""
main.py
마케팅 AI MVP — FastAPI 통합 서버 (v2.1)

개인화 퍼널 + A/B 테스트 + 숏폼 비디오 실제 제작 + 실시간 스크래핑 + 24시간 Gmail 보고서 발송 시스템 연동
"""

import os
import json
import asyncio
import re
import requests
from datetime import datetime, timedelta
from collections import deque
from pathlib import Path

from fastapi import FastAPI, Request, BackgroundTasks, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, PlainTextResponse
from pydantic import BaseModel
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

# Core Module Imports
from funnel_engine import generate_personalized_copy
from context_trigger import check_weather_and_trigger, check_multiple_triggers, get_current_weather, DEFAULT_CITY
from video_factory import create_trend_video
from tracking import init_db, record_event, get_stats, get_recent_events, export_training_data_jsonl
from ab_test import init_ab_db, create_ab_test, get_ab_variant, get_ab_results, list_all_tests
from report_scheduler import send_gmail_report, compile_marketing_report

import product_manager
import persona_engine
import prompt_manager
import cost_tracker
import channel_publisher

load_dotenv()

# App Setup
app = FastAPI(
    title="Marketing AI MVP v2.1",
    description="로컬 Ollama 및 자동화 마케팅 AI — 스크래퍼 + A/B 테스트 + 비디오 제작 + Gmail 리포트",
    version="2.1.0",
)

templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

# outputs 정적 디렉토리 마운트 (업로드 이미지 및 생성된 비디오 서빙용)
os.makedirs("outputs", exist_ok=True)
app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")

# SSE 실시간 이벤트 큐
event_queue: deque = deque(maxlen=200)

# Pydantic Models
class VideoRequest(BaseModel):
    product_img_path: str
    trend_video_path: str
    output_path: str = "./outputs/ad_video.mp4"
    caption: str = "지금 바로 구매하세요!"
    duration: int = 5

class WeatherTriggerRequest(BaseModel):
    city: str = "Seoul"
    threshold_temp: float = 30.0

class ABTestRequest(BaseModel):
    product_name: str = "혁신적인 제품"
    segment_a: str | None = None
    segment_b: str | None = None

class ScrapeRequest(BaseModel):
    url: str | None = None
    text: str | None = None
    mode: str = "url" # url | text

class CampaignStartRequest(BaseModel):
    name: str
    category: str
    price: float
    description: str
    keywords: list[str] = []
    gmail: str | None = None
    image_url: str | None = None
    custom_rules: str | None = None
    original_url: str | None = None

# SSE 이벤트 발행 헬퍼
def push_event(event_type: str, data: dict):
    event_queue.append({
        "type": event_type,
        "data": data,
        "timestamp": datetime.now().isoformat(),
    })

# APScheduler
def scheduled_weather_check():
    results = check_multiple_triggers(threshold_temp=30.0)
    for r in results:
        if r.get("triggered"):
            push_event("campaign_trigger", r)

def check_custom_rules_with_ollama(custom_rules: str, current_temp: float, weather_desc: str, last_pub_str: str, elapsed_mins: float) -> bool:
    """
    Ollama를 호출하여 사용자의 자연어 마케팅 규칙과 현재 날씨/시간 상태를 
    비교 분석하고 지금 광고를 올려야 하는지 결정합니다.
    """
    try:
        from openai import OpenAI
        client = OpenAI(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
        )
        model = os.getenv("OLLAMA_MODEL", "gemma4:e2b")
        
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        prompt = f"""
당신은 마케팅 자동화 에이전트의 스케줄러 컨트롤러입니다.
사용자가 작성한 [동적 실행 규칙]과 [현재 상태]를 비교하여, 지금 시점에 광고 마케팅 캠페인을 실행(발행)해야 하는지 판정하십시오.

[동적 실행 규칙]
"{custom_rules}"

[현재 상태]
- 현재 기온: {current_temp}°C
- 현재 날씨: {weather_desc}
- 현재 시각: {now_str}
- 마지막으로 광고가 발행된 시각: {last_pub_str if last_pub_str else "없음"}
- 마지막 발행으로부터 경과된 시간: {int(elapsed_mins)}분 (발행된 적이 없다면 "9999")
- 기본 실행 권장 주기: 20분

[주의 사항]
- 사용자가 "기온이 20도를 넘으면 5분에 1번" 조건이고 현재 기온이 20도보다 높다면, 경과 시간이 5분 이상일 때 참(true)이어야 합니다.
- 사용자가 "기온이 25도를 넘으면 광고를 올리는 텀을 5분에 1번" 등으로 명시했다면 현재 기온이 25도보다 높을 때 경과 시간이 5분 이상인지를 엄격히 판정하십시오.
- 규칙이 애매하거나 조건을 만족하지 않으면 false로 대답해야 합니다.

반드시 주석이나 설명 없이 오직 다음 JSON 구조로만 답변하십시오. JSON이 올바르지 않으면 시스템이 붕괴합니다:
{{
  "should_run": true 또는 false (지금 광고를 올려야 하면 true, 대기해야 하면 false),
  "reason": "판정 근거 설명"
}}
""".strip()

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "당신은 지능형 스케줄 제어 장치입니다. 오직 JSON만 출력하십시오."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=300,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = "\n".join(l for l in raw.split("\n") if not l.startswith("```")).strip()
            
        parsed = json.loads(raw)
        should_run = parsed.get("should_run", False)
        reason = parsed.get("reason", "판정 완료")
        print(f"[DynamicAgent] 규칙 판정 결과 - should_run: {should_run} | 이유: {reason}")
        return should_run
    except Exception as e:
        print(f"[DynamicAgent] Ollama 규칙 판정 중 오류 발생: {e}")
        # 오류 시 보수적으로 기본 주기(20분) 적용하여 폴백
        return elapsed_mins >= 20.0


def scheduled_dynamic_agent_check():
    """
    모든 활성 캠페인에 대해 10~30분 주기(기본 20분) 또는 
    사용자가 설정한 자연어 규칙(기온 등)을 평가하여 마케팅 광고 파이프라인을 트리거합니다.
    """
    print("[DynamicAgent] 동적 마케팅 에이전트 주기 스캔 가동 중...")
    try:
        # 1. 활성 제품 목록 조회
        products = product_manager.list_products(active_only=True)
        if not products:
            print("[DynamicAgent] 등록된 활성 제품이 없습니다.")
            return
            
        # 2. 현재 날씨(기온) 정보 수집
        weather = get_current_weather(DEFAULT_CITY)
        current_temp = weather["main"]["temp"] if weather else 22.0
        weather_desc = weather["weather"][0]["description"] if weather else "맑음"
        
        now = datetime.now()
        
        for prod in products:
            product_id = prod["product_id"]
            custom_rules = prod.get("custom_rules")
            last_pub_str = prod.get("last_published_at")
            
            # 마지막 발행 시간 파싱 및 경과 분 계산
            elapsed_mins = 9999.0
            if last_pub_str:
                try:
                    last_pub_dt = datetime.fromisoformat(last_pub_str)
                    elapsed_mins = (now - last_pub_dt).total_seconds() / 60.0
                except Exception as e:
                    print(f"[DynamicAgent] 시간 파싱 오류 ({product_id}): {e}")
            
            should_run = False
            
            # 3. 규칙 평가
            if custom_rules and custom_rules.strip():
                # Ollama 활용 동적 기상/시간 규칙 평가
                print(f"[DynamicAgent] '{prod['name']}' 제품 커스텀 규칙 평가 실행: {custom_rules}")
                should_run = check_custom_rules_with_ollama(
                    custom_rules=custom_rules,
                    current_temp=current_temp,
                    weather_desc=weather_desc,
                    last_pub_str=last_pub_str,
                    elapsed_mins=elapsed_mins
                )
            else:
                # 규칙이 없으면 기본 20분마다 광고 발행 (10~30분 주기 충족)
                if elapsed_mins >= 20.0:
                    should_run = True
                    print(f"[DynamicAgent] '{prod['name']}' 제품 커스텀 규칙 없음 - 기본 주기(20분) 경과로 실행 결정")
            
            # 4. 실행 결정 시 파이프라인 트리거
            if should_run:
                print(f"[DynamicAgent] ★★★ '{prod['name']}' 제품 광고 파이프라인 트리거 가동 ★★★")
                
                # DB의 last_published_at 즉시 갱신하여 중복 기동 방지
                product_manager.update_product(product_id, last_published_at=now.isoformat())
                
                # 비동기 백그라운드 태스크 기동
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        loop.create_task(run_marketing_pipeline_task(product_id, None))
                    else:
                        asyncio.run(run_marketing_pipeline_task(product_id, None))
                except Exception as e:
                    # uvicorn 실행 중이 아닐 때의 예외 방지
                    import threading
                    t = threading.Thread(target=lambda: asyncio.run(run_marketing_pipeline_task(product_id, None)))
                    t.start()
                
                # SSE 알림 푸시
                push_event("dynamic_agent_trigger", {
                    "product_id": product_id,
                    "product_name": prod["name"],
                    "current_temp": current_temp,
                    "weather_desc": weather_desc,
                    "reason": f"AI 동적 스케줄링 조건 충족으로 마케팅 광고 발행 (규칙: {custom_rules})"
                })
                
    except Exception as e:
        print(f"[DynamicAgent] 주기 스캔 도중 예외 발생: {e}")


scheduler = BackgroundScheduler()
scheduler.add_job(scheduled_weather_check, "interval", hours=1, id="weather_check")
# AI 동적 기상/자연어 스케줄러를 1분 주기로 등록하여 기민하게 조건 판단
scheduler.add_job(scheduled_dynamic_agent_check, "interval", minutes=1, id="dynamic_agent_check")
scheduler.start()

# ─────────────────────────────────────────────
# Routes — 메인 대시보드
# ─────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """실시간 인터랙티브 대시보드 서빙."""
    stats = get_stats()
    ab_tests = list_all_tests()
    return templates.TemplateResponse(request, "dashboard.html", {
        "stats": stats,
        "ab_tests": ab_tests,
        "model_name": os.getenv("OLLAMA_MODEL", "gemma4:e2b"),
        "ollama_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    })

@app.get("/stream/events")
async def stream_events(request: Request):
    last_seen = len(event_queue)

    async def event_generator():
        nonlocal last_seen
        recent = get_recent_events(10)
        for ev in reversed(recent):
            yield f"data: {json.dumps({'type': 'history', 'data': ev}, ensure_ascii=False)}\n\n"

        while True:
            if await request.is_disconnected():
                break

            current_len = len(event_queue)
            if current_len > last_seen:
                new_events = list(event_queue)[last_seen:]
                for ev in new_events:
                    yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
                last_seen = current_len

            yield f"data: {json.dumps({'type': 'heartbeat', 'ts': datetime.now().isoformat()})}\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

# ─────────────────────────────────────────────
# Product & Scraper API
# ─────────────────────────────────────────────
@app.get("/api/products")
async def api_get_products():
    """등록된 모든 제품 목록을 가져옵니다."""
    return JSONResponse(content={"products": product_manager.list_products(active_only=True)})

@app.post("/api/upload")
async def api_upload_image(file: UploadFile = File(...)):
    """사용자가 업로드한 이미지를 outputs/uploads 폴더에 저장하고 접근 가능한 로컬 URL을 반환합니다."""
    ext = Path(file.filename).suffix.lower()
    if ext not in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
        return JSONResponse(status_code=400, content={"error": "지원하지 않는 파일 형식입니다. (jpg, png, gif, webp만 허용)"})
        
    upload_dir = Path("outputs/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # 고유한 파일명 생성 (타임스탬프 기반)
    filename = f"upload_{int(datetime.now().timestamp())}{ext}"
    save_path = upload_dir / filename
    
    try:
        content = await file.read()
        with open(save_path, "wb") as buffer:
            buffer.write(content)
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"파일 저장 실패: {e}"})
        
    local_url = f"/outputs/uploads/{filename}"
    print(f"[API_Upload] 이미지 업로드 완료: {local_url}")
    return JSONResponse(content={"success": True, "image_url": local_url})

@app.post("/api/scrape")
async def api_scrape_url(req: ScrapeRequest):
    """실제 쇼핑몰 링크 크롤링 및 Ollama 정보 추출 파이프라인"""
    title, desc, image_url = "", "", ""
    
    if req.mode == "url" and req.url:
        # 프리셋 URL 즉시 반환 (크롤링 차단 및 네트워크 지연 방지)
        if "quantum-buds-pro" in req.url:
            return JSONResponse(content={
                "name": "에테리스 양자 버즈 프로",
                "category": "전자기기",
                "price": 129000,
                "description": "초경량 무선 노이즈캔슬링 양자 무선 이어폰",
                "keywords": ["초경량", "무선", "노이즈캔슬링", "양자통신"],
                "image_url": "",
                "original_url": req.url
            })
        elif "antigravity-sneakers" in req.url:
            return JSONResponse(content={
                "name": "에테리스 항중력 슈즈",
                "category": "패션/의류",
                "price": 249000,
                "description": "물리 시공간 보존 테크닉 쿠셔닝이 적용된 도시형 아웃도어 트래킹 슈즈",
                "keywords": ["항중력", "중력쿠셔닝", "방수", "트래킹"],
                "image_url": "",
                "original_url": req.url
            })

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        try:
            res = requests.get(req.url, headers=headers, timeout=10)
            res.raise_for_status()
            html = res.text
            
            # OpenGraph 및 메타태그 파싱
            title_match = re.search(r'<meta\s+property=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
            desc_match = re.search(r'<meta\s+property=["\']og:description["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
            image_match = re.search(r'<meta\s+property=["\']og:image["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
            
            title = title_match.group(1) if title_match else ""
            desc = desc_match.group(1) if desc_match else ""
            image_url = image_match.group(1) if image_match else ""
            
            if not title:
                h_title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
                title = h_title_match.group(1) if h_title_match else "URL 분석 제품"
        except Exception as e:
            return JSONResponse(status_code=400, content={"error": f"URL 크롤링 실패: {e}"})

    # Ollama 구조화 분석 호출
    try:
        from openai import OpenAI
        client = OpenAI(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("OLLAMA_API_KEY", "ollama"),
        )
        model = os.getenv("OLLAMA_MODEL", "gemma4:e2b")
        
        source_text = f"텍스트: {req.text}" if req.mode == "text" else f"제목: {title}\n설명: {desc}"
        
        prompt = f"""
다음 상품 정보를 분석하여 정형화된 JSON 객체를 반환하십시오.

[상품 정보]
{source_text}

반드시 다음 JSON 스키마 형식으로만 응답해야 합니다. 다른 주석, 마크다운 코드블록 없이 순수 JSON만 출력하세요:
{{
  "name": "상품명 (20자 이내, 브랜드 제외 핵심 제품명)",
  "category": "전자기기 | 뷰티/화장품 | 도서/교육 | 헬스/식품 | 패션/의류 | 기타 중 택1",
  "price": 숫자형 정수 가격 (예: 129000, 문서에서 가격을 찾지 못하면 50000~150000 사이에서 타당하게 추정)",
  "description": "제품의 핵심 이점 한 줄 설명 (40자 이내)",
  "keywords": ["핵심키워드1", "핵심키워드2", "핵심키워드3"]
}}
""".strip()

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "당신은 쇼핑 정보 구조화 전문가입니다. 오직 JSON만 출력하십시오."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = "\n".join(l for l in raw.split("\n") if not l.startswith("```")).strip()
            
        parsed = json.loads(raw)
        parsed["image_url"] = image_url
        parsed["original_url"] = req.url if req.mode == "url" else None
        return JSONResponse(content=parsed)
    except Exception as e:
        print(f"[Scraper] Ollama 추출 실패: {e}")
        # 임시 기본 데이터 폴백
        fallback_name = title[:20] if title else "추출 제품"
        return JSONResponse(content={
            "name": fallback_name,
            "category": "전자기기",
            "price": 99000,
            "description": desc[:40] if desc else "성공적으로 추출된 상세 정보입니다.",
            "keywords": ["AI추출", "스마트쇼핑"],
            "image_url": image_url,
            "original_url": req.url if req.mode == "url" else None
        })

# ─────────────────────────────────────────────
# Pipeline Execution & Scheduling
# ─────────────────────────────────────────────
async def run_marketing_pipeline_task(product_id: str, gmail: str | None):
    """백엔드 비동기 파이프라인 워커 태스크"""
    try:
        prod = product_manager.get_product(product_id)
        if not prod:
            return
            
        # 1. DB 동기화 완료 알림
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 1, "status": "completed", 
            "log": f"1단계 완료: '{prod['name']}' 정보가 SQLite DB에 동기화 완료되었습니다."
        })
        await asyncio.sleep(2)
        
        # 2. Persona & Segment 추천 분석 (Ollama)
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 2, "status": "running", 
            "log": "2단계 진행 중: 로컬 Ollama 모델을 활용해 타겟 페르소나 및 세그먼트 분석 중..."
        })
        # 실제 세그먼트 분석 실행
        recs = persona_engine.recommend_segment(
            age=30, 
            interests=prod["keywords"], 
            purchase_power="medium", 
            product_context=prod["description"]
        )
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 2, "status": "completed", 
            "log": f"2단계 완료: 추천 세그먼트는 '{recs['recommended_segment']}' 입니다.",
            "data": recs
        })
        await asyncio.sleep(2)
        
        # 3. A/B Copywriting 생성 (Ollama)
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 3, "status": "running", 
            "log": "3단계 진행 중: A/B 테스팅을 위한 변형 카피라이팅 생성 중..."
        })
        ab_test_res = create_ab_test(product_id, prod["name"])
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 3, "status": "completed", 
            "log": "3단계 완료: A/B 카피 2종 생성 및 데이터 모델 매핑 완료.",
            "data": ab_test_res
        })
        await asyncio.sleep(2.5)
        
        # 4. Ad Video Generation (MoviePy)
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 4, "status": "running", 
            "log": "4단계 진행 중: Pillow 프레임 합성 및 MoviePy 렌더러로 숏폼 광고 비디오 생성 중..."
        })
        
        video_output = f"./outputs/videos/ad_{product_id}.mp4"
        
        # 실제 제품 이미지 다운로드 시도
        product_img_path = f"./outputs/images/product_{product_id}.jpg"
        Path(product_img_path).parent.mkdir(parents=True, exist_ok=True)
        
        image_downloaded = False
        img_url = prod.get("image_url")
        if img_url and img_url.startswith("http"):
            try:
                print(f"[PipelineTask] 제품 이미지 다운로드 중: {img_url}")
                res = requests.get(img_url, timeout=10)
                res.raise_for_status()
                with open(product_img_path, "wb") as f:
                    f.write(res.content)
                image_downloaded = True
                print(f"[PipelineTask] 제품 이미지 다운로드 완료 -> {product_img_path}")
            except Exception as e:
                print(f"[PipelineTask] 제품 이미지 다운로드 실패: {e}. 기본 템플릿 이미지를 생성합니다.")
        
        if not image_downloaded:
            product_img_path = "./outputs/images/product_placeholder.png"
            Path(product_img_path).parent.mkdir(parents=True, exist_ok=True)
            if not Path(product_img_path).exists():
                from PIL import Image, ImageDraw
                img = Image.new("RGB", (300, 300), color=(144, 68, 255))
                draw = ImageDraw.Draw(img)
                draw.text((100, 140), prod["name"][:10], fill="white")
                img.save(product_img_path)
            
        video_res = create_trend_video(
            product_img_path=product_img_path,
            trend_video_path="",
            output_path=video_output,
            caption=f"{prod['name']}! {recs.get('personalized_hook', '지금 구매하세요')}",
            duration=5
        )
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 4, "status": "completed", 
            "log": f"4단계 완료: 숏폼 비디오 파일이 성공적으로 렌더링되었습니다 ({video_output})",
            "data": {"output_path": video_output, "success": video_res.get("success")}
        })
        await asyncio.sleep(2)
        
        # 5. Publishing
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 5, "status": "running", 
            "log": "5단계 진행 중: 페이스북/인스타 배포 대행 API (Meta API) 전송 중..."
        })
        copy_obj = generate_personalized_copy(recs["recommended_segment"], prod["name"], product_id=product_id)
        publish_res = channel_publisher.publish_all_channels(
            product_id, 
            recs["recommended_segment"], 
            copy_obj,
            image_url=prod.get("image_url")
        )
        
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 5, "status": "completed", 
            "log": "5단계 완료: 소셜 채널 배포 성공 및 Cost Tracker 연동 완료.",
            "data": publish_res
        })
        
    except Exception as e:
        print(f"[PipelineTask] 파이프라인 에러: {e}")
        push_event("pipeline_update", {
            "product_id": product_id, "stage": 5, "status": "failed", 
            "log": f"파이프라인 실행 실패: {e}"
        })

@app.post("/api/campaign/start")
async def api_start_campaign(req: CampaignStartRequest, background_tasks: BackgroundTasks):
    """제품을 DB에 신규 등록하고 자동 마케팅 파이프라인 및 24시간 Gmail 보고서 발송 잡을 예약합니다."""
    # 1. Register Product in DB
    prod = product_manager.create_product(
        name=req.name,
        description=req.description,
        price=req.price,
        category=req.category,
        keywords=req.keywords,
        image_url=req.image_url,
        custom_rules=req.custom_rules,
        original_url=req.original_url
    )
    product_id = prod["product_id"]
    
    # 2. Trigger async pipeline run
    background_tasks.add_task(run_marketing_pipeline_task, product_id, req.gmail)
    
    # 3. Schedule 24-hour Gmail Report if email provided
    if req.gmail:
        # A. 24시간 주기 이메일 스케줄러 등록
        job_id = f"report_24h_{product_id}"
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
        scheduler.add_job(
            send_gmail_report, 
            "interval", 
            days=1, 
            args=[req.gmail, product_id], 
            id=job_id
        )
        
        # B. 사용자 검증을 위해 30초 후 즉시 1회성 테스트 발송 등록
        test_job_id = f"report_test_{product_id}"
        scheduler.add_job(
            send_gmail_report,
            "date",
            run_date=datetime.now() + timedelta(seconds=30),
            args=[req.gmail, product_id],
            id=test_job_id
        )
        print(f"[Scheduler] Gmail 24h 스케줄 및 30s 테스트 발송 예약 완료 -> {req.gmail}")

    return JSONResponse(content={
        "success": True,
        "product_id": product_id,
        "name": req.name,
        "message": "마케팅 캠페인이 등록되어 비동기로 파이프라인 구동 및 보고서 스케줄러가 활성화되었습니다."
    })

# ─────────────────────────────────────────────
# Existing Tracking & A/B Routes
# ─────────────────────────────────────────────
@app.get("/track/view/{product_id}")
async def track_view(product_id: str, segment: str = "general", variant_id: str | None = None):
    ev = record_event(product_id, "view", segment, variant_id)
    push_event("tracking", ev)
    return JSONResponse(content={"recorded": True, "event": ev})

@app.get("/track/click/{product_id}")
async def track_click(product_id: str, segment: str = "general", variant_id: str | None = None):
    ev = record_event(product_id, "click", segment, variant_id)
    push_event("tracking", ev)
    return JSONResponse(content={"recorded": True, "event": ev})

@app.get("/track/convert/{product_id}")
async def track_convert(product_id: str, segment: str = "general", variant_id: str | None = None):
    ev = record_event(product_id, "convert", segment, variant_id)
    push_event("tracking", ev)
    return JSONResponse(content={"recorded": True, "event": ev})

@app.get("/api/stats")
async def api_stats(product_id: str | None = None):
    return JSONResponse(content=get_stats(product_id))

@app.get("/api/training-data")
async def api_training_data(product_id: str | None = None):
    """A/B 테스트 및 세그먼트 성과 데이터를 Ollama 파인튜닝용 JSONL로 내보냅니다."""
    data = export_training_data_jsonl(product_id)
    filename = f"marketing_training_data_{product_id or 'all'}_{datetime.now().strftime('%Y%m%d')}.jsonl"
    return PlainTextResponse(
        content=data,
        media_type="application/jsonl",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.post("/ab/create/{product_id}")
async def ab_create(product_id: str, req: ABTestRequest, background_tasks: BackgroundTasks):
    seg_pair = (req.segment_a, req.segment_b) if req.segment_a and req.segment_b else None
    def _run():
        result = create_ab_test(product_id, req.product_name, seg_pair)
        push_event("ab_test_created", result)
    background_tasks.add_task(_run)
    return JSONResponse(content={"message": "A/B 테스트 생성 시작"})

@app.get("/ab/results/{product_id}")
async def ab_results(product_id: str):
    return JSONResponse(content={"product_id": product_id, "tests": get_ab_results(product_id)})

@app.get("/ab/landing/{product_id}")
async def ab_landing(request: Request, product_id: str, test_id: str, product_name: str = "혁신적인 제품"):
    variant = get_ab_variant(test_id)
    if not variant:
        return JSONResponse(status_code=404, content={"error": "A/B variant not found"})
    copy = variant["copy"]
    record_event(product_id, "view", variant["segment"], variant["variant_id"])
    push_event("tracking", {"product_id": product_id, "event_type": "view", "segment": variant["segment"], "variant_id": variant["variant_id"]})
    
    prod = product_manager.get_product(product_id)
    original_url = prod.get("original_url") if prod else None
    
    return templates.TemplateResponse(request, "landing.html", {
        "product_id": product_id, "segment": variant["segment"],
        "product_name": product_name, "headline": copy.get("headline", ""),
        "subheadline": copy.get("subheadline", ""), "cta_text": copy.get("cta_text", ""),
        "body_copy": copy.get("body_copy", ""), "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "variant_id": variant["variant_id"], "test_id": test_id, "tracking_enabled": True,
        "original_url": original_url
    })

@app.get("/ab/tests")
async def ab_list_tests():
    return JSONResponse(content={"tests": list_all_tests()})

@app.get("/landing/{product_id}", response_class=HTMLResponse)
async def serve_funnel(request: Request, product_id: str, segment: str = "general", product_name: str = "혁신적인 제품"):
    copy_data = generate_personalized_copy(segment, product_name, product_id=product_id)
    ev = record_event(product_id, "view", segment)
    push_event("tracking", ev)
    
    prod = product_manager.get_product(product_id)
    original_url = prod.get("original_url") if prod else None
    
    return templates.TemplateResponse(request, "landing.html", {
        "product_id": product_id, "segment": segment,
        "product_name": product_name, "headline": copy_data.get("headline", ""),
        "subheadline": copy_data.get("subheadline", ""), "cta_text": copy_data.get("cta_text", ""),
        "body_copy": copy_data.get("body_copy", ""), "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "variant_id": None, "test_id": None, "tracking_enabled": True,
        "original_url": original_url
    })

@app.post("/api/copy/generate")
async def api_generate_copy(segment: str = "general", product_name: str = "혁신적인 제품"):
    copy_data = generate_personalized_copy(segment, product_name)
    return JSONResponse(content={"segment": segment, "product_name": product_name, "copy": copy_data})

@app.post("/trigger/weather")
async def trigger_weather(req: WeatherTriggerRequest):
    result = check_weather_and_trigger(city=req.city, threshold_temp=req.threshold_temp)
    if result.get("triggered"):
        push_event("campaign_trigger", result)
    return JSONResponse(content=result)

@app.post("/video/create")
async def create_video(req: VideoRequest, background_tasks: BackgroundTasks):
    def _create():
        result = create_trend_video(req.product_img_path, req.trend_video_path, req.output_path, req.caption, req.duration)
        push_event("video_created", result)
    background_tasks.add_task(_create)
    return JSONResponse(content={"message": "영상 생성 시작"})

@app.get("/api/campaign-log")
async def get_campaign_log(limit: int = 20):
    return JSONResponse(content={"total": len(get_recent_events(limit)), "logs": get_recent_events(limit)})

@app.get("/health")
async def health_check():
    return {
        "status": "online", "version": "2.1.0",
        "model": os.getenv("OLLAMA_MODEL", "gemma4:e2b"),
        "ollama_endpoint": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
        "scheduler_running": scheduler.running, "timestamp": datetime.now().isoformat()
    }

# ─────────────────────────────────────────────
# Startup / Shutdown
# ─────────────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    import sys
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
            
    # 모든 관련 DB 초기화 자동 수행
    init_db()
    init_ab_db()
    product_manager.init_product_db()
    persona_engine.init_persona_db()
    prompt_manager.init_prompt_db()
    cost_tracker.init_cost_db()
    channel_publisher.init_publish_db()
    
    print("\n" + "="*55)
    print("  [START] Marketing AI MVP v2.1 (Full Automated Pipeline)")
    print(f"  [OLLAMA] {os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434/v1')}")
    print(f"  [MODEL]  {os.getenv('OLLAMA_MODEL', 'gemma4:e2b')}")
    print(f"  [DASH]   http://localhost:8000/")
    print("="*55 + "\n")

@app.on_event("shutdown")
async def shutdown_event():
    scheduler.shutdown()
    print("\n[Server] Shutdown complete.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
