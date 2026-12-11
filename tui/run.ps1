param(
    [string]$ApiUrl = "http://127.0.0.1:8765",
    [switch]$AsciiBrand
)

$ErrorActionPreference = "Stop"

# Free Vision Unicode uses the active Windows console code page.
& chcp.com 65001 | Out-Null
$Utf8 = [System.Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $Utf8
[Console]::OutputEncoding = $Utf8
$OutputEncoding = $Utf8

$Exe = Join-Path $PSScriptRoot "bin\LayaTui.exe"
if (-not (Test-Path $Exe)) {
    & (Join-Path $PSScriptRoot "build.ps1")
}
if (-not (Test-Path $Exe)) {
    throw "TUI executable was not created."
}

$TuiArgs = @("--url", $ApiUrl)
if ($AsciiBrand) {
    $TuiArgs += "--ascii-brand"
}
& $Exe @TuiArgs
$ExitCode = $LASTEXITCODE
exit $ExitCode
