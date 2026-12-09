# Usage: lms-junction.ps1 -target <folder holding publisher\model\*.gguf>
# Show Qwen4-35B IQ2_S (files on another drive) to LM Studio through a directory junction in its models folder: no admin, no space on C:.
# Remove later with:  Remove-Item C:\Users\<you>\.lmstudio\models\qwen4rx   (removes only the pointer, not the files)
param([Parameter(Mandatory)][string]$target)
$ErrorActionPreference = 'Stop'
$link = Join-Path $env:USERPROFILE '.lmstudio\models\qwen4rx'
if (-not (Test-Path $link)) { New-Item -ItemType Junction -Path $link -Target $target | Out-Null }
Get-Item $link | Format-List FullName, LinkType, Target
lms ls
