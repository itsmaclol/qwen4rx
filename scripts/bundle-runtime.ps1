# Put ROCm's HIP runtime DLLs beside strata.exe (Windows searches the program's folder before System32, where the
# driver's own amdhip64_7.dll lives). This is what Strata's package_windows.py does for its release zips.
$ErrorActionPreference = 'Stop'
$qrx = Split-Path $PSScriptRoot
$build = if ($env:QRX_BUILD) { $env:QRX_BUILD } else { "$qrx\build\win-gfx1201" }
$root = & "$qrx\toolchain\rocm\Scripts\rocm-sdk.exe" path --root
$exeDir = Split-Path (Get-ChildItem $build -Recurse -Filter strata.exe | Select-Object -First 1).FullName
Get-ChildItem "$root\bin" -Filter *.dll | Where-Object { $_.Name -match '^(amdhip64|amd_comgr|hiprtc|rocblas|hipblas|hipblaslt|rocsolver|rocsparse|libhipblaslt|roctx)' } |
  ForEach-Object { Copy-Item $_.FullName $exeDir -Force; "copied $($_.Name)" }
foreach ($d in 'rocblas','hipblaslt') { if (Test-Path "$root\bin\$d") { Copy-Item "$root\bin\$d" $exeDir -Recurse -Force; "copied $d\ (kernel libraries)" } }
"engine dir: $exeDir"
