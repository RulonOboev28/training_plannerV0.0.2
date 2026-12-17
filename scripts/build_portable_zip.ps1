# Portable zip: exe + data (current autosave). Run: .\scripts\build_portable_zip.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

& (Join-Path $Root "scripts\build_release.ps1")

$AppName = "TrainingPlanConstructor"
$dist = Join-Path $Root "dist\$AppName"
$dataDest = Join-Path $dist "data"
New-Item -ItemType Directory -Force -Path $dataDest | Out-Null

$profileData = Join-Path $env:USERPROFILE ".training_constructor"
if (Test-Path $profileData) {
    Copy-Item -Path (Join-Path $profileData "*") -Destination $dataDest -Recurse -Force
    Write-Host "==> Copied user data from $profileData"
} else {
    Write-Warning "No ~/.training_constructor - data folder will be empty"
}

$readmePath = Join-Path $dist "PORTABLE_README.txt"
$lines = @(
    "Training Plan Constructor - portable build",
    "",
    "1. Unpack the zip to any folder.",
    "2. Run TrainingPlanConstructor.exe inside the folder.",
    "3. Plan files are in the data subfolder (autosave.tplan).",
    "",
    "Python is not required."
)
Set-Content -Path $readmePath -Value $lines -Encoding UTF8

$stamp = Get-Date -Format "yyyy-MM-dd"
$zipPath = Join-Path $Root "dist\TrainingPlanConstructor_portable_$stamp.zip"
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }

Compress-Archive -Path $dist -DestinationPath $zipPath -Force
$sizeMb = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
Write-Host ""
Write-Host "Archive: $zipPath"
Write-Host "Size MB: $sizeMb"
