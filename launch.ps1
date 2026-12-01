param([ValidateSet('refresh','schedule','authorize','status')][string]$Action = 'refresh')
$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $utf8
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'settings.example.json') -Encoding UTF8 -Raw | ConvertFrom-Json -AsHashtable
$settingsFile = Join-Path $PSScriptRoot 'settings.json'
if (Test-Path -LiteralPath $settingsFile) {
    $localSettings = Get-Content -LiteralPath $settingsFile -Encoding UTF8 -Raw | ConvertFrom-Json -AsHashtable
    foreach ($key in $localSettings.Keys) { $config[$key] = $localSettings[$key] }
}
$engine = (Get-Process -Id $PID).Path
if ($Action -in 'authorize','schedule' -and -not $config.mailbox) { throw '请把 settings.example.json 复制为 settings.json 并填写 mailbox。' }
if ($Action -eq 'authorize') {
    Start-Process -FilePath 'https://www.microsoft.com/devicelogin'
    & $engine -NoProfile -File (Join-Path $PSScriptRoot 'mail.ps1') -Mode authorize
    exit $LASTEXITCODE
}
$taskName = 'DailyTechBrief'
if ($Action -eq 'status') {
    Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo | Format-List LastRunTime,NextRunTime,LastTaskResult | Out-Host
    & $engine -NoProfile -NonInteractive -File (Join-Path $PSScriptRoot 'mail.ps1') -Mode check
    exit $LASTEXITCODE
}
$python = & python -c 'import sys; print(sys.executable)'
if ($LASTEXITCODE -ne 0 -or -not $python -or -not (Test-Path -LiteralPath $python)) { throw '请将 Python 3.11 或更高版本加入 PATH。' }
$script = Join-Path $PSScriptRoot 'brief.py'
if ($Action -eq 'schedule') {
    $time = [datetime]::ParseExact($config.daily_time, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
    $runner = Join-Path (Split-Path $python) 'pythonw.exe'
    if (-not (Test-Path -LiteralPath $runner)) { $runner = $python }
    $job = New-ScheduledTaskAction -Execute $runner -Argument ('-B "' + $script + '" --deliver --pwsh "' + $engine + '"') -WorkingDirectory $PSScriptRoot
    $trigger = New-ScheduledTaskTrigger -Daily -At $time
    $opts = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 15) -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
    $principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($existing -and $existing.Actions.Arguments -notlike ('*' + $script + '*')) { throw '同名任务属于其他目录，请先检查任务计划程序。' }
    Register-ScheduledTask -TaskName $taskName -Action $job -Trigger $trigger -Settings $opts -Principal $principal -Description '生成硬件、LLM 和 Infra 早报，并通过指定邮箱发送。' -Force | Out-Null
    Get-ScheduledTaskInfo -TaskName $taskName | Select-Object NextRunTime
} else {
    & $python -B $script
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Start-Process -FilePath (Join-Path $PSScriptRoot 'out/早报.html')
}
