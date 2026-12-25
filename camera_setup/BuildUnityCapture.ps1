$ErrorActionPreference = "Stop"

$revision = "3ed54c325e0ad71afcf4f246c07e5e17b3d7f2d2"
$root = Split-Path $PSScriptRoot -Parent
$work = Join-Path ([IO.Path]::GetTempPath()) ("myvtuber-unitycapture-" + [Guid]::NewGuid().ToString("N"))
$archive = Join-Path $work "source.zip"
$expanded = Join-Path $work "source"
$output = Join-Path $root "dist\camera-build"
$url = "https://github.com/schellingb/UnityCapture/archive/" + $revision + ".zip"

New-Item -ItemType Directory -Force $expanded | Out-Null
try {
    Invoke-WebRequest -Uri $url -OutFile $archive -UseBasicParsing
    Expand-Archive -LiteralPath $archive -DestinationPath $expanded
    $sourceRoot = Get-ChildItem -LiteralPath $expanded -Directory | Select-Object -First 1
    if (-not $sourceRoot) { throw "Unity Capture source archive is empty." }

    $filter = Join-Path $sourceRoot.FullName "Source\UnityCaptureFilter.cpp"
    $source = [IO.File]::ReadAllText($filter)
    $rgbFirst = "pBmi->biBitCount = (iPos >= (sizeof(_media)/sizeof(_media[0])) ? 32 : 24);"
    $argbFirst = "pBmi->biBitCount = (iPos < (sizeof(_media)/sizeof(_media[0])) ? 32 : 24);"
    if ($source.IndexOf($rgbFirst) -lt 0 -or
        $source.IndexOf($rgbFirst) -ne $source.LastIndexOf($rgbFirst)) {
        throw "Unity Capture format-order patch did not match the pinned source."
    }
    [IO.File]::WriteAllText(
        $filter, $source.Replace($rgbFirst, $argbFirst), [Text.UTF8Encoding]::new($false))

    $project = Join-Path $sourceRoot.FullName "Source\UnityCaptureFilter.vcxproj"
    $msbuild = (Get-Command msbuild.exe -ErrorAction Stop).Source
    $installation = Split-Path (Split-Path (Split-Path (Split-Path $msbuild -Parent) -Parent) -Parent) -Parent
    $vcTargets = Join-Path $installation "MSBuild\Microsoft\VC"
    $platformToolsets = @(
        foreach ($target in Get-ChildItem -LiteralPath $vcTargets -Directory) {
            $platforms = Join-Path $target.FullName "Platforms\Win32\PlatformToolsets"
            if (Test-Path -LiteralPath $platforms) {
                Get-ChildItem -LiteralPath $platforms -Directory |
                    Where-Object {
                        $_.Name -match "^v\d+$" -and
                        (Test-Path -LiteralPath (Join-Path $_.FullName "Toolset.props"))
                    } |
                    Select-Object -ExpandProperty Name
            }
        }
    ) | Sort-Object { [int]($_ -replace "^v", "") } -Unique
    if (-not $platformToolsets) {
        throw "No installed Visual Studio C++ platform toolset was found under $vcTargets."
    }
    $platformToolset = $platformToolsets[-1]
    New-Item -ItemType Directory -Force $output | Out-Null
    foreach ($platform in @("x64", "Win32")) {
        & $msbuild $project /nologo /m "/p:Configuration=Release" ("/p:Platform=" + $platform) ("/p:PlatformToolset=" + $platformToolset)
        if ($LASTEXITCODE -ne 0) { throw "Unity Capture $platform build failed." }

        $name = if ($platform -eq "x64") { "UnityCaptureFilter64.dll" } else { "UnityCaptureFilter32.dll" }
        $targetName = [IO.Path]::GetFileNameWithoutExtension($name)
        $built = Join-Path $sourceRoot.FullName ("Source\Build\Release-" + $targetName + "\" + $name)
        if (-not (Test-Path -LiteralPath $built)) { throw "Expected build output is missing: $built" }
        Copy-Item -LiteralPath $built -Destination (Join-Path $output $name) -Force
        Write-Host "Built $name with ARGB32 listed before RGB24."
    }
}
finally {
    if (Test-Path -LiteralPath $work) {
        Remove-Item -LiteralPath $work -Recurse -Force
    }
}
