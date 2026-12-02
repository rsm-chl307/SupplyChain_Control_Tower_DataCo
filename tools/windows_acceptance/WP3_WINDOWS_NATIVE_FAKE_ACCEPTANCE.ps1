param(
    [string]$ContainerName = 'codex-sandbox-lab-005',
    [string]$RepositoryPath = '/workspace/SupplyChain_Control_Tower_DataCo',
    [string]$RunnerRoot = 'C:\SupplyChainCopilot\runner'
)
$ErrorActionPreference = 'Stop'

function Invoke-DockerChecked {
    param([string[]]$DockerArgs)
    $output = & docker.exe @DockerArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Docker preflight or copy failed: $($DockerArgs -join ' ')" }
    return $output
}

if (-not (Get-Command docker.exe -ErrorAction SilentlyContinue)) { throw 'Windows Docker CLI is unavailable.' }
if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) { throw 'Windows Python launcher is unavailable.' }
$pythonVersion = (& py.exe -3 --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -notmatch '^Python 3\.(\d+)') { throw 'Python 3 cannot be verified.' }
if ([int]$Matches[1] -lt 10) { throw 'Python 3.10+ is required.' }
$running = (Invoke-DockerChecked @('inspect','--format','{{.State.Running}}',$ContainerName) | Out-String).Trim()
if ($running -ne 'true') { throw 'Existing Docker Container is not running.' }
Invoke-DockerChecked @('exec',$ContainerName,'test','-d',$RepositoryPath) | Out-Null
Invoke-DockerChecked @('exec',$ContainerName,'test','-d',"$RepositoryPath/tmp/windows_runner_exchange") | Out-Null
$source = "$RepositoryPath/tools/windows_api_runner"
Invoke-DockerChecked @('exec',$ContainerName,'test','-f',"$source/source-manifest.json") | Out-Null
$package = Join-Path $RunnerRoot 'tools\windows_api_runner'
if (-not (Test-Path -LiteralPath $package -PathType Container)) { throw 'Existing Windows Runner package is missing.' }
$policyPath = Join-Path $env:LOCALAPPDATA 'SupplyChainCopilot\auto_run_policy.json'
if (Test-Path -LiteralPath $policyPath) {
    $policy = Get-Content -Raw -LiteralPath $policyPath | ConvertFrom-Json
    if ($policy.enabled -ne $false) { throw 'Auto-Run must remain disabled.' }
}
$task = Get-ScheduledTask -TaskName 'SupplyChainCopilotLocalRunner' -ErrorAction SilentlyContinue
if (-not $task -or $task.State.ToString() -eq 'Disabled' -or $task.Settings.Enabled -ne $true) {
    throw 'Existing Count Worker Task is missing or disabled.'
}
$launcher = Join-Path $package 'worker_task.ps1'
$expectedArgs = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$launcher`" -RunnerRoot `"$RunnerRoot`" -ContainerName $ContainerName -ContainerExchange $RepositoryPath/tmp/windows_runner_exchange"
$taskActions = @($task.Actions)
$expectedWorking = (Resolve-Path -LiteralPath $RunnerRoot).Path
if ($taskActions.Count -ne 1 -or $taskActions[0].Execute -ne 'powershell.exe' -or
    $taskActions[0].Arguments -ne $expectedArgs -or
    $taskActions[0].WorkingDirectory -ne $expectedWorking) {
    throw 'Existing Count Worker Task action does not match the expected installation.'
}
$ownerSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$taskUser = [string]$task.Principal.UserId
try {
    if ($taskUser -match '^S-1-') { $taskSid = $taskUser }
    else {
        $account = New-Object -TypeName System.Security.Principal.NTAccount -ArgumentList $taskUser
        $taskSid = $account.Translate([System.Security.Principal.SecurityIdentifier]).Value
    }
} catch { throw 'Existing Count Worker Task principal cannot be verified.' }
if ($taskSid -ne $ownerSid -or
    @('Interactive','InteractiveToken') -notcontains [string]$task.Principal.LogonType -or
    @('Limited','LeastPrivilege') -notcontains [string]$task.Principal.RunLevel) {
    throw 'Existing Count Worker Task must use the current limited interactive user.'
}
$taskDefinitionBefore = Export-ScheduledTask -TaskName 'SupplyChainCopilotLocalRunner'
Write-Output "COUNT_WORKER_TASK_STATE=$($task.State) (not a Generation Fake prerequisite)"

$stage = Join-Path $env:TEMP ('WP3NativeFakeStage_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage -ErrorAction Stop | Out-Null
$manifestPath = Join-Path $stage 'source-manifest.json'
Invoke-DockerChecked @('cp',"${ContainerName}:${source}/source-manifest.json",$manifestPath) | Out-Null
$sourceManifestHash = (Invoke-DockerChecked @('exec',$ContainerName,'sha256sum',"$source/source-manifest.json") | Out-String).Trim().Split(' ')[0].ToLowerInvariant()
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $manifestPath).Hash.ToLowerInvariant() -ne $sourceManifestHash) {
    throw 'Source manifest transfer hash mismatch.'
}
$manifest = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
if ($manifest.schema_version -ne 1 -or @($manifest.files).Count -lt 24) { throw 'Generation manifest is incomplete.' }
$generationFiles = @('generation_owner.py','generation_authorization.py','generation_permit.py',
    'generation_host.py','generation_key_setup.py','requirements-generation.txt',
    'deploy_generation.ps1')
$needsDeployment = $false
foreach ($entry in @($manifest.files)) {
    $relative = [string]$entry.path
    if ($relative -match '(^/|\.\.|\\|:)' -or $entry.sha256 -notmatch '^[0-9a-f]{64}$') {
        throw 'Unsafe or invalid manifest entry.'
    }
    $installed = Join-Path $package ($relative -replace '/', '\')
    if (Test-Path -LiteralPath $installed -PathType Leaf) {
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installed).Hash.ToLowerInvariant()
        if ($hash -ne $entry.sha256) {
            if ($relative -ne 'README.md') {
                throw "Installed Runner file differs from Container source; refusing overwrite: $relative"
            }
            Write-Output 'Existing Count Runner README differs; preserving installed documentation.'
        }
    } else {
        if ($generationFiles -notcontains $relative) {
            throw "Installed count Runner file missing; refusing deployment: $relative"
        }
        $needsDeployment = $true
    }
}

$installedVersion = ''
try {
    $installedVersion = (& py.exe -3 -c 'import cryptography; print(cryptography.__version__)' 2>$null | Out-String).Trim()
} catch { $installedVersion = '' }
if ($LASTEXITCODE -ne 0 -or $installedVersion -ne '46.0.7') {
    & py.exe -3 -m pip install --user 'cryptography==46.0.7'
    if ($LASTEXITCODE -ne 0) { throw 'Approved Generation dependency installation failed.' }
}
$verifiedVersion = (& py.exe -3 -c 'import cryptography; print(cryptography.__version__)' | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $verifiedVersion -ne '46.0.7') { throw 'Generation dependency version is not 46.0.7.' }

if ($needsDeployment) {
    $deployer = Join-Path $stage 'deploy_generation.ps1'
    Invoke-DockerChecked @('cp',"${ContainerName}:${source}/deploy_generation.ps1",$deployer) | Out-Null
    $deployHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $deployer).Hash.ToLowerInvariant()
    $generationDeployerEntry = @($manifest.files | Where-Object { $_.path -eq 'deploy_generation.ps1' })
    if ($generationDeployerEntry.Count -ne 1 -or $deployHash -ne $generationDeployerEntry[0].sha256) {
        throw 'Generation deployer digest mismatch.'
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $deployer `
        -ContainerName $ContainerName -RepositoryPath $RepositoryPath -RunnerRoot $RunnerRoot
    if ($LASTEXITCODE -ne 0) { throw 'Generation deployment failed; inspect preserved staging/rollback evidence.' }
}
foreach ($entry in @($manifest.files)) {
    if ($entry.path -eq 'README.md') { continue } # Existing Count Runner documentation is preserved.
    $installed = Join-Path $package (([string]$entry.path) -replace '/', '\')
    if (-not (Test-Path -LiteralPath $installed -PathType Leaf) -or
        (Get-FileHash -Algorithm SHA256 -LiteralPath $installed).Hash.ToLowerInvariant() -ne $entry.sha256) {
        throw "Deployed Runner manifest mismatch: $($entry.path)"
    }
}
Push-Location $RunnerRoot
try {
    & py.exe -3 -m tools.windows_api_runner.generation_host --help | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Windows Generation CLI import/help failed.' }
} finally { Pop-Location }
$task = Get-ScheduledTask -TaskName 'SupplyChainCopilotLocalRunner' -ErrorAction Stop
if ($task.State.ToString() -eq 'Disabled' -or $task.Settings.Enabled -ne $true -or
    (Export-ScheduledTask -TaskName 'SupplyChainCopilotLocalRunner') -ne $taskDefinitionBefore) {
    throw 'Existing Count Worker Task definition changed or became disabled.'
}
if (Test-Path -LiteralPath $policyPath) {
    $policy = Get-Content -Raw -LiteralPath $policyPath | ConvertFrom-Json
    if ($policy.enabled -ne $false) { throw 'Auto-Run unexpectedly enabled.' }
}

$hostHarness = Join-Path $stage 'WP3_WINDOWS_NATIVE_FAKE_HOST.py'
$fakeFixture = Join-Path $stage 'test_windows_api_runner.py'
Invoke-DockerChecked @('cp',"${ContainerName}:${RepositoryPath}/tools/windows_acceptance/WP3_WINDOWS_NATIVE_FAKE_HOST.py",$hostHarness) | Out-Null
Invoke-DockerChecked @('cp',"${ContainerName}:${RepositoryPath}/tests/test_windows_api_runner.py",$fakeFixture) | Out-Null
& py.exe -3 $hostHarness --runner-root $RunnerRoot --fake-fixture $fakeFixture
if ($LASTEXITCODE -ne 0) { throw "Native Fake acceptance failed; test artifacts preserved under $stage and LOCALAPPDATA." }
Write-Output "DEPLOYMENT_MANIFEST_MATCH=$(@($manifest.files).Count)"
Write-Output 'GENERATION_DEPENDENCY=cryptography==46.0.7'
Write-Output 'AUTO_RUN=DISABLED'
Write-Output 'REAL_API_REQUESTS=0'
Write-Output 'CREDENTIAL_MANAGER_ACCESS=0'
Write-Output "TEST_STAGE=$stage"
