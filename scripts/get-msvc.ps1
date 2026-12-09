# Portable MSVC + Windows SDK into toolchain\msvc (nothing installed system-wide, nothing on C:).
# Uses mmozeiko's portable-msvc.py, which downloads from Microsoft's own package feed. It asks YOU to accept the license.
$ErrorActionPreference = 'Stop'
$qrx = Split-Path $PSScriptRoot
New-Item -ItemType Directory -Force "$qrx\tmp" | Out-Null
$env:TEMP = "$qrx\tmp"; $env:TMP = "$qrx\tmp"
$tc = "$qrx\toolchain"
New-Item -ItemType Directory -Force $tc | Out-Null
Set-Location $tc
curl.exe -L --fail -o portable-msvc.py 'https://gist.githubusercontent.com/mmozeiko/7f3162ec2988e81e56d5c4e22cde9977/raw/portable-msvc.py'
python portable-msvc.py --help | Select-Object -First 30
