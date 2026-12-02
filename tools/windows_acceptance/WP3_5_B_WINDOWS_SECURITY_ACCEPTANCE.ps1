param(
    [string]$ContainerName = 'codex-sandbox-lab-005',
    [string]$RepositoryPath = '/workspace/SupplyChain_Control_Tower_DataCo',
    [string]$RunnerRoot = 'C:\SupplyChainCopilot\runner'
)
$ErrorActionPreference = 'Stop'
$stage = $null
$stdout = $null
$stderr = $null
$pythonExitCode = $null
$pythonCompleted = $false

# Host-local Fake verification only. No Credential Manager, Task Scheduler,
# production state, Count Worker, or real transport is invoked.
function Invoke-DockerChecked {
    param([Parameter(Mandatory=$true)][string[]]$DockerArgs)
    $output = & docker.exe @DockerArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Docker test fixture transfer failed.' }
    return $output
}

try {
    if ($PSVersionTable.PSVersion.Major -lt 5) { throw 'Windows PowerShell 5.1 or later is required.' }
    if (-not (Get-Command docker.exe -ErrorAction SilentlyContinue)) { throw 'Docker CLI is unavailable.' }
    if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) { throw 'Python launcher is unavailable.' }
    if (-not (Test-Path -LiteralPath (Join-Path $RunnerRoot 'tools\windows_api_runner\generation_host.py') -PathType Leaf)) {
        throw 'Deployed Generation Host package is unavailable.'
    }
    $version = (& py.exe -3 -c 'import cryptography; print(cryptography.__version__)' 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $version -ne '46.0.7') { throw 'Approved cryptography version is unavailable.' }
    if ((Invoke-DockerChecked @('inspect','--format','{{.State.Running}}',$ContainerName) | Out-String).Trim() -ne 'true') {
        throw 'Existing Container is unavailable.'
    }
    $stage = Join-Path $env:TEMP ('WP35BHostSecurity_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage -ErrorAction Stop | Out-Null
    Write-Output "TEST_EVIDENCE=$stage"
    $tests = @('test_windows_generation_owner.py',
               'test_windows_generation_authorization.py',
               'test_windows_generation_permit.py')
    foreach ($name in $tests) {
        $source = "$RepositoryPath/tests/$name"
        $target = Join-Path $stage $name
        Invoke-DockerChecked @('cp',"${ContainerName}:$source",$target) | Out-Null
        $hashLine = (Invoke-DockerChecked @('exec',$ContainerName,'sha256sum',$source) | Out-String).Trim()
        $expected = ($hashLine -split '\s+')[0].ToLowerInvariant()
        if ($expected -notmatch '^[0-9a-f]{64}$' -or
            (Get-FileHash -Algorithm SHA256 -LiteralPath $target).Hash.ToLowerInvariant() -ne $expected) {
            throw "Test fixture digest mismatch: $name"
        }
    }
    $stdout = Join-Path $stage 'test.stdout.log'
    $stderr = Join-Path $stage 'test.stderr.log'
    $python = (Get-Command py.exe -ErrorAction Stop).Source
    $arguments = "-3 -B -m unittest discover -s `"$stage`" -p test_windows_generation_*.py -q"
    $process = Start-Process -FilePath $python -ArgumentList $arguments `
        -WorkingDirectory $RunnerRoot -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr -Wait -PassThru -NoNewWindow
    $pythonExitCode = $process.ExitCode
    $pythonCompleted = $true
    if ($null -eq $pythonExitCode) { throw 'Python process exit code is unavailable.' }
    Write-Output "PYTHON_EXIT_CODE=$pythonExitCode"
    Write-Output 'PYTHON_STDOUT_BEGIN'
    if (Test-Path -LiteralPath $stdout) { Get-Content -Raw -LiteralPath $stdout | Write-Output }
    Write-Output 'PYTHON_STDOUT_END'
    Write-Output 'PYTHON_STDERR_BEGIN'
    if (Test-Path -LiteralPath $stderr) { Get-Content -Raw -LiteralPath $stderr | Write-Output }
    Write-Output 'PYTHON_STDERR_END'
    if ($pythonExitCode -ne 0) { throw 'Python unittest returned a nonzero exit code.' }
    $testSummary = Get-Content -Raw -LiteralPath $stderr
    $countMatch = [regex]::Match($testSummary, 'Ran\s+([1-9][0-9]*)\s+tests')
    if (-not $countMatch.Success -or [int]$countMatch.Groups[1].Value -lt 13) {
        throw "Host Fake test discovery was incomplete; inspect $stderr"
    }
    Write-Output 'WP3.5-B HOST FAKE SECURITY PASS'
    Write-Output "TEST_COUNT=$($countMatch.Groups[1].Value)"
    Write-Output 'REAL_API_CALLS=0; CREDENTIAL_MANAGER_ACCESS=0; COUNT_WORKER_TASK_CHANGES=0'
} catch {
    if ($pythonCompleted -and $null -ne $pythonExitCode -and $pythonExitCode -ne 0) {
        Write-Output 'WP3.5-B HOST FAKE SECURITY FAIL'
    } else {
        Write-Output 'WP3.5-B HOST FAKE SECURITY BLOCKED'
    }
    if ($null -ne $stage) { Write-Output "TEST_EVIDENCE=$stage" }
    if ($null -ne $pythonExitCode) { Write-Output "PYTHON_EXIT_CODE=$pythonExitCode" }
    Write-Output "SAFE_ERROR=$($_.Exception.Message)"
    exit 1
}
