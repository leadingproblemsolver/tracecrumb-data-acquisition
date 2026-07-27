param(
    [switch]$DryRun,
    [int]$Workers = 1
)

$arguments = @("-m", "tracecrumb_acquisition", "--root", $PSScriptRoot + "\..", "apollo", "run", "--all", "--workers", $Workers)
if ($DryRun) { $arguments += "--dry-run" }
$env:PYTHONPATH = $PSScriptRoot + "\..\src"
python @arguments
exit $LASTEXITCODE
