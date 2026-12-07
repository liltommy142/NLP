$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv-yc2\Scripts\python.exe'
$cookies = Join-Path $PSScriptRoot 'cookies.json'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Missing .venv-yc2 Python environment.' }
if (!(Test-Path -LiteralPath $cookies -PathType Leaf)) { throw 'Missing cookies.json. Run login.py first.' }

$runName = 'yc2_trial_' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff')
$run = Join-Path $PSScriptRoot ".runs\$runName"
New-Item -ItemType Directory -Path $run -Force | Out-Null
Copy-Item -LiteralPath $cookies -Destination (Join-Path $run 'cookies.json')

$env:GROUP_URL = 'https://www.facebook.com/groups/322453387859386/'
$env:OUTPUT_DIR = $run
$env:TARGET_POSTS = '10'
$env:YC2_JSONL_ONLY = '1'
$env:DRY_RUN = '0'
$env:LOOP_FOREVER = '0'
$env:MAX_RESTARTS = '1'
$env:HEADLESS = '1'

& $python (Join-Path $PSScriptRoot 'crawler.py')
if ($LASTEXITCODE -ne 0) { throw "Crawler exited with code $LASTEXITCODE." }

$output = Join-Path $run 'posts.jsonl'
if (!(Test-Path -LiteralPath $output -PathType Leaf)) { throw "No posts saved in $run" }
$rows = @(Get-Content -LiteralPath $output -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json })
$unique = @($rows.post_id | Sort-Object -Unique).Count
if ($rows.Count -ne 10 -or $unique -ne 10) {
    throw "Expected 10 unique posts, found $($rows.Count) rows and $unique unique IDs in $output"
}
Write-Output "Verified 10 unique posts: $output"
