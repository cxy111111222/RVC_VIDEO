# Download RVC pretrained models
param(
    [string]$ModelDir = ".work/rvc_models"
)

$ErrorActionPreference = "Stop"
$BaseUrl = "https://hf-mirror.com/AEmotionStudio/rvc-models/resolve/main"

$Files = @(
    @{ Remote = "D2.pth"; Local = "model.pth" },
    @{ Remote = "D2.index"; Local = "index.index" }
)

foreach ($item in $Files) {
    $out = Join-Path $ModelDir $item.Local
    $dir = Split-Path $out -Parent
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $minBytes = if ($item.Local -match "\.(json|yaml|index)$") { 100 } else { 1000000 }
    if ((Test-Path $out) -and (Get-Item $out).Length -gt $minBytes) {
        Write-Host "skip $($item.Local)"
        continue
    }
    $url = "$BaseUrl/$($item.Remote)"
    Write-Host "download $($item.Remote) ..."
    curl.exe -L --connect-timeout 60 --retry 5 -o $out $url
    if (-not (Test-Path $out) -or (Get-Item $out).Length -lt $minBytes) {
        Write-Error "failed: $($item.Local)"
    }
    Write-Host "ok $((Get-Item $out).Length) bytes"
}
Write-Host "RVC models ready."