param(
    [string]$Data,
    [ValidateRange(1, 65535)][int]$Port = 18791
)
. (Join-Path $PSScriptRoot 'vrl-service-common.ps1')
$Data = Get-VrlDataPath $Data
$pidPath = Get-VrlPidPath $Data $Port
if (-not (Test-Path -LiteralPath $pidPath -PathType Leaf)) {
    throw 'No standalone launcher record exists. This script will not stop a service owned by Ariadne or another launcher.'
}
$record = Get-Content -LiteralPath $pidPath -Raw | ConvertFrom-Json
$process = Get-Process -Id $record.process_id -ErrorAction SilentlyContinue
if (-not $process) {
    Remove-Item -LiteralPath $pidPath
    Write-Host 'VRL is already stopped. Removed the stale launcher record.'
    exit 0
}
if ($process.StartTime.ToUniversalTime().Ticks.ToString() -ne $record.started_ticks) {
    throw 'The recorded PID has been reused. No process was stopped.'
}
$info = Get-VrlServiceInfo $Port
if (-not $info -or $info.process_id -ne $process.Id) {
    throw 'The recorded process is not the responding VRL service. No process was stopped.'
}
Stop-Process -Id $process.Id
$process.WaitForExit()
Remove-Item -LiteralPath $pidPath
Write-Host 'Standalone VRL stopped.'
