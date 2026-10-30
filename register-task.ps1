#Requires -Version 5.1
<#
.SYNOPSIS
Registers the current user's daily review-pack task; does not start it immediately.
.DESCRIPTION
Supports signed-in execution only. Keep this Windows account signed in (locking is
fine) and the machine available. DPAPI secrets must belong to this same account.
For signed-out server execution, use Task Scheduler's password logon under this
same identity, as described in the setup guide.
.EXAMPLE
.\register-task.ps1 -At '06:30'
.EXAMPLE
.\register-task.ps1 -At '06:30' -Replace -NoAi
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidatePattern('^(?:[01]\d|2[0-3]):[0-5]\d$')]
    [string]$At = '06:30',
    [switch]$Replace,
    [switch]$NoAi,
    [switch]$Video
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$taskName = 'Adhigam Daily Review Pack'
$taskPath = '\'
$runScript = Join-Path $PSScriptRoot 'run-daily.ps1'
if ([Environment]::OSVersion.Platform -ne 'Win32NT') { throw 'Windows is required.' }
Import-Module ScheduledTasks -ErrorAction Stop
$localZone = Get-TimeZone
if ($localZone.Id -ne 'India Standard Time') {
    throw ('This script interprets -At as IST and requires the Windows time zone India Standard Time. The machine currently uses ' + $localZone.Id + '. No change was made. Use the setup guide to map 06:30 IST to this host time zone and configure the trigger manually, accounting for daylight saving where relevant.')
}
foreach ($requiredFile in @($runScript, (Join-Path $PSScriptRoot '.venv\Scripts\python.exe'),
        (Join-Path $PSScriptRoot 'config.json'), (Join-Path $PSScriptRoot 'secrets.local.json'))) {
    if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
        throw 'Complete setup, configuration and secret entry before registering the task.'
    }
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
try {
    $secrets = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'secrets.local.json') -Raw | ConvertFrom-Json
    if (-not $secrets.PSObject.Properties['windows_user_sid'] -or
        $secrets.windows_user_sid -ne $identity.User.Value) {
        throw 'Run registration as the same Windows user who configured the encrypted secrets.'
    }
    $existing = Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath -ErrorAction SilentlyContinue
    if ($existing -and -not $Replace) {
        throw 'This task already exists. Inspect it first, then use -Replace only if you intend to update it.'
    }
    $powerShellPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    # ExecutionPolicy Bypass applies only to this launched process, not the machine.
    $taskArguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $runScript + '"'
    if ($NoAi) { $taskArguments += ' -NoAi' }
    if ($Video) { $taskArguments += ' -Video' }
    $action = New-ScheduledTaskAction -Execute $powerShellPath -Argument $taskArguments -WorkingDirectory $PSScriptRoot
    $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
    $atTime = [DateTime]::ParseExact($At, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
    $trigger = New-ScheduledTaskTrigger -Daily -At $atTime
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
    $description = 'Prepare Adhigam Avenue drafts for manual review/publication. Runs only while the configuring Windows user is signed in. Credentials use that user''s Windows DPAPI.'
    if ($PSCmdlet.ShouldProcess($taskName, ('Register daily task at ' + $At + ' IST for ' + $identity.Name))) {
        $registration = @{
            TaskName = $taskName
            TaskPath = $taskPath
            Action = $action
            Principal = $principal
            Trigger = $trigger
            Settings = $settings
            Description = $description
            ErrorAction = 'Stop'
        }
        if ($Replace) { $registration['Force'] = $true }
        Register-ScheduledTask @registration | Out-Null
        Write-Host ('Registered ' + $taskName + ' for ' + $At + ' IST. It was not started now.')
        Write-Host 'This version requires the same Windows account to be signed in; a locked session is fine.'
    }
} finally { $identity.Dispose() }
