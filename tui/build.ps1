$ErrorActionPreference = "Stop"
$Bin = Join-Path $PSScriptRoot "bin"
$Units = Join-Path $PSScriptRoot "build"

if (-not (Get-Command fpc -ErrorAction SilentlyContinue)) {
    throw "Free Pascal compiler (fpc) is not in PATH."
}

New-Item -ItemType Directory -Force -Path $Bin, $Units | Out-Null
Push-Location $PSScriptRoot
try {
    & fpc "-FE$Bin" "-FU$Units" "-oLayaTui.exe" ".\laya-tui.pas"
    if ($LASTEXITCODE -ne 0) {
        throw "Free Pascal compilation failed with exit code $LASTEXITCODE."
    }
} finally {
    Pop-Location
}
