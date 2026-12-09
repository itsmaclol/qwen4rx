# Bench a model in LM Studio's server with qwen4rx's own 6 prompts (tok/s = tokens / wall time: includes the short prompt read).
param([string]$model = 'qwen3.8-27b-uncensored-hauhaucs-aggressive-mtp', [string]$tag = 'lms-qwen38-27b-best', [int]$ctx = 8192,
      [int]$reps = 1, [string]$extra = '--speculative-draft-mtp', [string]$gpu = 'max')
lms server start
lms unload --all
$g = if ($gpu -eq 'auto') { @() } else { @('--gpu', $gpu) }
$a = @('load', $model) + $g + @('--context-length', $ctx, '--parallel', '1', '-y') + ($extra -split ' ' | Where-Object { $_ })
& lms @a
lms ps
$qrx = Split-Path $PSScriptRoot
& "$qrx\toolchain\rocm\Scripts\python.exe" "$qrx\qwen4rx.py" bench --url http://127.0.0.1:1235 --model $model --reps $reps --max-tokens 600 --save "$qrx\results\$tag.json"
Write-Host 'LMS BENCH DONE'
