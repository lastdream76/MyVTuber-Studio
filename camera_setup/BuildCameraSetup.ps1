$ErrorActionPreference = "Stop"
$camera = $PSScriptRoot
$root = Split-Path $camera -Parent
$dist = Join-Path $root "dist"
$app = Join-Path $dist "MyVTuber.exe"
if (-not (Test-Path -LiteralPath $app)) { throw "Build dist\MyVTuber.exe first." }
$build = Join-Path $dist "camera-build"
New-Item -ItemType Directory -Force $build | Out-Null
$compiler = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
foreach ($arch in @("x64", "x86")) {
    & $compiler /nologo /target:exe ("/platform:" + $arch) ("/out:" + (Join-Path $build ("CameraSetup-" + $arch + ".exe"))) (Join-Path $camera "CameraSetup.cs")
    if ($LASTEXITCODE -ne 0) { throw "Camera helper compilation failed." }
}
$argsList = @("/nologo", "/codepage:65001", "/target:winexe", "/platform:x64",
    "/reference:System.Windows.Forms.dll", "/reference:Microsoft.CSharp.dll",
    ("/win32manifest:" + (Join-Path $camera "admin.manifest")),
    ("/win32icon:" + (Join-Path $root "assets\app.ico")),
    ("/out:" + (Join-Path $dist "MyVTuber_Setup.exe")))
foreach ($file in @("UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll")) {
    $argsList += "/resource:" + (Join-Path $camera $file) + "," + $file
}
foreach ($file in @("CameraSetup-x64.exe", "CameraSetup-x86.exe")) {
    $argsList += "/resource:" + (Join-Path $build $file) + "," + $file
}
$argsList += "/resource:" + $app + ",MyVTuber.exe"
$argsList += (Join-Path $camera "Installer.cs")
& $compiler @argsList
if ($LASTEXITCODE -ne 0) { throw "Installer compilation failed." }
Write-Host "Built dist\MyVTuber_Setup.exe"

