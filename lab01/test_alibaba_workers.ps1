$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$benchmark = Join-Path $PSScriptRoot 'benchmark_alibaba.py'

if (-not $env:DASHSCOPE_API_KEY) {
    $key = Read-Host 'Alibaba Singapore Pay-as-you-go API key' -AsSecureString
    $env:DASHSCOPE_API_KEY = [System.Net.NetworkCredential]::new('', $key).Password
}

foreach ($workers in 1, 9, 18, 36, 72) {
    $pages = if ($workers -eq 1) { 1 } else { 2 * $workers }
    $lines = & $python -u $benchmark --workers $workers --limit 0 --max-pages $pages
    $exitCode = $LASTEXITCODE
    $lines | Write-Output
    $measurement = $lines | Where-Object { $_ -match '^\{"workers":' } | Select-Object -Last 1
    if ($exitCode -ne 0 -or -not $measurement) { exit 1 }
    if (($measurement | ConvertFrom-Json).http_429_count -gt 0) {
        Write-Output 'Rate limiting observed. Stopping before the next level.'
        break
    }
}
