# Run this on the Windows PC that has Ollama and the model (RTX GPU).
# It makes the PC's Ollama available to the Elix server through an SSH tunnel
# and reconnects by itself if the connection drops. Leave the window open.
#
#   powershell -ExecutionPolicy Bypass -File deploy\tunnel.ps1 -Key C:\path\elix-key.pem
param(
    [Parameter(Mandatory = $true)][string]$Key,
    [string]$HostName = "elix-galin.spaincentral.cloudapp.azure.com",
    [string]$User = "azureuser"
)

if (-not (Test-Path $Key)) { Write-Error "Key file not found: $Key"; exit 1 }

# ssh refuses a key file that other users can read
icacls $Key /inheritance:r /grant:r "$($env:USERNAME):(R)" | Out-Null

Write-Host "Checking that Ollama answers on this PC..."
try { Invoke-RestMethod http://127.0.0.1:11434/api/tags | Out-Null }
catch { Write-Error "Ollama is not running on this PC (http://127.0.0.1:11434). Start it first."; exit 1 }

while ($true) {
    Write-Host "$(Get-Date -Format T) tunnel starting to $HostName"
    ssh -i $Key -N `
        -R 127.0.0.1:11435:127.0.0.1:11434 `
        -o ServerAliveInterval=30 -o ServerAliveCountMax=3 `
        -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=accept-new `
        "$User@$HostName"
    Write-Host "$(Get-Date -Format T) tunnel closed, retrying in 5 s (Ctrl+C to stop)"
    Start-Sleep -Seconds 5
}
