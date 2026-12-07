# ===========================================================================
#  Kraken AI - Windows installer (from a git checkout or source zip)
#
#    Double-click install.bat   (or: powershell -ExecutionPolicy Bypass -File install.ps1)
#
#  Prefer a normal setup program? Download KrakenAI-Setup-<version>.exe from
#  the Releases page - it runs this same installer for you.
#
#  Options:  -Yes  -NoAutostart  -NoClients  -Tools  -Only "claude-code,vscode"
#            -Uninstall
#  No administrator rights needed (everything is per-user).
# ===========================================================================
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$NoAutostart,
    [switch]$NoClients,
    [switch]$Tools,
    [string]$Only = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$Cli = Join-Path $Repo "app\cli.py"
$PyFallbackUrl = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"

function Say($m, $c = "Gray") { Write-Host "  $m" -ForegroundColor $c }

function Refresh-Path {
    $m = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $u = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$m;$u"
}

# Returns the full path of a usable Python (>= 3.10, with tkinter), or $null.
function Find-Python {
    $candidates = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "-3.12", "-3.13", "-3.11", "-3.10", "-3") {
            try {
                $p = & py $v -c "import sys; print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and $p) { $candidates += $p.Trim() }
            } catch {}
        }
    }
    foreach ($n in "python", "python3") {
        $cmd = Get-Command $n -ErrorAction SilentlyContinue
        # skip the Microsoft Store stub in WindowsApps - it is not a real Python
        if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { $candidates += $cmd.Source }
    }
    $candidates += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    foreach ($c in ($candidates | Select-Object -Unique)) {
        try {
            & $c -c "import sys, tkinter, venv; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) { return $c }
        } catch {}
    }
    return $null
}

function Install-Python {
    Say "Python 3.10+ (with Tk) was not found - installing Python 3.12 for your user..." Cyan
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        & winget install -e --id Python.Python.3.12 --scope user --silent `
            --accept-package-agreements --accept-source-agreements | Out-Host
    } else {
        $exe = Join-Path $env:TEMP "python-3.12-setup.exe"
        Say "downloading $PyFallbackUrl"
        Invoke-WebRequest -Uri $PyFallbackUrl -OutFile $exe -UseBasicParsing
        $p = Start-Process -FilePath $exe -Wait -PassThru -ArgumentList `
            "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_tcltk=1", "Include_launcher=1", "Include_pip=1"
        if ($p.ExitCode -ne 0) { throw "Python installer failed with exit code $($p.ExitCode)" }
    }
    Refresh-Path
}

Write-Host ""
Write-Host "   K R A K E N   A I" -ForegroundColor Cyan
Write-Host "   Windows installer - $Repo" -ForegroundColor DarkGray
Write-Host ""

if (-not (Test-Path $Cli)) { throw "app\cli.py not found - run install.ps1 from the Kraken folder." }

$Py = Find-Python
if (-not $Py) {
    if (-not $Yes) {
        $r = Read-Host "  Kraken needs Python 3.12. Install it now? [Y/n]"
        if ($r -match "^[Nn]") { exit 1 }
    }
    Install-Python
    $Py = Find-Python
    if (-not $Py) { throw "Python is still not available. Install it from https://www.python.org/downloads/ (tick 'tcl/tk') and run this again." }
}
Say "using Python: $Py" Green

if ($Uninstall) {
    & $Py $Cli uninstall --yes
    exit $LASTEXITCODE
}

$a = @("install")
if ($Yes)         { $a += "--yes" }
if ($NoAutostart) { $a += "--no-autostart" }
if ($NoClients)   { $a += "--no-clients" }
if ($Only)        { $a += @("--only", $Only) }
& $Py $Cli @a
$rc = $LASTEXITCODE
if ($rc -eq 0 -and $Tools) {
    $venvPy = Join-Path $Repo "kraken\kraken_env\Scripts\python.exe"
    if (-not (Test-Path $venvPy)) { $venvPy = Join-Path $env:LOCALAPPDATA "Kraken\kraken_env\Scripts\python.exe" }
    & $venvPy $Cli tools install --all
}
exit $rc
