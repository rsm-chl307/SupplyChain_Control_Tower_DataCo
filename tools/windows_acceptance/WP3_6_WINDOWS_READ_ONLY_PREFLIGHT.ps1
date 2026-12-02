param(
    [string]$RunnerRoot = 'C:\SupplyChainCopilot\runner',
    [string]$ContainerName = 'codex-sandbox-lab-005',
    [string]$RepositoryPath = '/workspace/SupplyChain_Control_Tower_DataCo'
)
$ErrorActionPreference = 'Stop'

# WP3.6 inventory only: no credential, key, SQLite or Task mutation.
try {
    if ($PSVersionTable.PSVersion.Major -ne 5) {
        throw 'Windows PowerShell 5.1 is required for this native inventory.'
    }
    $package = Join-Path $RunnerRoot 'tools\windows_api_runner'
    $manifestPath = Join-Path $package 'source-manifest.json'
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
        throw 'Installed Runner manifest is missing.'
    }
    $manifest = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
    if ($manifest.schema_version -ne 1 -or @($manifest.files).Count -lt 25) {
        throw 'Installed Runner manifest is incomplete.'
    }
    $mismatches = 0
    foreach ($entry in @($manifest.files)) {
        $relative = [string]$entry.path
        if ($relative -match '(^/|(^|/)\.\.(\/|$)|\\|:)' -or
            $entry.sha256 -notmatch '^[0-9a-f]{64}$') {
            throw 'Unsafe manifest entry.'
        }
        if ($relative -eq 'README.md') { continue } # Existing Count documentation may differ.
        $installed = Join-Path $package ($relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $installed -PathType Leaf) -or
            (Get-FileHash -Algorithm SHA256 -LiteralPath $installed).Hash.ToLowerInvariant() -ne $entry.sha256) {
            $mismatches += 1
        }
    }
    Write-Output "INSTALLED_MANIFEST_ENTRIES=$(@($manifest.files).Count)"
    Write-Output "INSTALLED_HASH_MISMATCHES=$mismatches"
    if ($mismatches -ne 0) { throw 'Installed Runner differs from approved manifest.' }

    $task = Get-ScheduledTask -TaskName 'SupplyChainCopilotLocalRunner' -ErrorAction Stop
    $info = Get-ScheduledTaskInfo -TaskName 'SupplyChainCopilotLocalRunner' -ErrorAction Stop
    Write-Output "COUNT_WORKER_TASK_STATE=$($task.State)"
    Write-Output "COUNT_WORKER_LAST_RESULT=$($info.LastTaskResult)"
    Write-Output "COUNT_WORKER_TASK_ENABLED=$($task.Settings.Enabled)"
    $policyPath = Join-Path $env:LOCALAPPDATA 'SupplyChainCopilot\auto_run_policy.json'
    if (Test-Path -LiteralPath $policyPath) {
        $policy = Get-Content -Raw -LiteralPath $policyPath | ConvertFrom-Json
        if ($policy.enabled -ne $false) { throw 'Auto-Run is not disabled.' }
        Write-Output 'AUTO_RUN=DISABLED'
    } else {
        Write-Output 'AUTO_RUN=ABSENT_DENY_BY_DEFAULT'
    }
    $statePath = Join-Path $env:LOCALAPPDATA 'SupplyChainCopilot\runner_state.sqlite3'
    Write-Output "RUNNER_STATE_PRESENT=$(Test-Path -LiteralPath $statePath -PathType Leaf)"
    $issuerPublic = Join-Path $env:LOCALAPPDATA 'SupplyChainCopilot\p5_issuer_public.bin'
    Write-Output "ISSUER_PUBLIC_PIN_PRESENT=$(Test-Path -LiteralPath $issuerPublic -PathType Leaf)"
    $docker = Get-Command docker.exe -ErrorAction Stop
    $running = (& $docker.Source inspect --format '{{.State.Running}}' $ContainerName | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $running -ne 'true') { throw 'Expected Container is unavailable.' }
    & $docker.Source exec $ContainerName test -d $RepositoryPath
    if ($LASTEXITCODE -ne 0) { throw 'Expected Container repository is unavailable.' }
    Write-Output 'CONTAINER=RUNNING; REPOSITORY=PRESENT'
    $sourceManifest = "$RepositoryPath/tools/windows_api_runner/source-manifest.json"
    $sourceHashLine = (& $docker.Source exec $ContainerName sha256sum $sourceManifest | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $sourceHashLine -notmatch '^([0-9a-f]{64})\s') {
        throw 'Container source manifest hash is unavailable.'
    }
    $installedManifestHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $manifestPath).Hash.ToLowerInvariant()
    $sameVersion = $installedManifestHash -eq $Matches[1]
    Write-Output "SOURCE_INSTALLED_MANIFEST_MATCH=$sameVersion"
    if (-not $sameVersion) { throw 'Generation source and installed Runner versions differ; deployment review required.' }
    Write-Output 'WP3.6 READ-ONLY HOST PREFLIGHT PASS'
    Write-Output 'CREDENTIAL_MANAGER_ACCESS=0; PRIVATE_KEY_ACCESS=0; SQLITE_WRITES=0; API_CALLS=0'
} catch {
    Write-Output 'WP3.6 READ-ONLY HOST PREFLIGHT BLOCKED'
    Write-Output "SAFE_ERROR=$($_.Exception.Message)"
    exit 2
}
