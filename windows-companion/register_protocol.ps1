$ErrorActionPreference = 'Stop'

$launcher = Join-Path $PSScriptRoot 'launcher.py'
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw "Launcher file was not found: $launcher"
}
$pythonwCommand = Get-Command 'pythonw.exe' -ErrorAction SilentlyContinue
if (-not $pythonwCommand) {
    throw 'pythonw.exe was not found. Install Python 3 and make sure it is on PATH.'
}

$protocolKey = 'HKCU:\Software\Classes\authsphere'
$commandKey = Join-Path $protocolKey 'shell\open\command'
New-Item -Path $commandKey -Force | Out-Null
Set-Item -Path $protocolKey -Value 'URL:AuthSphere Power BI Launcher'
New-ItemProperty -Path $protocolKey -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
$command = '"{0}" "{1}" "%1"' -f $pythonwCommand.Source, $launcher
Set-Item -Path $commandKey -Value $command
Write-Host 'Registered authsphere:// links for the current Windows user.'
Write-Host 'Keep this launcher folder in its current location after registration.'
