param(
    [string]$Data,
    [string]$Config,
    [string]$Python,
    [ValidateRange(1, 65535)][int]$Port = 18791
)
. (Join-Path $PSScriptRoot 'vrl-service-common.ps1')
$Data = Get-VrlDataPath $Data
$pidPath = Get-VrlPidPath $Data $Port
$existing = Get-VrlServiceInfo $Port
if ($existing) {
    Write-Host "VRL is already running at http://127.0.0.1:$Port/ (PID $($existing.process_id))."
    exit 0
}

if (-not $Python) {
    $venvPython = Join-Path $VrlRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPython -PathType Leaf) { $Python = $venvPython }
    else { $Python = (Get-Command python.exe -ErrorAction Stop).Source }
}
$Python = (Resolve-Path -LiteralPath $Python).Path
& $Python -c 'import PIL'
if ($LASTEXITCODE -ne 0) { throw 'Pillow is missing. Install the VRL project into its virtual environment first.' }
if (-not $Config) {
    $localConfig = Join-Path $VrlRoot 'config.local.json'
    if (Test-Path -LiteralPath $localConfig -PathType Leaf) { $Config = $localConfig }
}
if ($Config) { $Config = (Resolve-Path -LiteralPath $Config).Path }
New-Item -ItemType Directory -Path $Data -Force | Out-Null
$arguments = "-m vrl.server --data `"$Data`" --port $Port"
if ($Config) { $arguments += " --config `"$Config`"" }
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
$stdout = Join-Path $Data "standalone-$Port-$stamp.out.log"
$stderr = Join-Path $Data "standalone-$Port-$stamp.err.log"
$process = Start-Process -FilePath $Python -ArgumentList $arguments -WorkingDirectory $VrlRoot `
    -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
$deadline = [DateTime]::UtcNow.AddSeconds(15)
while ([DateTime]::UtcNow -lt $deadline) {
    if ($process.HasExited) { throw "VRL exited with code $($process.ExitCode). See $stderr" }
    $info = Get-VrlServiceInfo $Port
    if ($info -and $info.process_id -eq $process.Id) {
        $record = @{ process_id = $process.Id; started_ticks = $process.StartTime.ToUniversalTime().Ticks.ToString(); port = $Port }
        $record | ConvertTo-Json | Set-Content -LiteralPath $pidPath -Encoding UTF8
        Write-Host "VRL started at http://127.0.0.1:$Port/ (PID $($process.Id))."
        exit 0
    }
    Start-Sleep -Milliseconds 250
}
if (-not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
throw "VRL did not become ready. See $stderr"
