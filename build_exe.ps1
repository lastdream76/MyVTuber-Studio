$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
$report = Join-Path ([IO.Path]::GetTempPath()) ("myvtuber-self-test-" + [Guid]::NewGuid().ToString("N") + ".json")
try {
    python -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
    python -m PyInstaller --clean --noconfirm MyVTuber.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

    $app = Join-Path $PSScriptRoot "dist\MyVTuber.exe"
    if (-not (Test-Path -LiteralPath $app)) { throw "PyInstaller did not create dist\MyVTuber.exe." }
    $arguments = '--self-test "' + $report + '"'
    $process = Start-Process -FilePath $app -ArgumentList $arguments -PassThru -Wait
    if ($process.ExitCode -ne 0) { throw "The packaged application self-test failed with exit code $($process.ExitCode)." }
    if (-not (Test-Path -LiteralPath $report)) { throw "The packaged application did not write its self-test report." }
    $result = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
    if (-not $result.ok) { throw ("The packaged application self-test failed: " + $result.error) }
    Write-Host "Built dist\MyVTuber.exe"
} finally {
    if (Test-Path -LiteralPath $report) { Remove-Item -LiteralPath $report -Force }
    Pop-Location
}

