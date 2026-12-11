param(
    [string]$ApiUrl = "http://127.0.0.1:8765"
)

$ErrorActionPreference = "Stop"
$Exe = Join-Path $PSScriptRoot "bin\LayaTui.exe"
if (-not (Test-Path $Exe)) {
    & (Join-Path $PSScriptRoot "build.ps1")
}
if (-not (Test-Path $Exe)) {
    throw "TUI executable was not created."
}
& $Exe --url $ApiUrl
exit $LASTEXITCODE
