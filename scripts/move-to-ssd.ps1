# Moves the prepared model and the n-gram (PLE) table to an SSD: the n-gram table is read at random while decoding,
# so on a hard disk every answer stalls. Usage: scripts\move-to-ssd.ps1 -dst E:\qwen4rx-data  (then set QRX_WORK=E:\qwen4rx-data\work)
param([Parameter(Mandatory)][string]$dst, [string]$name = 'iq2s',
      [string]$ple = 'Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf')
$ErrorActionPreference = 'Stop'
$qrx = Split-Path $PSScriptRoot
$work = if ($env:QRX_WORK) { $env:QRX_WORK } else { "$qrx\work" }
New-Item -ItemType Directory -Force "$dst\work", "$dst\models" | Out-Null
robocopy "$work\$name" "$dst\work\$name" /E /MOVE /NFL /NDL /NJH /NP
Move-Item "$qrx\models\$ple" "$dst\models\" -Force
$m = Get-Content "$dst\work\$name\model.json" -Raw | ConvertFrom-Json
$m.ple = "$dst\models\$ple"
$m | ConvertTo-Json | Set-Content -Encoding ascii "$dst\work\$name\model.json"
Get-ChildItem "$dst\work\$name", "$dst\models"
"now: `$env:QRX_WORK = '$dst\work'"
