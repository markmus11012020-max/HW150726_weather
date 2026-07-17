$ErrorActionPreference = "Stop"

# All paths are derived from the script location; no hardcoded user profile.
$ProjectRoot = $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$ConsoleApp = Join-Path $ProjectRoot "weather_app.py"
$StreamlitApp = Join-Path $ProjectRoot "app.py"

Set-Location -LiteralPath $ProjectRoot

if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
    Write-Host "Oshibka: interpretator virtualnogo okruzheniya ne naiden."
    Write-Host "Vypolnite: python -m venv venv; .\venv\Scripts\python.exe -m pip install -r requirements.txt"
    exit 1
}

# By default we launch the Streamlit web interface.
# Pass -Menu to get the chooser between CLI and Streamlit:
#   powershell -ExecutionPolicy Bypass -File .\start.ps1 -Menu
$LaunchMode = "streamlit"
if ($args -contains "-Menu" -or $args -contains "--menu" -or $args -contains "/menu") {
    $LaunchMode = "menu"
}

function Start-Streamlit {
    & $VenvPython -m streamlit run $StreamlitApp
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Start-CLI {
    & $VenvPython $ConsoleApp
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Show-Menu {
    while ($true) {
        Write-Host ""
        Write-Host "=== PROGNOZ POGODY ==="
        Write-Host "1 - Console interface (CLI)"
        Write-Host "2 - Web interface Streamlit"
        Write-Host "0 - Exit"
        $choice = (Read-Host "Vyberite rezhim").Trim()
        switch ($choice) {
            "1" { Start-CLI }
            "2" { Start-Streamlit }
            "0" { return }
            default { Write-Host "Oshibka: vyberite rezhim 1, 2 ili 0." }
        }
    }
}

switch ($LaunchMode) {
    "menu" { Show-Menu }
    default { Start-Streamlit }
}

exit $LASTEXITCODE
