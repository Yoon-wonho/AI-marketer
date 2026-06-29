# create_shortcut.py
import os
from pathlib import Path

def create_desktop_shortcut():
    # 1. 바탕화면 경로 탐색 (한글/영문 Windows 예외처리)
    user_profile = os.environ.get("USERPROFILE", "")
    if not user_profile:
        print("[Error] USERPROFILE 환경 변수를 찾을 수 없습니다.")
        return
        
    desktop_dirs = [
        Path(user_profile) / "Desktop",
        Path(user_profile) / "바탕 화면",
        Path(user_profile) / "바탕화면"
    ]
    
    desktop_path = None
    for d in desktop_dirs:
        if d.exists():
            desktop_path = d
            break
            
    if not desktop_path:
        # 존재하지 않으면 기본 Desktop 폴더 생성 시도
        desktop_path = Path(user_profile) / "Desktop"
        desktop_path.mkdir(parents=True, exist_ok=True)
        
    shortcut_file = desktop_path / "마케팅 AI 자동 수익화 대시보드.url"
    
    # 2. .url 파일 포맷 작성
    content = f"""[InternetShortcut]
URL=http://localhost:8000
IconIndex=0
IconFile=C:\\Windows\\System32\\shell32.dll
""".strip()

    try:
        with open(shortcut_file, "w", encoding="cp949") as f:
            f.write(content)
        print(f"[성공] 바탕화면에 바로가기가 성공적으로 생성되었습니다!")
        print(f"경로: {shortcut_file}")
    except Exception as e:
        print(f"[에러] 바로가기 생성 중 실패: {e}")

if __name__ == "__main__":
    create_desktop_shortcut()
