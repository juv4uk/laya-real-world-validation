# Head-only fine-tune of Laya `multilingual` (UK/EN technical diagnostics).
# Reproduces the primary run (seed 42). Pass -Seed / -Out for another run.
param(
    [int]$Seed = 42,
    [string]$Out = "artifacts/laya-multilingual-uk-tech-v1",
    [int]$Epochs = 8,
    [double]$HeadLr = 5e-4
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$env:PYTORCH_CUDA_ALLOC_CONF = "expandable_segments:True"

& .\.venv-cu126\Scripts\laya-train.exe `
    --base multilingual `
    --data data\train.jsonl `
    --eval data\validation.jsonl `
    --out $Out `
    --epochs $Epochs `
    --micro-batch 2 `
    --grad-accum 4 `
    --head-lr $HeadLr `
    --freeze-encoder `
    --loss soft-ce `
    --device cuda `
    --seed $Seed `
    --max-len 512 `
    --head-max-len 320

if ($LASTEXITCODE -ne 0) { throw "laya-train failed with exit code $LASTEXITCODE" }
Write-Host "Training complete: $Out"
