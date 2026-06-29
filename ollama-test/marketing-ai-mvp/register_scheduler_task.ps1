# register_scheduler_task.ps1
# 이 스크립트는 run_server_auto.ps1 스크립트를 윈도우 작업 스케줄러(Task Scheduler)에 등록하여
# PC가 켜지거나 로그인할 때 백그라운드에서 24시간 자동으로 상시 실행되도록 설정합니다.

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DaemonScript = Join-Path $ScriptDir "run_server_auto.ps1"

$TaskName = "MarketingAIServer"
$Description = "AI 자동화 마케팅 FastAPI 서버 (24시간 자동 모니터링)"

# 파워쉘 백그라운드 실행 명령어 설정
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-WindowStyle Hidden -ExecutionPolicy Bypass -File `"$DaemonScript`""

# 트리거 설정: 사용자 로그인 시 (AtLogon) 및 부팅 시 (AtStartup)
$Trigger1 = New-ScheduledTaskTrigger -AtLogon
$Trigger2 = New-ScheduledTaskTrigger -AtStartup

# 작업 조건 및 설정 (배터리 모드에서도 실행, 자동 복구 재시도 등)
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

# 기존 동일한 작업이 있다면 먼저 삭제
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "기존에 등록되어 있던 $TaskName 작업을 삭제했습니다."
}

# 작업 등록
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger1, $Trigger2 -Settings $Settings -Description $Description -RunLevel Highest

Write-Host "=============================================="
Write-Host "작업 스케줄러 등록이 완료되었습니다!"
Write-Host "작업 이름: $TaskName"
Write-Host "동작 방식: 부팅 또는 로그인 시 백그라운드(창 없음)에서 자동으로 실행됨"
Write-Host "서버 로그 확인: $ScriptDir\server.log"
Write-Host "=============================================="
