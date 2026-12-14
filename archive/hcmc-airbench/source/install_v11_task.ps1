param(
    [string] $PythonPath = (Join-Path $PSScriptRoot '.deps/v11-venv/Scripts/python.exe')
)
$ErrorActionPreference = 'Stop'
$pythonExe = (Resolve-Path -LiteralPath $PythonPath).Path
$scriptPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'v11_collector.py')).Path
$protocolPath = Join-Path $PSScriptRoot 'v11_protocol.json'
$protocol = Get-Content -Raw -LiteralPath $protocolPath | ConvertFrom-Json
$taskName = 'HCMC-AirBench-V1.1-Collector'
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$firstRun = (Get-Date).AddMinutes(1)
$stopAfter = [DateTimeOffset]::Parse($protocol.target_end_exclusive_utc).AddDays(2).LocalDateTime
if ($stopAfter -le $firstRun) { throw 'Prospective protocol has ended.' }
$trigger = New-ScheduledTaskTrigger -Once -At $firstRun -RepetitionInterval (New-TimeSpan -Minutes $protocol.schedule_minutes) -RepetitionDuration ($stopAfter - $firstRun)
$action = New-ScheduledTaskAction -Execute $pythonExe -Argument ('-B -u -X utf8 "' + $scriptPath + '"') -WorkingDirectory $PSScriptRoot
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 8) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($existing) { throw "A task named $taskName already exists. Inspect its settings before replacing it." }
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Append-only NOAA and observation receipt plus PM2.5 issuance for HCMC-AirBench V1.1.'
