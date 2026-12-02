$ErrorActionPreference = 'Stop'
$desktop = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$build = Join-Path $desktop 'build'
New-Item -ItemType Directory -Force -Path $build | Out-Null
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw 'Install the Visual Studio C++ x64 build tools.' }
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
Push-Location $build
try {
    & cl.exe /nologo /O2 /W4 /MT (Join-Path $PSScriptRoot 'recovery.c') /link /SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup /OUT:AirCursor-Recovery.exe user32.lib
    if ($LASTEXITCODE) { throw 'AirCursor Recovery failed to build.' }
} finally {
    Pop-Location
}
