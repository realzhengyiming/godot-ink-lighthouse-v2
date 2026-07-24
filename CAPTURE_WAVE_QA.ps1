$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledGodot = [IO.Path]::GetFullPath(
    (Join-Path $ProjectRoot "..\..\.tools\godot-4.7.1\Godot_v4.7.1-stable_win64_console.exe")
)
$OutputDirectory = Join-Path $ProjectRoot "renders\wave-qa"
$Times = @("0.00", "0.65", "1.06", "1.80", "2.70", "3.35")

if (Test-Path -LiteralPath $BundledGodot) {
    $Godot = $BundledGodot
} else {
    $GodotCommand = Get-Command godot -ErrorAction SilentlyContinue
    if ($null -eq $GodotCommand) {
        throw "Godot was not found beside the workspace or on PATH."
    }
    $Godot = $GodotCommand.Source
}

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null

foreach ($Time in $Times) {
    & $Godot --path $ProjectRoot -- --capture "--wave-time=$Time"
    if ($LASTEXITCODE -ne 0) {
        throw "Godot capture failed at wave time $Time"
    }
    $SafeTime = $Time.Replace(".", "_")
    Copy-Item `
        -LiteralPath (Join-Path $ProjectRoot "renders\ink-lighthouse-v2.png") `
        -Destination (Join-Path $OutputDirectory "wave-t$SafeTime.png") `
        -Force
}

& python (Join-Path $ProjectRoot "tools\build_wave_qa_sheet.py")
if ($LASTEXITCODE -ne 0) {
    throw "Wave QA sheet generation failed."
}

# QA phases temporarily reuse the canonical render path.  Always restore the
# documented final phase so running this script cannot leave the public render
# at an arbitrary test time.
& $Godot --path $ProjectRoot -- --capture "--wave-time=1.06"
if ($LASTEXITCODE -ne 0) {
    throw "Could not restore the canonical final render."
}
