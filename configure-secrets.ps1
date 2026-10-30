#Requires -Version 5.1
<#
.SYNOPSIS
Stores SQL password and an optional OpenAI key using current-user Windows DPAPI.
.DESCRIPTION
Run as the same Windows user on the same machine that will run the scheduled task.
Blank input preserves an existing value. No plaintext secrets are written or printed.
#>
[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
    throw 'Windows DPAPI secrets require Windows.'
}
$secretsPath = Join-Path $PSScriptRoot 'secrets.local.json'
$tempPath = Join-Path $PSScriptRoot ('secrets.' + [guid]::NewGuid().ToString('N') + '.tmp')
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$secretData = [ordered]@{
    version = 1
    windows_user_sid = $identity.User.Value
    windows_user_name = $identity.Name
    sql_password_dpapi = ''
    openai_api_key_dpapi = ''
}
$sqlSecret = $null
$apiSecret = $null
$failureMessage = 'Could not save encrypted secrets. Check folder access and use the intended Windows account.'
try {
    if (Test-Path -LiteralPath $secretsPath -PathType Leaf) {
        $stored = Get-Content -LiteralPath $secretsPath -Raw | ConvertFrom-Json
        if (-not $stored.PSObject.Properties['windows_user_sid'] -or
            $stored.windows_user_sid -ne $identity.User.Value) {
            $failureMessage = 'Existing secrets belong to another Windows account. Sign in as that account, or back up and remove the secrets file before configuring a different account.'
            throw 'Wrong secret owner.'
        }
        foreach ($key in @('sql_password_dpapi', 'openai_api_key_dpapi')) {
            if ($stored.PSObject.Properties[$key]) { $secretData[$key] = [string]$stored.$key }
        }
    }
    Write-Host ('Secrets will be encrypted for ' + $identity.Name + ' on this Windows machine.')
    Write-Host 'Run the scheduled task as this same account. Blank input keeps an existing value.'
    $sqlSecret = Read-Host 'SQL Server password (required on first setup)' -AsSecureString
    if ($sqlSecret.Length -gt 0) {
        $secretData.sql_password_dpapi = ConvertFrom-SecureString -SecureString $sqlSecret
    }
    if ([string]::IsNullOrWhiteSpace([string]$secretData.sql_password_dpapi)) {
        $failureMessage = 'A SQL password is required on first setup. Nothing was saved.'
        throw 'SQL password absent.'
    }
    $apiSecret = Read-Host 'OpenAI API key (optional; blank keeps the existing key)' -AsSecureString
    if ($apiSecret.Length -gt 0) {
        $secretData.openai_api_key_dpapi = ConvertFrom-SecureString -SecureString $apiSecret
    }
    $secretData['updated_at'] = [DateTimeOffset]::Now.ToString('o')
    $json = $secretData | ConvertTo-Json -Depth 4
    [IO.File]::WriteAllText($tempPath, $json, (New-Object Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $tempPath -Destination $secretsPath -Force
    Write-Host 'Encrypted secrets saved. No connection was attempted and no task was registered.'
} catch {
    Write-Error -Message $failureMessage -ErrorAction Continue
    exit 1
} finally {
    if ($null -ne $sqlSecret) { $sqlSecret.Dispose() }
    if ($null -ne $apiSecret) { $apiSecret.Dispose() }
    if (Test-Path -LiteralPath $tempPath -PathType Leaf) {
        Remove-Item -LiteralPath $tempPath -Force -ErrorAction SilentlyContinue
    }
    $identity.Dispose()
}
exit 0
