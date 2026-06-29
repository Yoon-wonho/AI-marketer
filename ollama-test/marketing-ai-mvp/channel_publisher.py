"""
channel_publisher.py
#7 외부 채널 API 연동

생성된 랜딩 페이지 링크와 마케팅 카피를 외부 채널로 자동 배포합니다.
.env에 실제 API 키가 없으면 Mock 모드로 작동합니다.

지원 채널:
- Facebook Ads (Meta Marketing API)
- Instagram (Meta Graph API)
- Mailchimp (Email Marketing)
- Kakao (카카오 비즈메시지) - Mock 전용
"""

import os
import json
import requests
import time
from datetime import datetime
from pathlib import Path
import sqlite3

from dotenv import load_dotenv

load_dotenv()

DB_DIR = os.getenv("PERSISTENT_DIR", str(Path(__file__).parent / "data"))
DB_PATH = Path(DB_DIR) / "marketing.db"

# API 설정 (없으면 Mock 모드)
FB_ACCESS_TOKEN = os.getenv("FB_ACCESS_TOKEN", "")
FB_AD_ACCOUNT_ID = os.getenv("FB_AD_ACCOUNT_ID", "")
FB_PAGE_ID = os.getenv("FB_PAGE_ID", "")
IG_BUSINESS_ACCOUNT_ID = os.getenv("IG_BUSINESS_ACCOUNT_ID", "")
MAILCHIMP_API_KEY = os.getenv("MAILCHIMP_API_KEY", "")
MAILCHIMP_LIST_ID = os.getenv("MAILCHIMP_LIST_ID", "")
BASE_URL = os.getenv("SITE_BASE_URL", "http://localhost:8000")


def init_publish_db():
    """배포 기록 테이블 초기화."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS publish_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                channel     TEXT    NOT NULL,
                product_id  TEXT    NOT NULL,
                segment     TEXT    NOT NULL,
                landing_url TEXT    NOT NULL,
                headline    TEXT    DEFAULT NULL,
                status      TEXT    NOT NULL,   -- success | failed | mock
                response    TEXT    DEFAULT NULL,
                timestamp   TEXT    NOT NULL
            )
        """)
        conn.commit()
    print("[ChannelPublisher] DB table ready.")


def _log_publish(channel, product_id, segment, landing_url, headline, status, response):
    """배포 결과를 DB에 기록합니다."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """INSERT INTO publish_log
            (channel, product_id, segment, landing_url, headline, status, response, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (channel, product_id, segment, landing_url, headline, status,
             json.dumps(response, ensure_ascii=False), datetime.now().isoformat()),
        )
        conn.commit()


def _upload_to_catbox(image_path_or_url: str) -> str | None:
    """
    로컬 이미지 파일이나 localhost URL을 catbox.moe에 업로드하여 
    Meta API가 접근 가능한 공개 URL로 변환합니다.
    """
    if not image_path_or_url:
        return None

    # 1. 이미 외부 공개 URL인 경우 그대로 반환
    url_lower = image_path_or_url.lower()
    if (url_lower.startswith("http://") or url_lower.startswith("https://")) and \
       "localhost" not in url_lower and "127.0.0.1" not in url_lower:
        return image_path_or_url

    local_file_path = None
    temp_downloaded = False

    try:
        # 2. 만약 localhost URL이라면 먼저 다운로드하여 로컬 파일로 임시 저장
        if url_lower.startswith("http://") or url_lower.startswith("https://"):
            import tempfile
            print(f"[ChannelPublisher] Localhost 이미지 다운로드 중: {image_path_or_url}")
            res = requests.get(image_path_or_url, timeout=10)
            res.raise_for_status()
            
            # 확장자 유추
            ext = ".jpg"
            if ".png" in url_lower:
                ext = ".png"
            elif ".gif" in url_lower:
                ext = ".gif"
                
            fd, local_file_path = tempfile.mkstemp(suffix=ext)
            os.close(fd)
            with open(local_file_path, "wb") as f:
                f.write(res.content)
            temp_downloaded = True
        else:
            # 로컬 파일 경로인 경우
            local_file_path = image_path_or_url

        if not local_file_path or not os.path.exists(local_file_path):
            print(f"[ChannelPublisher] 업로드할 로컬 파일이 존재하지 않습니다: {local_file_path}")
            return None

        # 3. Catbox.moe API 업로드 실행
        print(f"[ChannelPublisher] 이미지를 catbox.moe에 임시 업로드 중... (File: {local_file_path})")
        
        # 바이너리 모드로 파일 열기
        with open(local_file_path, "rb") as file_data:
            files = {
                "fileToUpload": (os.path.basename(local_file_path), file_data, "image/jpeg")
            }
            data = {
                "reqtype": "fileupload"
            }
            # Catbox 업로드 요청
            response = requests.post("https://catbox.moe/user/api.php", data=data, files=files, timeout=20)
            
        if response.status_code == 200 and response.text.startswith("https://"):
            public_url = response.text.strip()
            print(f"[ChannelPublisher] 이미지 업로드 성공! 퍼블릭 URL: {public_url}")
            return public_url
        else:
            print(f"[ChannelPublisher] Catbox 업로드 응답 에러: {response.text}")
            return None

    except Exception as e:
        print(f"[ChannelPublisher] Catbox 업로드 중 오류 발생: {e}")
        return None
    finally:
        # 임시 다운로드 파일 삭제
        if temp_downloaded and local_file_path and os.path.exists(local_file_path):
            try:
                os.remove(local_file_path)
            except:
                pass


def publish_facebook_ad(
    product_id: str,
    segment: str,
    headline: str,
    body_copy: str,
    landing_url: str,
) -> dict:
    """Facebook 채널에 배포합니다. FB_PAGE_ID가 있으면 페이지 포스트, FB_AD_ACCOUNT_ID가 있으면 광고로 배포. 둘 다 없으면 Mock."""
    if not FB_ACCESS_TOKEN or (not FB_PAGE_ID and not FB_AD_ACCOUNT_ID):
        print(f"[ChannelPublisher] Facebook Mock 배포: {product_id} / {segment}")
        result = {
            "channel": "facebook",
            "status": "mock",
            "mock_ad_id": f"mock_fb_{product_id}_{datetime.now().strftime('%H%M%S')}",
            "message": "Facebook API 키(FB_ACCESS_TOKEN) 또는 Page ID/Ad Account ID 미설정 — Mock 모드로 실행됨",
            "landing_url": landing_url,
        }
        _log_publish("facebook", product_id, segment, landing_url, headline, "mock", result)
        return result

    # 1. FB_PAGE_ID가 있으면 유기적 페이지 포스트 게시 (비용 없음)
    if FB_PAGE_ID:
        try:
            # original_url 조회
            original_url = None
            try:
                import product_manager
                prod = product_manager.get_product(product_id)
                if prod:
                    original_url = prod.get("original_url")
            except Exception as ex:
                print(f"[ChannelPublisher] 제품 original_url 조회 실패: {ex}")

            # message 본문 캡션에 구매처 링크 추가
            fb_message = f"[{headline}]\n\n{body_copy}\n\n"
            if original_url:
                fb_message += f"👉 바로 구매하기: {original_url}\n\n"
            fb_message += f"자세히 보기: {landing_url}"

            url = f"https://graph.facebook.com/v18.0/{FB_PAGE_ID}/feed"
            payload = {
                "message": fb_message,
                "link": landing_url,
                "access_token": FB_ACCESS_TOKEN,
            }
            response = requests.post(url, data=payload, timeout=10)
            data = response.json()
            if "id" not in data:
                raise Exception(f"Facebook Page Post API response error: {data}")
            
            result = {
                "channel": "facebook",
                "status": "success",
                "post_id": data.get("id"),
                "landing_url": landing_url,
                "message": "Facebook 페이지 유기적 포스트 게시 성공"
            }
            _log_publish("facebook", product_id, segment, landing_url, headline, "success", result)
            return result
        except Exception as e:
            result = {"channel": "facebook", "status": "failed", "error": f"Page Post 실패: {str(e)}"}
            _log_publish("facebook", product_id, segment, landing_url, headline, "failed", result)
            return result

    # 2. FB_AD_ACCOUNT_ID만 있으면 광고 캠페인 생성용 API 호출 (Sandbox / Meta Marketing API)
    try:
        url = f"https://graph.facebook.com/v18.0/{FB_AD_ACCOUNT_ID}/ads"
        payload = {
            "name": f"AI Ad - {product_id} - {segment}",
            "creative": {
                "title": headline,
                "body": body_copy,
                "link": landing_url,
            },
            "status": "PAUSED",  # 안전을 위해 PAUSED로 생성
            "access_token": FB_ACCESS_TOKEN,
        }
        response = requests.post(url, json=payload, timeout=10)
        data = response.json()
        if "id" not in data:
            raise Exception(f"Meta Ads API response error: {data}")
        
        result = {
            "channel": "facebook",
            "status": "success",
            "ad_id": data.get("id"),
            "landing_url": landing_url,
            "message": "Facebook 광고 크리에이티브(PAUSED 상태) 생성 성공"
        }
        _log_publish("facebook", product_id, segment, landing_url, headline, "success", result)
        return result

    except Exception as e:
        result = {"channel": "facebook", "status": "failed", "error": f"Ads API 실패: {str(e)}"}
        _log_publish("facebook", product_id, segment, landing_url, headline, "failed", result)
        return result


def publish_instagram_story(
    product_id: str,
    segment: str,
    headline: str,
    landing_url: str,
    image_url: str | None = None,
) -> dict:
    """Instagram 비즈니스 계정에 배포합니다. API 키와 IG_BUSINESS_ACCOUNT_ID가 없으면 Mock."""
    if not FB_ACCESS_TOKEN or not IG_BUSINESS_ACCOUNT_ID:
        print(f"[ChannelPublisher] Instagram Mock 배포: {product_id} / {segment}")
        result = {
            "channel": "instagram",
            "status": "mock",
            "mock_post_id": f"mock_ig_{product_id}_{datetime.now().strftime('%H%M%S')}",
            "message": "Instagram API 키(FB_ACCESS_TOKEN) 또는 IG Business Account ID 미설정 — Mock 모드로 실행됨",
            "landing_url": landing_url,
        }
        _log_publish("instagram", product_id, segment, landing_url, headline, "mock", result)
        return result

    # 실제 Instagram Graph Content Publishing API (비즈니스 피드 게시)
    try:
        # 로컬 이미지/localhost 주소를 catbox.moe를 사용하여 퍼블릭 주소로 임시 업로드 시도
        target_media_url = _upload_to_catbox(image_url)
        is_public_url = False
        
        if target_media_url:
            is_public_url = True
        else:
            # 업로드 실패 시 데모용 플레이스홀더 이미지로 대체
            target_media_url = "https://picsum.photos/800/800"
        
        # original_url 조회
        original_url = None
        try:
            import product_manager
            prod = product_manager.get_product(product_id)
            if prod:
                original_url = prod.get("original_url")
        except Exception as ex:
            print(f"[ChannelPublisher] 제품 original_url 조회 실패: {ex}")

        # caption 본문 캡션에 구매처 링크 추가
        ig_caption = f"[{headline}]\n\n"
        if original_url:
            ig_caption += f"👉 제품 구매 바로가기: {original_url}\n\n"
        ig_caption += f"상세 정보 확인하기: {landing_url}"

        # Step 1: 미디어 컨테이너 생성 (POST /{ig-user-id}/media)
        container_url = f"https://graph.facebook.com/v18.0/{IG_BUSINESS_ACCOUNT_ID}/media"
        payload = {
            "image_url": target_media_url,
            "caption": ig_caption,
            "access_token": FB_ACCESS_TOKEN,
        }
        
        print(f"[ChannelPublisher] Instagram 미디어 컨테이너 생성 요청 중... (Media: {target_media_url})")
        response = requests.post(container_url, data=payload, timeout=15)
        data = response.json()
        
        if "id" not in data:
            raise Exception(f"Instagram 컨테이너 생성 에러: {data}")
            
        creation_id = data["id"]
        
        # Step 2: 생성된 컨테이너 최종 퍼블리싱 (POST /{ig-user-id}/media_publish)
        publish_url = f"https://graph.facebook.com/v18.0/{IG_BUSINESS_ACCOUNT_ID}/media_publish"
        publish_payload = {
            "creation_id": creation_id,
            "access_token": FB_ACCESS_TOKEN,
        }
        
        print(f"[ChannelPublisher] Instagram 미디어 최종 게시 요청 중... (Creation ID: {creation_id})")
        pub_response = requests.post(publish_url, data=publish_payload, timeout=15)
        pub_data = pub_response.json()
        
        if "id" not in pub_data:
            raise Exception(f"Instagram 미디어 게시 퍼블리싱 에러: {pub_data}")
            
        result = {
            "channel": "instagram",
            "status": "success",
            "post_id": pub_data.get("id"),
            "landing_url": landing_url,
            "message": "Instagram 미디어 피드 게시 성공",
            "warning": None if is_public_url else f"제품 이미지({image_url})를 퍼블릭 URL로 변환하지 못해 테스트용 퍼블릭 이미지로 대체 업로드되었습니다."
        }
        _log_publish("instagram", product_id, segment, landing_url, headline, "success", result)
        return result

    except Exception as e:
        result = {
            "channel": "instagram",
            "status": "failed",
            "error": f"Instagram Graph API 실패: {str(e)}",
            "landing_url": landing_url
        }
        _log_publish("instagram", product_id, segment, landing_url, headline, "failed", result)
        return result


def publish_mailchimp_campaign(
    product_id: str,
    segment: str,
    headline: str,
    body_copy: str,
    cta_text: str,
    landing_url: str,
) -> dict:
    """Mailchimp 이메일 캠페인을 발송합니다. API 키 없으면 Mock."""
    if not MAILCHIMP_API_KEY or not MAILCHIMP_LIST_ID:
        print(f"[ChannelPublisher] Mailchimp Mock 발송: {product_id} / {segment}")
        result = {
            "channel": "mailchimp",
            "status": "mock",
            "mock_campaign_id": f"mock_mc_{product_id}_{datetime.now().strftime('%H%M%S')}",
            "message": "Mailchimp API 키 미설정 — Mock 모드로 실행됨",
            "subject": headline,
            "landing_url": landing_url,
        }
        _log_publish("mailchimp", product_id, segment, landing_url, headline, "mock", result)
        return result

    try:
        dc = MAILCHIMP_API_KEY.split("-")[-1]
        url = f"https://{dc}.api.mailchimp.com/3.0/campaigns"
        payload = {
            "type": "regular",
            "recipients": {"list_id": MAILCHIMP_LIST_ID},
            "settings": {
                "subject_line": headline,
                "from_name": "Marketing AI",
                "reply_to": "noreply@marketingai.com",
            },
        }
        response = requests.post(url, json=payload, auth=("anystring", MAILCHIMP_API_KEY), timeout=10)
        data = response.json()
        result = {"channel": "mailchimp", "status": "success", "campaign_id": data.get("id")}
        _log_publish("mailchimp", product_id, segment, landing_url, headline, "success", result)
        return result

    except Exception as e:
        result = {"channel": "mailchimp", "status": "failed", "error": str(e)}
        _log_publish("mailchimp", product_id, segment, landing_url, headline, "failed", result)
        return result


def publish_all_channels(
    product_id: str,
    segment: str,
    copy_data: dict,
    channels: list[str] | None = None,
    image_url: str | None = None,
) -> dict:
    """
    여러 채널에 동시 배포합니다.

    Args:
        product_id: 제품 ID
        segment: 세그먼트
        copy_data: {"headline", "subheadline", "cta_text", "body_copy"}
        channels: ["facebook", "instagram", "mailchimp"] — None이면 전체
        image_url: 대표 제품 이미지 URL (로컬 경로 또는 원격 URL)
    """
    if channels is None:
        channels = ["facebook", "instagram", "mailchimp"]

    landing_url = f"{BASE_URL}/landing/{product_id}?segment={segment}"
    headline = copy_data.get("headline", "지금 바로 확인하세요!")
    body_copy = copy_data.get("body_copy", "")
    cta_text = copy_data.get("cta_text", "구매하기")

    results = {}
    if "facebook" in channels:
        results["facebook"] = publish_facebook_ad(product_id, segment, headline, body_copy, landing_url)
    if "instagram" in channels:
        results["instagram"] = publish_instagram_story(product_id, segment, headline, landing_url, image_url=image_url)
    if "mailchimp" in channels:
        results["mailchimp"] = publish_mailchimp_campaign(product_id, segment, headline, body_copy, cta_text, landing_url)

    return {
        "product_id": product_id,
        "segment": segment,
        "landing_url": landing_url,
        "results": results,
        "timestamp": datetime.now().isoformat(),
    }


def get_publish_log(product_id: str | None = None, limit: int = 50) -> list[dict]:
    """배포 기록 조회."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if product_id:
            rows = conn.execute(
                "SELECT * FROM publish_log WHERE product_id = ? ORDER BY timestamp DESC LIMIT ?",
                (product_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM publish_log ORDER BY timestamp DESC LIMIT ?", (limit,)
            ).fetchall()
    return [dict(r) for r in rows]
