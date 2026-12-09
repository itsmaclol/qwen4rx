# RadixArk/Qwen4-35B-A3B-Dflash2 (Apache-2.0) at the revision and SHA-256 Strata pins (strata_control/drafting.py),
# packed for the engine with Strata's own tools/dflash2_pack.py (Q4_0 matrices, then Q4_0 selector codebooks).
$ErrorActionPreference = 'Stop'
$rev = 'e2d573467f835d61d460885e34eb2b0fdd52f187'
$qrx = Split-Path $PSScriptRoot
# next to the prepared models, where `qwen4rx.py serve` looks for it ($QRX_WORK\..\dflash2)
$work = if ($env:QRX_WORK) { $env:QRX_WORK } else { "$qrx\work" }
$dir = Join-Path (Split-Path $work) 'dflash2'
$py = "$qrx\toolchain\rocm\Scripts\python.exe"
$tool = "$qrx\strata\terminal\tools\dflash2_pack.py"
New-Item -ItemType Directory -Force $dir | Out-Null
$want = @{ 'config.json' = '62812584d0cb5a1824a8141d7996cd546a97df952fe785a8e6e0c07e96a0801f';
           'model.safetensors' = '50dd263ecee4e8e8ec26c1a7c3d3b9630450305483c35cad2f4b60cb7ad3dc9d' }
foreach ($f in $want.Keys) {
  curl.exe -L --fail --retry 10 -C - -o "$dir\$f" "https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/resolve/$rev/$f"
  $h = (Get-FileHash "$dir\$f" -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $want[$f]) { throw "$f sha256 $h does not match the pinned $($want[$f])" }
  "$f sha256 OK"
}
& $py $tool "$dir\model.safetensors" "$dir\config.json" "$dir\qwen4-35b-a3b-dflash2.q4_0.pack" --q4_0
& $py $tool --convert-selector "$dir\qwen4-35b-a3b-dflash2.q4_0.pack" "$dir\qwen4-35b-a3b-dflash2.q4_0-selq4.pack"
foreach ($p in @(@('qwen4-35b-a3b-dflash2.q4_0.pack','0396fbc9a0569ec33e3890408491ccb1dc7e5c2fc5e771a58763293beed21d29'),
                 @('qwen4-35b-a3b-dflash2.q4_0-selq4.pack','5998c27230a728413d0011a3f9522ea9f856b1ccd8d7f078c4a3335b62ff008b'))) {
  $h = (Get-FileHash "$dir\$($p[0])" -Algorithm SHA256).Hash.ToLower()
  "{0}: {1}" -f $p[0], $(if ($h -eq $p[1]) { 'matches Strata''s pinned hash' } else { "DIFFERS ($h)" })
}
Write-Host 'DFLASH2 DONE'
