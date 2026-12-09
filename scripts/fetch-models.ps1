# Downloads the Qwen4-35B-A3B files this project uses into models\  (resumable: re-run to continue).
$ErrorActionPreference = 'Stop'
$dst = Join-Path $PSScriptRoot '..\models'
New-Item -ItemType Directory -Force $dst | Out-Null
$files = @(
  # all experts fit in 16 GB VRAM: the speed build
  'ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/Qwen4-35B-A3B-GSQ-RCO-IQ2_S-00001-of-00002.gguf',
  # the n-gram (PLE) table, shard 2 is the same for Unsloth's IQ1..Q4 builds
  'unsloth/Qwen4-35B-A3B-GGUF/UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf',
  # quality fallback (community: 136-146 tok/s on a 9070 XT)
  'unsloth/Qwen4-35B-A3B-GGUF/UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf'
)
foreach ($f in $files) {
  $parts = $f.Split('/', 3)
  $repo = "$($parts[0])/$($parts[1])"; $path = $parts[2]
  $out = Join-Path $dst (Split-Path $path -Leaf)
  Write-Host "==> $out"
  curl.exe -L --fail --retry 20 --retry-delay 5 -C - -o $out "https://huggingface.co/$repo/resolve/main/$path"
  if ($LASTEXITCODE -ne 0) { throw "download failed: $f" }
}
Write-Host 'ALL DOWNLOADS DONE'
