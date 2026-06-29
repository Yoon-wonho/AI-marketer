"""
video_factory.py
트렌드 하이재킹 영상 공장 (ImageMagick 의존성 제거 고도화 버전)

Pillow를 사용해 프레임을 그리므로 시스템에 ImageMagick이 설치되어 있지 않아도
안정적으로 자막 및 이미지가 합성된 숏폼 광고 영상(.mp4)을 제작할 수 있습니다.
"""

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def create_trend_video(
    product_img_path: str,
    trend_video_path: str,  # Fallback 처리 시 무시됨
    output_path: str,
    caption: str,
    duration: int = 5,
) -> dict:
    """
    배경 테마 + 제품 이미지 + 자막을 합성하여 쇼츠 영상(.mp4)을 생성합니다.
    """
    try:
        from moviepy.editor import ImageSequenceClip
    except ImportError:
        return {
            "success": False,
            "error": "moviepy가 설치되지 않았습니다. requirements.txt를 확인하세요.",
        }

    try:
        # 1. 출력 디렉토리 생성
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 2. 제품 이미지 로드
        if not Path(product_img_path).exists():
            # 임시 제품 이미지 생성 (없을 때)
            img = Image.new("RGB", (300, 300), color=(0, 200, 255))
            draw = ImageDraw.Draw(img)
            draw.text((80, 140), "Product Image", fill="white")
            img.save(product_img_path)

        prod_img = Image.open(product_img_path).convert("RGBA")
        
        # 3. 비디오 규격 설정 (세로형 Shorts: 720 x 1280)
        width, height = 720, 1280
        fps = 24
        total_frames = duration * fps
        
        # 임시 프레임들을 저장할 메모리 리스트
        frames_list = []
        
        print(f"[VideoFactory] 비디오 프레임 생성 중... 총 {total_frames}프레임")
        
        # 4. 프레임 시퀀스 생성 (Pillow 렌더링)
        for f_idx in range(total_frames):
            # 배경 색상 변경 애니메이션 (서서히 회전하는 그라데이션 시뮬레이션)
            bg_color = (
                int(12 + 10 * (f_idx / total_frames)),
                int(21 + 15 * (f_idx / total_frames)),
                int(43 + 25 * (f_idx / total_frames))
            )
            frame = Image.new("RGB", (width, height), color=bg_color)
            
            # 제품 이미지 크기 조정 (세로의 40% 크기)
            target_h = int(height * 0.4)
            aspect_ratio = prod_img.width / prod_img.height
            target_w = int(target_h * aspect_ratio)
            resized_prod = prod_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
            
            # 중앙 배치 계산 + 미세한 상하 플로팅 애니메이션 효과 추가
            bounce = int(15 * (f_idx / total_frames * 2 * 3.14)) # bounce effect
            import math
            bounce = int(20 * math.sin(f_idx / 10))
            
            paste_x = (width - target_w) // 2
            paste_y = (height - target_h) // 2 + bounce
            
            frame.paste(resized_prod, (paste_x, paste_y), resized_prod if resized_prod.mode == 'RGBA' else None)
            
            # 5. 자막(Text) 그리기
            draw = ImageDraw.Draw(frame)
            
            # 자막 폰트 설정 (기본 한글 글꼴 로드 시도, 없으면 기본 폰트)
            font = None
            font_size = 38
            font_paths = [
                "C:/Windows/Fonts/malgun.ttf",       # Windows Malgun Gothic
                "C:/Windows/Fonts/Arial.ttf",
                "C:/Windows/Fonts/NanumGothic.ttf"
            ]
            for fp in font_paths:
                if Path(fp).exists():
                    try:
                        font = ImageFont.truetype(fp, font_size)
                        break
                    except:
                        pass
            
            # 자막 테두리 효과를 주기 위해 8방향에 검정색 글씨를 먼저 씀
            text_x = width // 2
            text_y = height - 200
            
            # 텍스트 바운딩 박스 계산
            if font:
                left, top, right, bottom = draw.textbbox((0, 0), caption, font=font)
                w = right - left
                h = bottom - top
            else:
                w = len(caption) * 20
                h = 24
                
            draw_x = text_x - w // 2
            draw_y = text_y - h // 2
            
            # 테두리 (Border)
            border_w = 3
            for dx in range(-border_w, border_w + 1):
                for dy in range(-border_w, border_w + 1):
                    if dx != 0 or dy != 0:
                        draw.text((draw_x + dx, draw_y + dy), caption, fill="black", font=font)
                        
            # 본문 (Text)
            draw.text((draw_x, draw_y), caption, fill="white", font=font)
            
            # 리스트에 프레임 배열(RGB)로 추가
            import numpy as np
            frames_list.append(np.array(frame))

        # 6. MoviePy 클립 변환 및 비디오 파일 쓰기
        clip = ImageSequenceClip(frames_list, fps=fps)
        clip.write_videofile(
            output_path,
            fps=fps,
            codec="libx264",
            audio=False,
            verbose=False,
            logger=None,
        )
        
        file_size = Path(output_path).stat().st_size
        return {
            "success": True,
            "output_path": output_path,
            "duration_seconds": duration,
            "file_size_bytes": file_size,
            "message": f"영상 생성 완료: {output_path}",
        }

    except Exception as e:
        return {"success": False, "error": f"영상 제작 실패: {str(e)}"}


def batch_create_videos(
    product_img_path: str,
    trend_videos: list[dict],
    output_dir: str = "./outputs/videos",
) -> list[dict]:
    """여러 비디오 일괄 제작."""
    results = []
    for i, video_info in enumerate(trend_videos):
        output_path = os.path.join(output_dir, f"ad_{i+1:03d}_{video_info.get('name', 'video')}.mp4")
        result = create_trend_video(
            product_img_path=product_img_path,
            trend_video_path="",
            output_path=output_path,
            caption=video_info.get("caption", "지금 바로 구매하세요!"),
        )
        results.append(result)
    return results


if __name__ == "__main__":
    print("=== 비디오 팩토리 로딩 완료 ===")
