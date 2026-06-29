# test_meta_publish.py
import sys
import os
from pathlib import Path

# Add parent directory to path so we can import channel_publisher
sys.path.append(str(Path(__file__).parent))

# Ensure stdout is UTF-8
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import channel_publisher

print("=== Meta API Credentials & Connection Test ===")
print("FB_ACCESS_TOKEN:", channel_publisher.FB_ACCESS_TOKEN[:15] + "..." if channel_publisher.FB_ACCESS_TOKEN else "Missing")
print("FB_PAGE_ID:", channel_publisher.FB_PAGE_ID)
print("IG_BUSINESS_ACCOUNT_ID:", channel_publisher.IG_BUSINESS_ACCOUNT_ID)
print("FB_AD_ACCOUNT_ID:", channel_publisher.FB_AD_ACCOUNT_ID)

# 테스트용 이미지 파일 생성
from PIL import Image, ImageDraw
test_img_path = str(Path(__file__).parent / "test_image.jpg")
print(f"\n--- Creating Temporary Test Image: {test_img_path} ---")
img = Image.new("RGB", (400, 400), color=(0, 150, 255))
draw = ImageDraw.Draw(img)
draw.text((120, 190), "Aetheris AI Test", fill="white")
img.save(test_img_path)

product_id = "test_prod"
segment = "general"
copy_data = {
    "headline": "Aetheris AI 자동화 마케팅 연동 테스트",
    "body_copy": "이 포스트는 AI 에이전트에 의해 자동 작성 및 배포되는 테스트 게시물입니다.",
    "cta_text": "자세히 보기"
}

print("\n--- Testing Facebook Publishing ---")
fb_res = channel_publisher.publish_facebook_ad(
    product_id=product_id,
    segment=segment,
    headline=copy_data["headline"],
    body_copy=copy_data["body_copy"],
    landing_url="https://google.com"
)
print("Facebook Result:", fb_res)

print("\n--- Testing Instagram Publishing with Local Image (Catbox.moe Upload) ---")
ig_res = channel_publisher.publish_instagram_story(
    product_id=product_id,
    segment=segment,
    headline=copy_data["headline"],
    landing_url="https://google.com",
    image_url=test_img_path  # Pass local image path to trigger Catbox.moe upload
)
print("Instagram Result:", ig_res)

# 임시 이미지 삭제
try:
    if os.path.exists(test_img_path):
        os.remove(test_img_path)
        print("\n--- Temporary Test Image Cleaned Up ---")
except Exception as e:
    print("Failed to remove temporary image:", e)
