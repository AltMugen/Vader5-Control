$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue) -and -not (Get-Command py -ErrorAction SilentlyContinue)) {
  throw 'Python 3.11+ is required to build the portable archive.'
}
$py = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
if ($py -eq 'py') {
  & py -3 "$Root/scripts/package.py" --platform windows --output-dir "$Root/dist/release"
} else {
  & python "$Root/scripts/package.py" --platform windows --output-dir "$Root/dist/release"
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Windows portable archive written under dist/release"
