param(
    [string]$FpcSourceRoot = "C:\fpcupdeluxe\fpcsrc"
)

$ErrorActionPreference = "Stop"
$Bin = Join-Path $PSScriptRoot "bin"
$Units = Join-Path $PSScriptRoot "build"

if (-not (Get-Command fpc -ErrorAction SilentlyContinue)) {
    throw "Free Pascal compiler (fpc) is not in PATH."
}

New-Item -ItemType Directory -Force -Path $Bin, $Units | Out-Null
$CompilerArgs = @(
    "-B",
    "-FE$Bin",
    "-FU$Units",
    "-oLayaTui.exe"
)

$FreeVisionSource = Join-Path $FpcSourceRoot "packages\fv\src"
if (Test-Path (Join-Path $FreeVisionSource "uapp.pas")) {
    Write-Host "Using Free Vision Unicode sources: $FreeVisionSource"
    $CompilerArgs += "-Fu$FreeVisionSource"
    $CompilerArgs += "-Fi$FreeVisionSource"
}

$CompilerArgs += ".\laya-tui.pas"

Push-Location $PSScriptRoot
try {
    & fpc @CompilerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Free Pascal compilation failed with exit code $LASTEXITCODE."
    }
} finally {
    Pop-Location
}
