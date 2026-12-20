
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$package = Join-Path $PSScriptRoot "package"

Write-Host "Preparing Blanket Run deployment..."

if (Test-Path $package) {
    Remove-Item $package -Recurse -Force
}

New-Item -ItemType Directory -Path $package | Out-Null

Copy-Item `
    (Join-Path $backend "app") `
    -Destination $package -Recurse

Copy-Item `
    (Join-Path $backend "requirements.txt") `
    -Destination $package

Get-ChildItem $package -Recurse -Directory `
    -Filter "__pycache__" |
    Remove-Item -Recurse -Force

Get-ChildItem $package -Recurse -File `
    -Filter "*.pyc" |
    Remove-Item -Force

Write-Host "Deployment package prepared successfully." `
    -ForegroundColor Green

Get-ChildItem $package
