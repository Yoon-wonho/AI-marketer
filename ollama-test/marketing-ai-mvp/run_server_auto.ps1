# run_server_auto.ps1
# FastAPI 서버를 24시간 감시하며 자동 재실행해주는 파워쉘 데몬 스크립트

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# 로그 파일 설정
$LogFile = Join-Path $ScriptDir "server.log"

# 로그 출력 헬퍼 함수
function Write-Log($message) {
    $timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $logLine = "[$timestamp] $message"
    Write-Output $logLine
    Add-Content -Path $LogFile -Value $logLine
}

Write-Log "=== 24시간 AI 마케팅 자동화 서버 감시 데몬 시작 ==="

# 가상환경 활성화 검증
$VenvPath = Join-Path $ScriptDir ".venv\Scripts\Activate.ps1"
if (Test-Path $VenvPath) {
    Write-Log "Python 가상환경(.venv)을 활성화합니다."
    . $VenvPath
} else {
    Write-Log "경고: .venv 가상환경 활성화 스크립트를 찾을 수 없습니다. 기본 시스템 Python을 사용합니다."
}

# 무한 루프 감시
while ($true) {
    Write-Log "Uvicorn 서버를 시작합니다..."
    
    # 프로세스 비동기 실행 및 출력 로깅
    $process = Start-Process -FilePath "python" -ArgumentList "-m uvicorn main:app --host 0.0.0.0 --port 8000" -NoNewWindow -PassThru -RedirectStandardOutput $LogFile -RedirectStandardError $LogFile
    
    $procId = $process.Id
    Write-Log "서버 프로세스가 정상 실행되었습니다. (PID: $procId)"
    
    # 프로세스가 종료될 때까지 대기
    $process.WaitForExit()
    
    $exitCode = $process.ExitCode
    Write-Log "서버 프로세스(PID: $procId)가 종료되었습니다. (종료 코드: $exitCode)"
    Write-Log "5초 후에 서버를 자동으로 재시작합니다..."
    
    Start-Sleep -Seconds 5
}
