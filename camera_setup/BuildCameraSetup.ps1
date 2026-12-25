$ErrorActionPreference = "Stop"
$camera = $PSScriptRoot
$root = Split-Path $camera -Parent
$dist = Join-Path $root "dist"
$app = Join-Path $dist "MyVTuber.exe"
if (-not (Test-Path -LiteralPath $app)) { throw "Build dist\MyVTuber.exe first." }
$license = Join-Path $root "launcher\license.html"
if (-not (Test-Path -LiteralPath $license)) { throw "The project license page is missing." }
$build = Join-Path $dist "camera-build"
New-Item -ItemType Directory -Force $build | Out-Null
$cameraBuild = $build
$compiler = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path -LiteralPath $compiler)) {
    throw ".NET Framework 4.x x64 compiler (csc.exe) is required to build the installer."
}
foreach ($file in @("UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll")) {
    if (-not (Test-Path -LiteralPath (Join-Path $cameraBuild $file))) {
        throw "Build the patched Unity Capture filters before packaging the installer."
    }
}
$versionText = Get-Content -LiteralPath (Join-Path $root "core\version.py") -Raw
if ($versionText -notmatch '(?m)^VERSION = "(\d+\.\d+\.\d+)"') { throw "Invalid project version." }
$version = $Matches[1]
$versionFile = Join-Path $build "VersionInfo.cs"
[IO.File]::WriteAllText($versionFile, ('public static class BuildInfo { public const string Version = "' + $version + '"; }'), [Text.Encoding]::UTF8)
foreach ($arch in @("x64", "x86")) {
    & $compiler /nologo /target:exe ("/platform:" + $arch) ("/out:" + (Join-Path $build ("CameraSetup-" + $arch + ".exe"))) (Join-Path $camera "CameraSetup.cs")
    if ($LASTEXITCODE -ne 0) { throw "Camera helper compilation failed." }
}
$common = @("/nologo", "/codepage:65001", "/target:winexe", "/platform:x64",
    "/reference:System.Windows.Forms.dll", "/reference:Microsoft.CSharp.dll",
    ("/win32manifest:" + (Join-Path $camera "admin.manifest")),
    ("/win32icon:" + (Join-Path $root "assets\app.ico")))
$uninstaller = Join-Path $build "MyVTuber_Uninstall.exe"
$uninstallArgs = $common + @("/define:UNINSTALLER", ("/out:" + $uninstaller),
    (Join-Path $camera "Installer.cs"), $versionFile)
& $compiler @uninstallArgs
if ($LASTEXITCODE -ne 0) { throw "Uninstaller compilation failed." }
$argsList = $common + @(("/out:" + (Join-Path $dist "MyVTuber_Setup.exe")),
    ("/resource:" + $uninstaller + ",MyVTuber_Uninstall.exe"))
foreach ($file in @("UnityCaptureFilter64.dll", "UnityCaptureFilter32.dll")) {
    $argsList += "/resource:" + (Join-Path $cameraBuild $file) + "," + $file
}
foreach ($file in @("CameraSetup-x64.exe", "CameraSetup-x86.exe")) {
    $argsList += "/resource:" + (Join-Path $build $file) + "," + $file
}
$argsList += "/resource:" + $app + ",MyVTuber.exe"
$argsList += "/resource:" + $license + ",license.html"
$argsList += (Join-Path $camera "Installer.cs")
$argsList += $versionFile
& $compiler @argsList
if ($LASTEXITCODE -ne 0) { throw "Installer compilation failed." }
Write-Host "Built dist\MyVTuber_Setup.exe"
$signature = Get-AuthenticodeSignature -LiteralPath (Join-Path $dist "MyVTuber_Setup.exe")
if ($signature.Status -eq "Valid") {
    Write-Host "Installer signature: Valid"
} else {
    Write-Warning ("Installer is not signed with a trusted code-signing certificate (status: " +
        $signature.Status + ").")
}

