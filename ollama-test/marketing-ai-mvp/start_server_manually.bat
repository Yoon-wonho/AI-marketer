@echo off
chcp 65001 > nul
title AI 마케팅 자동화 수동 실행기

echo ==============================================
echo  AI 마케팅 자동화 FastAPI 서버 수동 시작 (대시보드)
echo  로그가 실시간으로 화면에 출력됩니다.
echo ==============================================
echo.

cd /d "%~dp0"

:: 가상환경 체크 및 활성화
if exist .venv\Scripts\activate.bat (
    echo 가상환경 .venv 활성화 중...
    call .venv\Scripts\activate.bat
) else (
    echo [경고] .venv 가상환경이 발견되지 않았습니다. 기본 시스템 Python을 사용합니다.
)

echo.
echo 서버 실행 주소: http://localhost:8000
echo 종료하려면 창을 닫거나 Ctrl + C 를 누르세요.
echo.

python -m uvicorn main:app --host 0.0.0.0 --port 8000

pause
