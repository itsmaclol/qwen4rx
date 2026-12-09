# ROCm (TheRock wheels, gfx1201 only) + cmake/ninja/numpy/gguf into toolchain\rocm (nothing installed system-wide).
$ErrorActionPreference = 'Stop'
$qrx = Split-Path $PSScriptRoot
New-Item -ItemType Directory -Force "$qrx\tmp" | Out-Null
$env:TEMP = "$qrx\tmp"; $env:TMP = "$qrx\tmp"; $env:PIP_CACHE_DIR = "$qrx\tmp\pip"
$venv = "$qrx\toolchain\rocm"
$ver = if ($env:STRATA_ROCM_VERSION) { $env:STRATA_ROCM_VERSION } else { '10.2.0a20260930' }  # the build Strata ships for the RX 9070
if (-not (Test-Path "$venv\Scripts\python.exe")) { python -m venv $venv }
& "$venv\Scripts\python.exe" -m pip install --disable-pip-version-check --index-url https://nightly.repo.amd.com/rocm/whl-next/ "rocm[libraries,devel,device-gfx1201]==$ver"
if ($LASTEXITCODE) { throw 'rocm wheels failed' }
& "$venv\Scripts\rocm-sdk.exe" init
& "$venv\Scripts\python.exe" -m pip install --disable-pip-version-check cmake ninja numpy gguf sentencepiece regex jinja2 pillow psutil zstandard
if ($LASTEXITCODE) { throw 'tools failed' }
& "$venv\Scripts\rocm-sdk.exe" path --root
Write-Host 'ROCM SETUP DONE'
