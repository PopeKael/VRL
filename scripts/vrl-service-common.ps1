$ErrorActionPreference = 'Stop'
$VrlRoot = Split-Path -Parent $PSScriptRoot

function Get-VrlServiceInfo {
    param([int]$Port)
    try {
        $info = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/v1/info" -TimeoutSec 2
        if ($info.service -eq 'visual-reference-library' -and $info.api_version -eq 1) { return $info }
    }
    catch { }
    return $null
}

function Get-VrlDataPath {
    param([string]$Data)
    if (-not $Data) { $Data = Join-Path $VrlRoot 'data' }
    return [System.IO.Path]::GetFullPath($Data)
}

function Get-VrlPidPath {
    param([string]$Data, [int]$Port)
    return Join-Path $Data "standalone-$Port.json"
}
