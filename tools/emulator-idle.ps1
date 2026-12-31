param([Parameter(Mandatory)][string]$Output,
      [ValidateRange(1,10)][int]$Windows=5, [ValidateRange(5,300)][int]$Seconds=60)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1 foreground idle' -Task {
    if (Test-Path -LiteralPath $Output) { throw 'Choose a fresh file for the idle test.' }
    $container = Get-DriveContainer
    $build = Get-DriveBuild
    Invoke-DriveAdb shell "run-as $pkg sh -c 'test ! -f files/batch'" | Out-Null
    Start-DriveActivity
    $processId = "$(Invoke-DriveAdb shell pidof $pkg)".Trim()
    $hz = [int](Invoke-DriveAdb shell getconf CLK_TCK)
    if ($processId -notmatch '^\d+$' -or $hz -le 0) { throw 'Cannot identify process or clock frequency.' }

    function Get-DriveStatTicks([string]$Line) {
        # stat fields 14 and 15. The task name in parentheses may contain spaces.
        if ($Line -notmatch '^\d+ \(.*\) (.+)$') { throw 'Invalid proc stat line.' }
        $fields = $Matches[1] -split '\s+'
        return [long]$fields[11] + [long]$fields[12]
    }
    function Get-DriveIdleSample {
        if ("$(Invoke-DriveAdb shell pidof $pkg)".Trim() -ne $processId) { throw 'Lab process changed.' }
        if (!(Invoke-DriveAdb shell dumpsys activity activities | Select-String "mResumedActivity.*$pkg/|topResumedActivity.*$pkg/")) {
            throw 'Lab is no longer in the foreground.'
        }
        $stats = @(Invoke-DriveAdb shell "cat /proc/uptime && run-as $pkg sh -c 'cat /proc/$processId/stat
            grep -h `" (RenderThread) `" /proc/$processId/task/*/stat'")
        if ($stats.Count -ne 3 -or $stats[2] -notmatch '^(\d+) \(RenderThread\)') {
            throw 'Cannot identify one RenderThread.'
        }
        $renderId = $Matches[1]
        $frames = "$(Invoke-DriveAdb shell "dumpsys gfxinfo $pkg | grep 'Total frames rendered:'")"
        if ($frames -notmatch 'Total frames rendered:\s*(\d+)') { throw 'No gfxinfo counter.' }
        $count = [long]$Matches[1]
        $memory = "$(Invoke-DriveAdb shell "dumpsys meminfo $pkg | grep 'TOTAL PSS:'")"
        if ($memory -notmatch 'TOTAL PSS:\s*(\d+)') { throw 'No PSS reading.' }
        $pss = [long]$Matches[1]
        [pscustomobject]@{
            at=[double]::Parse(($stats[0] -split ' ')[0], [Globalization.CultureInfo]::InvariantCulture)
            cpu=Get-DriveStatTicks $stats[1]; render=Get-DriveStatTicks $stats[2]
            frames=$count; renderId=$renderId; pssKiB=$pss
        }
    }
    # No taps, no recording and no resetting gfxinfo or CPU counters.
    Start-Sleep -Seconds 5
    $previous = Get-DriveIdleSample
    foreach ($i in 1..$Windows) {
        Start-Sleep -Seconds $Seconds
        $current = Get-DriveIdleSample
        $elapsed = $current.at - $previous.at
        if ($elapsed -lt ($Seconds - 0.1) -or $current.renderId -ne $previous.renderId -or
            $current.frames -lt $previous.frames -or $current.cpu -lt $previous.cpu -or $current.render -lt $previous.render) {
            throw 'Clock or counter discontinuity. Discard the interrupted run.'
        }
        $row = [pscustomobject]@{
            window=$i; seconds=[math]::Round($elapsed,2); clockHz=$hz
            cpuTicks=$current.cpu-$previous.cpu; renderTicks=$current.render-$previous.render
            cpuPct=[math]::Round(100*($current.cpu-$previous.cpu)/$hz/$elapsed,4)
            renderPct=[math]::Round(100*($current.render-$previous.render)/$hz/$elapsed,4)
            frames=$current.frames-$previous.frames; pssKiB=$current.pssKiB
            apk=$build.apk; revision=$build.revision; firmware=$build.firmware; abi=$build.abi; sdk=$build.sdk
        }
        $row | Export-Csv -LiteralPath $Output -Append
        $row
        $previous = $current
    }
}
