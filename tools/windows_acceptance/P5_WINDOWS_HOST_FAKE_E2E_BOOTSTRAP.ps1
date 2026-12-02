param(
    [string]$ContainerName = 'codex-sandbox-lab-005',
    [string]$RepositoryPath = '/workspace/SupplyChain_Control_Tower_DataCo',
    [string]$ContainerExchange = '/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange',
    [string]$RunnerRoot = 'C:\SupplyChainCopilot\runner',
    [string]$HostExchange = 'C:\SupplyChainCopilot\api_exchange'
)
$ErrorActionPreference = 'Stop'

function Invoke-DockerChecked {
    param([Parameter(Mandatory = $true)][string[]]$DockerArgs)
    $result = & docker.exe @DockerArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed: docker $($DockerArgs -join ' ')`n$result" }
    return $result
}

function Wait-TaskState {
    param([string]$Name, [string]$State, [int]$Seconds = 30)
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        $task = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
        if ($task -and $task.State.ToString() -eq $State) { return $task }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    throw "Task $Name did not reach state $State."
}

function Assert-TaskPrincipal {
    param($Task)
    $expectedSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $actualUser = [string]$Task.Principal.UserId
    try {
        $actualSid = if ($actualUser -match '^S-1-') { $actualUser } else {
            (New-Object -TypeName System.Security.Principal.NTAccount -ArgumentList $actualUser).Translate([System.Security.Principal.SecurityIdentifier]).Value
        }
    } catch { throw 'Runner Task Principal user cannot be verified.' }
    if ($actualSid -ne $expectedSid -or
        @('Limited','LeastPrivilege') -notcontains ([string]$Task.Principal.RunLevel) -or
        @('Interactive','InteractiveToken') -notcontains ([string]$Task.Principal.LogonType)) {
        throw 'Runner Task Principal is not the current limited interactive user.'
    }
}

if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) {
    throw 'Python launcher py.exe is unavailable.'
}
if (-not (Get-Command docker.exe -ErrorAction SilentlyContinue)) {
    throw 'Windows Docker CLI is unavailable.'
}
$pythonVersion = (& py.exe -3 --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -notmatch '^Python 3\.(\d+)') {
    throw "Python 3 could not be verified: $pythonVersion"
}
if ([int]$Matches[1] -lt 10) { throw "Python 3.10+ is required; found $pythonVersion" }
$running = (Invoke-DockerChecked @('inspect','--format','{{.State.Running}}',$ContainerName) | Out-String).Trim()
if ($running -ne 'true') { throw "Container $ContainerName is not running." }
Invoke-DockerChecked @('exec',$ContainerName,'test','-d',$RepositoryPath) | Out-Null
Invoke-DockerChecked @('exec',$ContainerName,'test','-d',$ContainerExchange) | Out-Null

$taskName = 'SupplyChainCopilotLocalRunner'
$launcher = Join-Path $RunnerRoot 'tools\windows_api_runner\worker_task.ps1'
$expectedArguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$launcher`" -RunnerRoot `"$RunnerRoot`" -ContainerName $ContainerName -ContainerExchange $ContainerExchange"
$existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if (-not $existingTask) { throw 'The already deployed Worker Task is missing.' }
if ($existingTask) {
    $action = @($existingTask.Actions)[0]
    if ($action.Execute -ne 'powershell.exe' -or $action.Arguments -ne $expectedArguments -or
        $action.WorkingDirectory -ne $RunnerRoot) {
        throw 'Existing Runner Task Scheduler action differs from the expected Worker. Nothing was overwritten.'
    }
    Assert-TaskPrincipal $existingTask
}

$stateRoot = Join-Path $env:LOCALAPPDATA 'SupplyChainCopilot'
$policyPath = Join-Path $stateRoot 'auto_run_policy.json'
if (Test-Path $policyPath) {
    try { $existingPolicy = Get-Content -Raw $policyPath | ConvertFrom-Json }
    catch { throw 'Existing Auto-Run policy is unreadable; it was not changed.' }
    if ($existingPolicy.enabled -ne $false) {
        throw 'Auto-Run policy is not disabled. This acceptance script will not change it.'
    }
}

$id = [guid]::NewGuid().ToString('N')
$stage = Join-Path $env:TEMP "P5RunnerStage_$id"
$fakeHostExchange = Join-Path $HostExchange "fake_acceptance_$id"
$fakeContainerExchange = "$ContainerExchange/native_fake_acceptance_$id"
$fakeDir = Join-Path $stage 'fake'
New-Item -ItemType Directory -Force -Path $stage, $fakeDir | Out-Null

$deployFiles = @(
    'tools/windows_api_runner/__init__.py',
    'tools/windows_api_runner/api_runner.py',
    'tools/windows_api_runner/auto_run_policy.py',
    'tools/windows_api_runner/auto_run_policy.template.json',
    'tools/windows_api_runner/backup_runner_state.py',
    'tools/windows_api_runner/worker.py',
    'tools/windows_api_runner/worker_task.ps1',
    'tools/windows_api_runner/request-package.schema.json',
    'tools/windows_api_runner/response-package.schema.json',
    'tools/windows_api_runner/README.md',
    'tools/windows_api_runner/bootstrap_worker.ps1',
    'tools/windows_api_runner/start_worker.ps1',
    'tools/windows_api_runner/stop_worker.ps1',
    'tools/windows_api_runner/status_worker.ps1',
    'tools/windows_api_runner/enable_auto_run.ps1',
    'tools/windows_api_runner/disable_auto_run.ps1',
    'tools/windows_api_runner/store_credential.py',
    'tools/windows_api_runner/verify_credential.py'
)
$stagedEntries = @()
foreach ($relative in $deployFiles) {
    $stagePath = Join-Path $stage ($relative -replace '/', '\')
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $stagePath) | Out-Null
    Invoke-DockerChecked @('cp',"${ContainerName}:${RepositoryPath}/$relative",$stagePath) | Out-Null
    if (-not (Test-Path -LiteralPath $stagePath -PathType Leaf)) {
        throw "Container source file is missing: $relative"
    }
    $targetPath = Join-Path $RunnerRoot ($relative -replace '/', '\')
    $sourceHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $stagePath).Hash.ToLowerInvariant()
    if (Test-Path -LiteralPath $targetPath -PathType Leaf) {
        $targetHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $targetPath).Hash.ToLowerInvariant()
        if ($targetHash -ne $sourceHash) {
            throw "Existing Windows file differs from Container source; refusing overwrite: $targetPath"
        }
        $copyNeeded = $false
    } elseif (Test-Path -LiteralPath $targetPath) {
        throw "Windows deployment target is not a regular file: $targetPath"
    } else {
        $targetHash = $null
        throw "Installed Runner file is missing; Fake E2E will not deploy it: $targetPath"
    }
    $stagedEntries += [pscustomobject]@{
        RelativePath = $relative; StagePath = $stagePath; TargetPath = $targetPath
        SourceSHA256 = $sourceHash; ExistingSHA256 = $targetHash; CopyNeeded = $copyNeeded
    }
}

# Compare the existing Runner; this Fake test never deploys files.
foreach ($entry in $stagedEntries) {
    $installedHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $entry.TargetPath).Hash.ToLowerInvariant()
    if ($installedHash -ne $entry.SourceSHA256) { throw "Installed SHA-256 mismatch: $($entry.RelativePath)" }
    Write-Output "VERIFIED $($entry.RelativePath) sha256=$installedHash"
}

$fakeWorkerPath = Join-Path $fakeDir 'P5_WINDOWS_HOST_FAKE_WORKER_E2E.py'
$fakeFixturePath = Join-Path $fakeDir 'test_windows_api_runner.py'
Invoke-DockerChecked @('cp',"${ContainerName}:${RepositoryPath}/tools/windows_acceptance/P5_WINDOWS_HOST_FAKE_WORKER_E2E.py",$fakeWorkerPath) | Out-Null
Invoke-DockerChecked @('cp',"${ContainerName}:${RepositoryPath}/tests/test_windows_api_runner.py",$fakeFixturePath) | Out-Null
if (-not (Test-Path $fakeWorkerPath) -or -not (Test-Path $fakeFixturePath)) {
    throw 'Fake E2E support files could not be staged.'
}

Push-Location $RunnerRoot
try {
    & py.exe -3 -c 'import tools.windows_api_runner.api_runner, tools.windows_api_runner.auto_run_policy, tools.windows_api_runner.worker'
    if ($LASTEXITCODE -ne 0) { throw 'Deployed Windows Runner import failed.' }
    & py.exe -3 -m tools.windows_api_runner.worker --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Windows Worker CLI help failed.' }
} finally { Pop-Location }

$task = Get-ScheduledTask -TaskName $taskName -ErrorAction Stop
$action = @($task.Actions)[0]
if ($action.Execute -ne 'powershell.exe' -or $action.Arguments -ne $expectedArguments -or
    $action.WorkingDirectory -ne $RunnerRoot) {
    throw 'Installed Task Scheduler action does not match the deployed Worker.'
}
Assert-TaskPrincipal $task
if ($task.State.ToString() -ne 'Running') { throw 'Existing Worker Task is not Running.' }
$statusOutput = & (Join-Path $RunnerRoot 'tools\windows_api_runner\status_worker.ps1') 2>&1 | Out-String
if ($statusOutput -notmatch 'Auto-run enabled: False') { throw 'Worker status did not confirm Auto-Run disabled.' }
Write-Output $statusOutput

$fakeStdout = Join-Path $fakeDir 'worker.stdout.txt'
$fakeStderr = Join-Path $fakeDir 'worker.stderr.txt'
$fakeArgs = @(
    '-3', "`"$fakeWorkerPath`"", '--runner-root', "`"$RunnerRoot`"",
    '--container', $ContainerName, '--container-exchange', $fakeContainerExchange,
    '--host-exchange', "`"$fakeHostExchange`"", '--fake-fixture', "`"$fakeFixturePath`"",
    '--expected-case', 'EV-02', '--timeout-seconds', '360'
) -join ' '
$fakeProcess = Start-Process -FilePath 'py.exe' -ArgumentList $fakeArgs `
    -WorkingDirectory $RunnerRoot -RedirectStandardOutput $fakeStdout `
    -RedirectStandardError $fakeStderr -PassThru
try {
    $p5Output = & docker.exe exec -w $RepositoryPath -e "P5_WINDOWS_RUNNER_EXCHANGE_PATH=$fakeContainerExchange" `
        $ContainerName python -m src.ai_copilot.local_token_count_e2e `
        --case EV-02 --wait-timeout-seconds 360 2>&1
    $p5Exit = $LASTEXITCODE
    $p5Output | ForEach-Object { Write-Output $_ }
    if ($p5Exit -ne 0 -or (($p5Output | Out-String) -notmatch 'Evidence gate: PASS')) {
        throw 'Container P5 Fake E2E did not complete Collect and Evidence Gate.'
    }
    if (-not $fakeProcess.WaitForExit(30000)) {
        Stop-Process -Id $fakeProcess.Id -Force
        throw 'Fake Windows Worker did not finish within its post-response bound.'
    }
    if ($fakeProcess.ExitCode -ne 0) {
        throw "Fake Windows Worker exited code=$($fakeProcess.ExitCode); inspect preserved stderr=$fakeStderr and stdout=$fakeStdout"
    }
    $fakeSummary = Get-Content -Raw $fakeStdout | ConvertFrom-Json
    if ($fakeSummary.result -ne 'FAKE_WINDOWS_WORKER_PASS' -or
        $fakeSummary.fake_transport_calls -ne 1 -or
        $fakeSummary.duplicate_poll_and_restart_redispatched -ne $false) {
        throw 'Fake Worker acceptance assertions did not pass.'
    }
    if (Test-Path $policyPath) {
        if ((Get-Content -Raw $policyPath | ConvertFrom-Json).enabled -ne $false) {
            throw 'Auto-Run policy changed during Fake E2E.'
        }
    }
    Write-Output ('FAKE_E2E=' + ($fakeSummary | ConvertTo-Json -Compress))
    Write-Output "FAKE_CONTAINER_EXCHANGE=$fakeContainerExchange"
    Write-Output "FAKE_HOST_EXCHANGE=$fakeHostExchange"
    Write-Output 'REAL_API_REQUESTS=0'
    Write-Output 'CREDENTIAL_MANAGER_ACCESS=0'
    Write-Output 'AUTO_RUN_ENABLED=False'
    Write-Output 'P5_COLLECT=PASS'
    Write-Output 'P5_EVIDENCE_GATE=PASS'
} finally {
    if ($fakeProcess -and -not $fakeProcess.HasExited) { Stop-Process -Id $fakeProcess.Id -Force }
}

Write-Output 'Fake E2E completed. The installed Worker Task was not changed and Auto-Run remains disabled.'
