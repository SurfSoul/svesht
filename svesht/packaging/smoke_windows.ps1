# Installs a built Svesht-<version>-Setup.exe silently, starts the app once and checks the first start: the guides are copied
# to the app's own data folder, the engine opens them, and nothing fails in the log. Then uninstalls.
#   powershell -File svesht/packaging/smoke_windows.ps1 <Setup.exe>
param([Parameter(Mandatory = $true)][string] $Setup)
$ErrorActionPreference = 'Stop'
$p = Start-Process -FilePath $Setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "the installer ended with $($p.ExitCode)" }
$exe = Join-Path $env:LOCALAPPDATA 'Programs\Svesht\Svesht.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "not installed: $exe" }
$data = Join-Path $env:LOCALAPPDATA 'Svesht\LastbookData'
if (Test-Path -LiteralPath $data) { throw "a library is already at ${data}: this check wants a clean first start" }
$app = Start-Process -FilePath $exe -PassThru
$log = Join-Path $data 'derived\logs\lastbook.log'
foreach ($i in 1..60) {
    if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern ' start pid=' -Quiet)) { break }
    if ($app.HasExited) { break }
    Start-Sleep -Seconds 1
}
Start-Sleep -Seconds 10
$alive = -not $app.HasExited
if ($alive) { Stop-Process -Id $app.Id -Force }
Write-Output '--- log'
if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Encoding UTF8 } else { Write-Output '(no log)' }
Write-Output '--- checks'
if (-not $alive) { throw "the app ended by itself with $($app.ExitCode)" }
if (-not (Test-Path -LiteralPath (Join-Path $data 'library-data\catalog.json'))) { throw "the guides were not copied to $data" }
if (-not (Test-Path -LiteralPath (Join-Path $data 'library-data\svesht-seed.json'))) { throw 'no seed stamp' }
if (Select-String -LiteralPath $log -Pattern 'Traceback' -Quiet) { throw 'an error in the log' }
$guides = @(Get-ChildItem -LiteralPath (Join-Path $data 'library-data\documents\svesht') -Filter '*.html').Count
Write-Output "first start OK: $guides guides in place"
$un = Join-Path $env:LOCALAPPDATA 'Programs\Svesht\unins000.exe'
$p = Start-Process -FilePath $un -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -Wait -PassThru
Start-Sleep -Seconds 3
if (Test-Path -LiteralPath $exe) { throw 'the uninstaller left the program' }
if (-not (Test-Path -LiteralPath (Join-Path $data 'library-data\catalog.json'))) { throw 'the uninstaller removed the library' }
Write-Output 'uninstall OK: the program is gone, the library stays'
