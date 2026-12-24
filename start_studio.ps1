param(
    [string]$HostAddr = "127.0.0.1",
    [int]$Port = 3100
)

Set-Location -Path $PSScriptRoot
$env:PYTHONPATH = "src"
Write-Host "Starting Shopee Affiliate AI Studio at http://localhost:$Port ..." -ForegroundColor Cyan
python -m shopee_studio serve --host $HostAddr --port $Port
