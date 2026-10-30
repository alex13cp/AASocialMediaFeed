#Requires -Version 5.1
<#
.SYNOPSIS
Runs the review-pack generator with current-user DPAPI secrets.
.EXAMPLE
.\run-daily.ps1 -CheckOnly
.EXAMPLE
.\run-daily.ps1 -NoAi -Video
.EXAMPLE
.\run-daily.ps1 -Kind batch
#>
[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$NoAi,
    [switch]$Video,
    [switch]$Refresh,
    # auto follows the weekly calendar; news or batch makes that pack type today.
    [ValidateSet('auto', 'news', 'batch')]
    [string]$Kind = 'auto'
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$kitRoot = $PSScriptRoot
$pythonPath = Join-Path $kitRoot '.venv\Scripts\python.exe'
$enginePath = Join-Path $kitRoot 'daily_pack.py'
$configPath = Join-Path $kitRoot 'config.json'
$secretsPath = Join-Path $kitRoot 'secrets.local.json'
$logRoot = Join-Path $kitRoot 'logs'
$logPath = Join-Path $logRoot ((Get-Date -Format 'yyyy-MM-dd') + '.log')
$exitCode = 1
$failureMessage = 'Runner failed. Verify kit files, configuration and encrypted secrets under the same Windows account.'
$sqlPassword = $null
$apiKey = $null
$process = $null
$startInfo = $null

function Write-RunStatus {
    param([string]$Message)
    $line = [DateTimeOffset]::Now.ToString('o') + ' ' + $Message
    Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
    Write-Host $Message
}
function Unprotect-KitSecret {
    param([string]$Ciphertext)
    $secureValue = ConvertTo-SecureString -String $Ciphertext -ErrorAction Stop
    $buffer = [IntPtr]::Zero
    try {
        $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureValue)
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer)
    } finally {
        if ($buffer -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
        }
        $secureValue.Dispose()
    }
}
try {
    if ([Environment]::OSVersion.Platform -ne 'Win32NT') { throw 'Windows required.' }
    New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
    Write-RunStatus 'INFO: Review-pack run starting.'
    foreach ($requiredFile in @($pythonPath, $enginePath, $configPath, $secretsPath)) {
        if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
            $failureMessage = 'A required kit file is missing. Run setup.ps1, edit config.json, and run configure-secrets.ps1.'
            throw 'Missing kit file.'
        }
    }
    $failureMessage = 'Could not read secrets.local.json. Run configure-secrets.ps1 again under the intended Windows account.'
    $secrets = Get-Content -LiteralPath $secretsPath -Raw | ConvertFrom-Json
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    try {
        if (-not $secrets.PSObject.Properties['windows_user_sid'] -or
            $secrets.windows_user_sid -ne $identity.User.Value) {
            $failureMessage = 'Secrets were encrypted by a different Windows account. Run as the same account used by configure-secrets.ps1.'
            throw 'Wrong Windows identity.'
        }
    } finally { $identity.Dispose() }
    if (-not $secrets.PSObject.Properties['sql_password_dpapi'] -or
        [string]::IsNullOrWhiteSpace([string]$secrets.sql_password_dpapi)) {
        $failureMessage = 'No SQL password is configured. Run configure-secrets.ps1.'
        throw 'Missing SQL secret.'
    }
    $failureMessage = 'Could not decrypt the SQL password. Run configure-secrets.ps1 on this computer under the same Windows account.'
    $sqlPassword = Unprotect-KitSecret -Ciphertext $secrets.sql_password_dpapi
    if (-not $NoAi -and -not $CheckOnly -and $Kind -ne 'batch' -and $secrets.PSObject.Properties['openai_api_key_dpapi'] -and
        -not [string]::IsNullOrWhiteSpace([string]$secrets.openai_api_key_dpapi)) {
        $failureMessage = 'Could not decrypt the API key. Run configure-secrets.ps1 again under this Windows account, or use -NoAi.'
        $apiKey = Unprotect-KitSecret -Ciphertext $secrets.openai_api_key_dpapi
    }
    $failureMessage = 'Could not prepare the Python launch. Replace run-daily.ps1 with the corrected version from the setup kit.'
    # Arguments contain paths and fixed switches only; secrets are child-process env vars.
    $engineArguments = '"' + $enginePath + '" --mode live'
    if ($CheckOnly) { $engineArguments += ' --check-only' }
    if ($NoAi) { $engineArguments += ' --no-ai' }
    if ($Video) { $engineArguments += ' --video' }
    if ($Refresh) { $engineArguments += ' --refresh' }
    if ($Kind -ne 'auto') { $engineArguments += ' --kind ' + $Kind }
    $startInfo = New-Object Diagnostics.ProcessStartInfo
    $startInfo.FileName = $pythonPath
    $startInfo.Arguments = $engineArguments
    $startInfo.WorkingDirectory = $kitRoot
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.EnvironmentVariables['ADHIGAM_SQL_PASSWORD'] = $sqlPassword
    $startInfo.EnvironmentVariables['PYTHONUTF8'] = '1'
    # Do not accidentally inherit a different key from the parent environment.
    $startInfo.EnvironmentVariables.Remove('OPENAI_API_KEY')
    if ($apiKey -and -not $NoAi) { $startInfo.EnvironmentVariables['OPENAI_API_KEY'] = $apiKey }
    $process = New-Object Diagnostics.Process
    $process.StartInfo = $startInfo
    $failureMessage = 'Could not start the kit Python interpreter. Run setup.ps1 in this folder to repair the virtual environment.'
    if (-not $process.Start()) { throw 'Python did not start.' }
    $failureMessage = 'The Python process could not be monitored. Check access to the kit folder and retry.'
    # Read both pipes concurrently to prevent deadlocks. Never log raw stderr.
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $null = $stderrTask.GetAwaiter().GetResult()
    $exitCode = $process.ExitCode
    foreach ($line in ($stdout -split '\r?\n')) {
        # Only the application's safe status protocol is allowed into wrapper logs.
        if ($line -match '^(OK|INFO|WARN|ERROR):') {
            $safeLine = $line
            foreach ($secretValue in @($sqlPassword, $apiKey)) {
                if ($secretValue) { $safeLine = $safeLine.Replace($secretValue, '[REDACTED]') }
            }
            Write-RunStatus $safeLine
        }
    }
    if ($exitCode -eq 0) {
        Write-RunStatus 'OK: Generator completed. Review the generated pack before publishing.'
    } elseif ($exitCode -eq 2) {
        Write-RunStatus 'INFO: Awaiting reviewed inputs (exit code 2). Follow the WARN message above. For batch promotions, review state/latest-batch-review.json and complete batch-approvals.json, then run again.'
    } else {
        Write-RunStatus ('WARN: Generator failed with exit code ' + $exitCode + '. Review configuration and the safe application status files. Raw stderr was withheld.')
    }
} catch {
    try { Write-RunStatus ('WARN: ' + $failureMessage) } catch {
        Write-Host $failureMessage
    }
    $exitCode = 1
} finally {
    if ($null -ne $startInfo) {
        $startInfo.EnvironmentVariables.Remove('ADHIGAM_SQL_PASSWORD')
        $startInfo.EnvironmentVariables.Remove('OPENAI_API_KEY')
    }
    $sqlPassword = $null
    $apiKey = $null
    if ($null -ne $process) { $process.Dispose() }
}
exit $exitCode
