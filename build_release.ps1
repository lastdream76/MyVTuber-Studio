$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "build_exe.ps1")
& (Join-Path $PSScriptRoot "camera_setup\BuildUnityCapture.ps1")
& (Join-Path $PSScriptRoot "camera_setup\BuildCameraSetup.ps1")

