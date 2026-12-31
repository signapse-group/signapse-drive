# Two independent PowerShell processes. No Docker, APK or Android state required.
. "$PSScriptRoot/emulator-common.ps1"
# Reject unguarded Docker entry points before starting either test process.
$scripts = Get-ChildItem "$repo/tools","$repo/intent" -Recurse -Filter '*.ps1' -ErrorAction SilentlyContinue
foreach ($file in $scripts) {
    if ($file.FullName -eq $PSCommandPath -or $file.Name -eq 'emulator-common.ps1') { continue }
    $source = Get-Content -LiteralPath $file.FullName -Raw
    if ($source -notmatch 'emulator-common\.ps1|\bdocker(?:\.exe)?\s+(exec|cp|compose|restart|stop|start)\b') { continue }
    $errors = $null
    $ast = [Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$null, [ref]$errors)
    if ($errors) { throw $errors }
    $steps = $ast.EndBlock.Statements
    if ($steps[-1].Extent.Text -notmatch '^Invoke-DriveExclusive\s' -or
        ($steps | Select-Object -SkipLast 1 | Where-Object {
            $_.Extent.Text -match 'Get-DriveContainer|Invoke-DriveAdb|Invoke-DriveCompose|\bdocker\s'
        })) { throw "Missing full-run lock in $($file.FullName)" }
}
$job = $null
try {
    try {
        Invoke-DriveExclusive -Owner Audio -WaitSeconds 10 -Task {
            $nested = Invoke-DriveExclusive -Owner 'Audio child' -WaitSeconds 0 -Task { 'nested' }
            if ($nested -ne 'nested') { throw 'Nested lock failed' }
            $script:job = Start-Job -ArgumentList "$PSScriptRoot/emulator-common.ps1" -ScriptBlock {
                param($common)
                . $common
                try {
                    Invoke-DriveExclusive -Owner Intent -WaitSeconds 0 -Task { throw 'Overlapping task' }
                } catch {
                    if ($_.Exception.Message -notlike 'Docker Android busy.*') { throw }
                    'blocked'
                }
                Invoke-DriveExclusive -Owner Intent -WaitSeconds 15 -Task { 'entered' }
            }
            $deadline = [DateTime]::UtcNow.AddSeconds(20)
            # Wait until the other process is actually waiting, not just launched.
            while (!$job.ChildJobs[0].Information.Count -and $job.State -in 'NotStarted','Running' -and
                   [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
            if (!$job.ChildJobs[0].Information.Count -or $job.ChildJobs[0].Output[0] -ne 'blocked') {
                throw 'Second process did not observe lock'
            }
            throw 'Simulated failure while holding lock'
        }
    } catch {
        if ($_.Exception.Message -ne 'Simulated failure while holding lock') { throw }
    }
    if (!(Wait-Job $job -Timeout 20)) { throw 'Waiting process did not acquire released lock' }
    $events = Receive-Job $job
    if (($events -join ',') -ne 'blocked,entered') { throw "Bad event sequence: $events" }
    Write-Host 'Passed: nested call, busy timeout, exception cleanup and cross-process handoff.'
} finally {
    if ($job) { Remove-Job $job -Force }
}
