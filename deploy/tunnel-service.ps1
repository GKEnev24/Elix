# Run once on the Windows PC that has Ollama and the model (RTX GPU).
# It installs the AI tunnel as a background task that starts when you sign in
# to Windows, runs hidden, waits for Ollama and reconnects by itself.
#
#   Install:    powershell -ExecutionPolicy Bypass -File tunnel-service.ps1 -Key C:\Users\User\Downloads\elix.pem
#   Status:     powershell -ExecutionPolicy Bypass -File tunnel-service.ps1 -Status
#   Remove:     powershell -ExecutionPolicy Bypass -File tunnel-service.ps1 -Remove
#
# Log file: %LOCALAPPDATA%\Elix\tunnel.log
param(
    [string]$Key,
    [string]$HostName = "elix-galin.spaincentral.cloudapp.azure.com",
    [string]$User = "azureuser",
    [switch]$Status,
    [switch]$Remove,
    [switch]$NoSleep
)

$TaskName = "Elix AI tunnel"
$Dir = Join-Path $env:LOCALAPPDATA "Elix"
$KeyCopy = Join-Path $Dir "elix.pem"
$Loop = Join-Path $Dir "tunnel-loop.ps1"
$Log = Join-Path $Dir "tunnel.log"

if ($Status) {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) { Write-Host "Not installed."; exit 0 }
    Write-Host "Task state: $($task.State)"
    if (Test-Path $Log) { Write-Host "--- last log lines ---"; Get-Content $Log -Tail 10 }
    exit 0
}

if ($Remove) {
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name='ssh.exe'" |
        Where-Object { $_.CommandLine -like "*11435:127.0.0.1:11434*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Write-Host "Removed. The key copy stays in $Dir (delete the folder if you want)."
    exit 0
}

if (-not $Key) { Write-Error "Give the key: -Key C:\path\elix.pem"; exit 1 }
if (-not (Test-Path $Key)) { Write-Error "Key file not found: $Key"; exit 1 }
if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    Write-Error "ssh is missing. Settings > System > Optional features > add 'OpenSSH Client'."; exit 1
}

New-Item -ItemType Directory -Force -Path $Dir | Out-Null
Copy-Item $Key $KeyCopy -Force
# ssh refuses a key file that other users can read
icacls $KeyCopy /inheritance:r /grant:r "$($env:USERNAME):(R)" | Out-Null

# the loop that the task runs; it never exits on its own
@"
`$ErrorActionPreference = 'Continue'
function Log(`$m) {
    `$line = "`$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') `$m"
    Add-Content -Path '$Log' -Value `$line
    if ((Get-Item '$Log').Length -gt 1MB) { Get-Content '$Log' -Tail 200 | Set-Content '$Log' }
}
Log 'tunnel task started'
while (`$true) {
    try { Invoke-RestMethod http://127.0.0.1:11434/api/tags -TimeoutSec 5 | Out-Null }
    catch { Log 'Ollama is not answering on this PC, waiting 15 s'; Start-Sleep 15; continue }
    Log 'connecting to $HostName'
    & ssh -i '$KeyCopy' -N -R 127.0.0.1:11435:127.0.0.1:11434 ``
        -o ServerAliveInterval=30 -o ServerAliveCountMax=3 ``
        -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=accept-new ``
        -o BatchMode=yes -o ConnectTimeout=15 ``
        '$User@$HostName' 2>&1 | ForEach-Object { Log "ssh: `$_" }
    Log "tunnel closed (exit `$LASTEXITCODE), retrying in 10 s"
    Start-Sleep 10
}
"@ | Set-Content -Path $Loop -Encoding UTF8

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Loop`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable -MultipleInstances IgnoreNew

Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Keeps the SSH tunnel from the Elix server to this PC's Ollama open." | Out-Null
Start-ScheduledTask -TaskName $TaskName

if ($NoSleep) {
    # the tunnel dies when the PC sleeps; keep it awake while plugged in
    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    Write-Host "Sleep on mains power turned off."
}

Write-Host "Installed '$TaskName'. It runs now and every time you sign in to Windows."
Write-Host "Check it with:  powershell -ExecutionPolicy Bypass -File tunnel-service.ps1 -Status"
Write-Host "Log file:       $Log"
