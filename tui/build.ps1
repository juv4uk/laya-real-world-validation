param(
    [string]$FpcCompiler = "C:\fpcupdeluxe\fpc\bin\x86_64-win64\fpc.exe",
    [string]$FpcSourceRoot = "C:\fpcupdeluxe\fpcsrc"
)

$ErrorActionPreference = "Stop"
$Bin = Join-Path $PSScriptRoot "bin"
$Units = Join-Path $PSScriptRoot "build"

$CompilerPath = $null
if (Test-Path $FpcCompiler) {
    $CompilerPath = (Resolve-Path $FpcCompiler).Path
} else {
    $CompilerCommand = Get-Command $FpcCompiler -ErrorAction SilentlyContinue
    if ($null -ne $CompilerCommand) {
        $CompilerPath = $CompilerCommand.Source
    }
}
if ([string]::IsNullOrWhiteSpace($CompilerPath)) {
    throw "Free Pascal compiler not found. Pass -FpcCompiler or add FPC 3.3.1 to PATH."
}

$CompilerVersion = (& $CompilerPath -iV).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "Could not query the Free Pascal compiler version."
}
if ($CompilerVersion -notlike "3.3.1*") {
    throw "Free Vision Unicode build requires FPC 3.3.1; found $CompilerVersion."
}

New-Item -ItemType Directory -Force -Path $Bin, $Units | Out-Null
$CompilerArgs = @(
    "-FE$Bin",
    "-FU$Units",
    "-Fu$PSScriptRoot",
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
    Write-Host "Compiler: $CompilerPath ($CompilerVersion)"
    & $CompilerPath @CompilerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Free Pascal compilation failed with exit code $LASTEXITCODE."
    }
} finally {
    Pop-Location
}
