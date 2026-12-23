$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    python -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
    python -m PyInstaller --clean --noconfirm MyVTuber.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
    Write-Host "Built dist\MyVTuber.exe"
} finally {
    Pop-Location
}

