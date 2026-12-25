$ErrorActionPreference = 'Stop'
$projectWin = (Resolve-Path $PSScriptRoot).Path
$projectWsl = (& wsl.exe wslpath -a "$projectWin").Trim()
if ($LASTEXITCODE -ne 0 -or -not $projectWsl) {
    throw "Could not convert the project path to WSL. Ensure WSL2 and an Ubuntu 26.04 distribution are installed."
}

# Build inside the Linux filesystem, not under /mnt/c. Buildozer documents
# this as faster and more reliable than building on the mounted Windows drive.
$escapedProject = $projectWsl.Replace("'", "'\''")
$buildCommand = "set -e; rm -rf ~/DeepScopeBuild; mkdir -p ~/DeepScopeBuild; cp -a '$escapedProject/.' ~/DeepScopeBuild/; cd ~/DeepScopeBuild; chmod +x ./build_android.sh; ./build_android.sh"
& wsl.exe bash -lc $buildCommand
if ($LASTEXITCODE -ne 0) {
    throw "Android build failed. Read the WSL output above for the exact error."
}

$binWin = Join-Path $projectWin 'bin'
New-Item -ItemType Directory -Force -Path $binWin | Out-Null
$binWsl = (& wsl.exe wslpath -a "$binWin").Trim()
if ($LASTEXITCODE -ne 0 -or -not $binWsl) {
    throw "Could not resolve the Windows bin folder inside WSL."
}
$escapedBin = $binWsl.Replace("'", "'\''")
$copyBack = "set -e; mkdir -p '$escapedBin'; cp -f ~/DeepScopeBuild/bin/*.apk '$escapedBin/'"
& wsl.exe bash -lc $copyBack
if ($LASTEXITCODE -ne 0) {
    throw "The APK was built, but copying it back to Windows failed. Check ~/DeepScopeBuild/bin inside WSL."
}

Write-Host "APK copied to: $binWin" -ForegroundColor Green
