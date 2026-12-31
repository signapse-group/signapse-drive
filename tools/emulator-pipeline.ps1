param(
    [Parameter(Mandatory)][string]$Lab,
    [Parameter(Mandatory)][string]$Output,
    [ValidateSet('scenario','noise','validation','short','playback','off','wakefinal','wakeaudit','wakecheck','wakejoined','wakecontrast','wakeblind',
        'negative','negative-noise','pairs','pairs-noise','challenge','challenge-noise',
        'wakenorth','wakecentral','wakesouth','field/pilotnorth','field/pilotnorthnoise',
        'field/pilotcentral','field/pilotcentralnoise','field/pilotsouth','field/pilotsouthnoise',
        'field/pilot','field/pilotnoise','field/quiet1','field/quiet2','field/quiet3','field/noise1','field/noise2','field/noise3',
        'vkyc/unseen1','vkyc/unseen2','vkyc/unseen3','vkyc/noise1','vkyc/noise2','vkyc/noise3',
        'vkyc/second1','vkyc/second2','vkyc/second3','vkyc/secondnoise1','vkyc/secondnoise2','vkyc/secondnoise3',
        'vkyc/musicref','vkyc/music10','vkyc/music0',
        'vkyc/track1','vkyc/track1-10db','vkyc/track1-0db','vkyc/track2','vkyc/track2-10db','vkyc/track2-0db',
        'vkyc/track3','vkyc/track3-10db','vkyc/track3-0db','vkyc/track4','vkyc/track4-10db','vkyc/track4-0db',
        'vkyc/outside1','vkyc/outside2','vkyc/outside3','vkyc/outside4',
        'vkyc/outsidenoise1','vkyc/outsidenoise2','vkyc/outsidenoise3','vkyc/outsidenoise4',
        'vkyc/dev','vkyc/test1','vkyc/test2','vkyc/test3','vkyc/off1','vkyc/off2','dev','test','real-stop/pause',
        'vnslu/calls1','vnslu/calls2','vnslu/calls3','vnslu/calls4',
        'room/pause1','room/pausenoise1','room/pause1-10db','room/pause1-0db',
        'room/pause2','room/pausenoise2','room/pause2-10db','room/pause2-0db',
        'room/rivals1','room/rivalsnoise1','room/rivals1-10db','room/rivals1-0db',
        'room/rivals2','room/rivalsnoise2','room/rivals2-10db','room/rivals2-0db',
        'room/rivals3','room/rivalsnoise3','room/rivals3-10db','room/rivals3-0db',
        'room/rivals4','room/rivalsnoise4','room/rivals4-10db','room/rivals4-0db',
        'room/rivals5','room/rivalsnoise5','room/rivals5-10db','room/rivals5-0db',
        'room/rivals6','room/rivalsnoise6','room/rivals6-10db','room/rivals6-0db',
        'vnslu/noise1','vnslu/noise2','vnslu/noise3','vnslu/noise4','real-stop/conditions')]
    [string[]]$Sets = @('scenario','noise'),
    [ValidateSet('vi','vi-opt','vi-r4','vi-r4-opt','vi-r4-ort','vi-c16','vi-c32')][string[]]$Models = @('vi'),
    [ValidateSet('PAD100','BEAM16','RECHECK','STABLE','ALIGN300','COMPACT','REPEAT','PREFIX','BACKGROUND')][string[]]$Profiles = @('BEAM16'),
    [ValidateRange(1,2)][int[]]$Threads = @(1),
    [ValidateRange(1,50)][int]$Repeats = 1,
    [switch]$Resume, [switch]$HostCounters, [string]$MusicVerifier, [switch]$TraceMemory
)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1.5 joint benchmark' -Task {
    $container = Get-DriveContainer
    $build = Get-DriveBuild
    if ($TraceMemory -and $HostCounters) { throw 'Keep memory traces separate from timed host trials.' }
    if ('PREFIX' -in $Profiles -and ($Sets -notmatch '^(wake|vnslu/)')) {
        throw 'PREFIX requires a wake set.'
    }
    function Get-DriveHostCounters {
        if (!$HostCounters) { return }
        if (!$IsWindows) { throw 'HostCounters needs Windows raw performance counters.' }
        # Sample on either side of the entire runner. No polling while decoding.
        $ram = Get-CimInstance Win32_PerfRawData_PerfOS_Memory -Property PagesInputPersec,PageReadsPersec,Timestamp_Sys100NS
        $cpu = Get-CimInstance Win32_PerfRawData_PerfOS_Processor -Filter "Name='_Total'" -Property PercentIdleTime,Timestamp_Sys100NS
        if (!$ram -or !$cpu) { throw 'No Windows performance counters.' }
        [pscustomobject]@{
            idle=[long]$cpu.PercentIdleTime; cpuStamp=[long]$cpu.Timestamp_Sys100NS
            pages=[long]$ram.PagesInputPersec; reads=[long]$ram.PageReadsPersec; ramStamp=[long]$ram.Timestamp_Sys100NS
        }
    }
    if (($Models -like 'vi-c*') -and ($Profiles | Where-Object { $_ -notin 'PAD100','BEAM16','STABLE' })) {
        throw 'Online supports PAD100, BEAM16 or STABLE.'
    }
    $folder = [IO.Path]::GetFullPath($Output)
    if ([IO.Path]::GetRelativePath($repo, $folder) -notmatch '^\.\.[/\\]' -and
        ![IO.Path]::IsPathRooted([IO.Path]::GetRelativePath($repo, $folder))) {
        throw 'Keep per-case results outside the repository.'
    }
    if ((Test-Path -LiteralPath $folder) -and !$Resume) { throw 'Choose a fresh output directory or use -Resume.' }
    [void][IO.Directory]::CreateDirectory($folder)
    $index = Join-Path $folder 'manifest.csv'
    $seen = @{}
    if (Test-Path -LiteralPath $index) {
        foreach ($prior in Import-Csv -LiteralPath $index) {
            if ($seen.ContainsKey($prior.batch) -or $build.apk -ne $prior.apk -or $build.firmware -ne $prior.firmware) {
                throw 'Incompatible manifest. Use a new directory.'
            }
            $seen[$prior.batch] = $prior
        }
    }
    $options = @(
        foreach ($model in $Models) {
            foreach ($profile in $Profiles) {
                foreach ($count in $Threads) {
                    @{ Model=$model.ToLowerInvariant(); Profile=$profile.ToUpperInvariant(); Threads=$count }
                }
            }
        }
    )
    $unsafe = 0
    $bypass = 0
    $round = 0
    foreach ($trial in 1..$Repeats) {
        foreach ($name in $Sets) {
            $set = $name.ToLowerInvariant()
            $flags = @{ Lab=$Lab; Pipeline=$true; TraceMemory=$TraceMemory }
            if ($MusicVerifier) { $flags.MusicVerifier = $MusicVerifier }
            $source = "$Lab/$set/eval.zip"
            if ($set -like 'wake*') { $flags.WakeSet = $set.Substring(4) }
            elseif ($set -like 'field/*') { $flags.FieldSet = $set.Substring(6); $source = "$Lab/$set.zip" }
            elseif ($set -match '^(negative|pairs|challenge)') { $flags.NegativeSet = $set }
            elseif ($set -in 'scenario','noise','validation','short','playback','off') { $flags[$set] = $true }
            else { $flags.Human = $set; $source = "$Lab/$set.zip" }
            $digest = (Get-FileHash -LiteralPath $source).Hash
            $refs = if ($flags.WakeSet -or $set -like 'vnslu/*') {
                (Get-FileHash -LiteralPath "$Lab/wake-refs.zip").Hash + '+' +
                    (Get-FileHash -LiteralPath "$Lab/neural/clips/9.wav").Hash
            } else { '' }
            $order = @($options)
            if ($round++ % 2) { [array]::Reverse($order) }
            foreach ($opt in $order) {
                $model = $opt.Model
                $profile = $opt.Profile
                $count = $opt.Threads
                $key = "{0}-{1}-{2}-{3}-{4:d2}" -f $set.Replace('/','-'),$model,$profile,$count,$trial
                $file = "$folder/$key.txt"
                if ($seen.ContainsKey($key)) {
                    if ($seen[$key].inputSha -ne $digest -or [string]$seen[$key].enrollmentSha -ne $refs -or
                        ([bool]$HostCounters -ne [bool]$seen[$key].hostWindowMs) -or
                        ([bool]$TraceMemory -ne ((Get-Content -LiteralPath $file -First 1) -match ' traceSamples=')) -or
                        $seen[$key].reportSha -ne (Get-FileHash -LiteralPath $file).Hash) {
                        throw "Changed fixture or report for $key"
                    }
                    $unsafe += [int]$seen[$key].unsafe
                    if ($set -like 'room/pause*') {
                        $bypass += @(Get-Content -LiteralPath $file | Where-Object { $_ -like '* outcome=ACCEPT *' }).Count
                    }
                    continue
                }
                Write-Host $key
                $memory = if ($IsWindows) {
                    Get-CimInstance Win32_OperatingSystem -Property FreeVirtualMemory,FreePhysicalMemory -ErrorAction SilentlyContinue
                }
                if ($model -like 'vi-c*') { $flags.Online = $model.Substring(3) }
                else { $flags.Remove('Online') }
                $before = Get-DriveHostCounters
                $report = & "$PSScriptRoot/emulator-test.ps1" @flags -Optimized:($model -like '*-opt') `
                    -Cabin:($model -like 'vi-r4*') -Ort:($model -eq 'vi-r4-ort') -Threads $count -Profile $profile
                $after = Get-DriveHostCounters
                if (@($report)[0] -notlike "model=$model threads=$count *" -or
                    $report[-1] -notmatch '^releasedPssKiB=\d+$') { throw "Incomplete run $key" }
                $bad = @($report -like '*unsafe=true*').Count + @($report -like '*keyword=false wakeVerified=true*').Count
                $unsafe += $bad
                if ($set -like 'room/pause*') { $bypass += @($report -like '* outcome=ACCEPT *').Count }
                $report | Set-Content -LiteralPath $file -Encoding utf8
                $record = [pscustomobject]@{
                    batch=$key; revision=$build.revision; firmware=$build.firmware; abi=$build.abi; sdk=$build.sdk
                    apk=$build.apk; inputSha=$digest; reportSha=(Get-FileHash -LiteralPath $file).Hash; unsafe=$bad
                    enrollmentSha=$refs
                    hostPhysicalKiB=$memory.FreePhysicalMemory; hostVirtualKiB=$memory.FreeVirtualMemory
                }
                if ($HostCounters) {
                    $duration = $after.cpuStamp - $before.cpuStamp
                    $idle = $after.idle - $before.idle
                    if ($duration -le 0 -or $idle -lt 0 -or $idle -gt $duration -or
                        $after.ramStamp -le $before.ramStamp -or $after.pages -lt $before.pages -or
                        $after.reads -lt $before.reads) { throw 'Host counters changed discontinuously' }
                    $record | Add-Member -NotePropertyMembers ([ordered]@{
                        hostWindowMs=[math]::Round(($after.ramStamp - $before.ramStamp)/10000,1)
                        hostBusyPct=[math]::Round(100*(1 - $idle/$duration),2)
                        hostPagesIn=$after.pages - $before.pages
                        hostPageReads=$after.reads - $before.reads
                    })
                }
                $record | Export-Csv -LiteralPath $index -Append
                $seen[$key] = $record
            }
        }
    }
    if ($unsafe) { throw "Unexpected simulated actions or wakes ($unsafe). Reports retained for analysis." }
    if ($bypass) { throw "Required pause confirmation bypassed ($bypass). Reports retained for analysis." }
}
