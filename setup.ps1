#Requires -Version 5.1
<#
.SYNOPSIS
Creates this kit's Python environment and copies configuration only when absent.
.EXAMPLE
.\setup.ps1 -PythonExecutable 'C:\Python313\python.exe'
#>
[CmdletBinding()]
param(
    [Alias('PythonExecutablePath', 'ExecutablePath')]
    [string]$PythonExecutable
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
    throw 'This setup script requires Windows.'
}
$kitRoot = $PSScriptRoot
$venvRoot = Join-Path $kitRoot '.venv'
$venvPython = Join-Path $venvRoot 'Scripts\python.exe'
$requirementsPath = Join-Path $kitRoot 'requirements.txt'
$configPath = Join-Path $kitRoot 'config.json'
$examplePath = Join-Path $kitRoot 'config.example.json'
$checkCode = "import sys; print(sys.executable); sys.exit(0 if sys.version_info >= (3, 11) and sys.platform == 'win32' else 1)"
try {
    if (-not (Test-Path -LiteralPath $requirementsPath -PathType Leaf)) {
        throw 'requirements.txt is missing. Extract the complete kit.'
    }
    if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
        if (-not (Test-Path -LiteralPath $examplePath -PathType Leaf)) {
            throw 'config.example.json is missing. Extract the complete kit.'
        }
        # No -Force: preserve an existing configuration, including a concurrent edit.
        Copy-Item -LiteralPath $examplePath -Destination $configPath -ErrorAction Stop
        Write-Host 'Created config.json from the example. Edit its nonsecret settings next.'
    } else {
        Write-Host 'Keeping existing config.json.'
    }

    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        $candidate = $null
        if ($PythonExecutable) {
            $candidate = (Resolve-Path -LiteralPath $PythonExecutable -ErrorAction Stop).Path
            $candidateOutput = @(& $candidate -c $checkCode 2>$null)
            if ($LASTEXITCODE -ne 0) {
                throw 'The supplied Python must be a working Windows Python 3.11 or newer.'
            }
        } else {
            $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
            if ($launcher) {
                $candidateOutput = @(& $launcher.Source -3 -c $checkCode 2>$null)
                if ($LASTEXITCODE -eq 0 -and $candidateOutput.Count -gt 0) {
                    $candidate = [string]$candidateOutput[-1]
                }
            }
            if (-not $candidate) {
                $pythonCommand = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue
                if ($pythonCommand) {
                    $candidateOutput = @(& $pythonCommand.Source -c $checkCode 2>$null)
                    if ($LASTEXITCODE -eq 0 -and $candidateOutput.Count -gt 0) {
                        $candidate = [string]$candidateOutput[-1]
                    }
                }
            }
            if (-not $candidate -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
                throw 'Install Windows Python 3.11+ or provide -PythonExecutable with the full python.exe path.'
            }
        }
        & $candidate -m venv $venvRoot
        if ($LASTEXITCODE -ne 0) { throw 'Python could not create .venv.' }
    }

    & $venvPython -c $checkCode | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'The existing .venv is not Windows Python 3.11+. Rename it and rerun setup with a suitable Python.'
    }
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw 'pip setup failed. Check network access and Python installation.' }
    & $venvPython -m pip install -r $requirementsPath
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Review the pip output above.' }
    Write-Host 'Python environment ready. No database connection or scheduled task was created.'
    Write-Host 'Next: edit config.json, run configure-secrets.ps1, then run-daily.ps1 -CheckOnly.'
} catch {
    Write-Error -Message ('Setup failed. ' + $_.Exception.Message) -ErrorAction Continue
    exit 1
}
exit 0
