param([Parameter(Mandatory)][string]$Lab,
      [Parameter(Mandatory)][string]$Output,
      [ValidateSet('Screen','Validation','All','Retention','Stress','Loud','Loud2','Human','HumanDev')][string]$Group='All',
      [ValidateSet(5,60,180)][int]$KeepSeconds=60,
      [switch]$Optimized, [switch]$Resume, [switch]$BandCheck, [switch]$OnsetCheck, [switch]$Cabin, [switch]$TraceMemory)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1.3 continuous wake replay' -Task {
    $container = Get-DriveContainer
    $build = Get-DriveBuild
    $apk = $build.apk
    if ($OnsetCheck -and !$BandCheck) { throw 'Use OnsetCheck with BandCheck.' }
    $model = if ($Cabin) { 'vi-r4' } else { 'vi' }
    if ($Optimized) { $model += '-opt' }
    $blocks = @()
    if ($Group -in 'Screen','All') { $blocks += 'quiet','noisy','near','self','music','bed' }
    if ($Group -in 'Validation','All') {
        $blocks += 'clean2','noise2'
        $blocks += 0..15 | ForEach-Object { 'negative{0:d2}' -f $_ }
    }
    if ($Group -eq 'Retention') { $blocks += 'negative00','negative01','negative02','negative03' }
    if ($Group -eq 'Stress') { $blocks += 'stress' }
    if ($Group -eq 'Loud') { $blocks += 'lownoise','lowmusic' }
    if ($Group -eq 'Loud2') { $blocks += 'lownoise2','lowmusic2' }
    if ($Group -in 'Human','HumanDev') {
        $prefix = $Group.ToLowerInvariant()
        $blocks += $prefix,("${prefix}noise"),("${prefix}other"),("${prefix}othernoise")
    }
    $seen = @{}
    if (Test-Path -LiteralPath $Output) {
        if (!$Resume) { throw 'Choose a new output file or use -Resume.' }
        foreach ($row in (Import-Csv -LiteralPath $Output)) {
            if ($row.apk -ne $apk -or $row.model -ne $model -or [int]$row.keepSeconds -ne $KeepSeconds -or
                $row.firmware -ne $build.firmware -or [int]$row.bandCheck -ne [int]$BandCheck.IsPresent -or
                [int]$row.onsetCheck -ne [int]$OnsetCheck.IsPresent -or
                [bool]$row.traceSamples -ne [bool]$TraceMemory -or
                $seen.ContainsKey($row.block) -or
                $row.block -notin $blocks -or $row.verified -notmatch '^\d+$' -or $row.playbackHits -notmatch '^\d+$') {
                throw 'Mismatched or incomplete previous batch'
            }
            $seen[$row.block] = $row
        }
    }
    foreach ($block in $blocks) {
        $sha = (Get-FileHash -LiteralPath "$Lab/stream/$block.zip").Hash
        if ($seen.ContainsKey($block)) {
            if ($seen[$block].inputSha -ne $sha) { throw "Changed input $block" }
            continue
        }
        $report = & "$PSScriptRoot/emulator-test.ps1" -Lab $Lab -Optimized:$Optimized -StreamSet $block `
            -KeepSeconds $KeepSeconds -BandCheck:$BandCheck -OnsetCheck:$OnsetCheck -Cabin:$Cabin -TraceMemory:$TraceMemory
        $row = [ordered]@{ block=$block; model=$model; apk=$apk; inputSha=$sha;
            revision=$build.revision; firmware=$build.firmware; sdk=$build.sdk; abi=$build.abi }
        foreach ($item in ($report[-1] -split ' ')) {
            $key, $value = $item -split '=',2
            if ($row.Contains($key) -or ($value -notmatch '^\d+$' -and
                !($key -in 'slowCpuMs','slowWaitMs','slowReadKiB' -and $value -eq '-1'))) {
                throw 'Invalid stream report'
            }
            $row[$key] = $value
        }
        if (!$row.Contains('playbackHits') -or !$row.Contains('bandCheck') -or !$row.Contains('bandRejected') -or
            [int]$row['keepSeconds'] -ne $KeepSeconds -or
            [int]$row.bandCheck -ne [int]$BandCheck.IsPresent -or
            [int]$row.onsetCheck -ne [int]$OnsetCheck.IsPresent -or
            [int]$row.onsetCandidates -gt [int]$row.onsetTests -or
            [int]$row.onsetConfirmed -gt [int]$row.verified -or
            [int]$row.onsetConfirmed -gt [int]$row.rechecks -or
            [int]$row.bandRejected -gt ([int]$row.bandCheck * [int]$row.filtered) -or
            [long]$row.hitSlots -gt [long]$row.verified -or
            [long]$row.verified -gt [long]$row.candidates - [long]$row.filtered -or
            [long]$row.loads -gt [long]$row.candidates - [long]$row.filtered) { throw 'Inconsistent stream report' }
        [pscustomobject]$row | Export-Csv -LiteralPath $Output -Append
        $seen[$block] = [pscustomobject]$row
        Write-Host "$block $($report[-1])"
    }
    $falseWakes = 0
    foreach ($block in $blocks) {
        $row = $seen[$block]
        if ($block -like 'human*') {
            $wanted = if ($block -like '*other*') { 0 } else { 56 }
            if ($row.expectedSlots -ne "$wanted" -or $row.matchedSlots -notmatch '^\d+$' -or
                [int]$row.matchedSlots -gt $wanted -or [int]$row.matchedSlots -gt [int]$row.hitSlots) {
                throw 'Missing or invalid speech scoring windows.'
            }
            $falseWakes += [int]$row.verified - [int]$row.matchedSlots
        }
        elseif ($block -like 'negative*' -or $block -in 'near','stress','bed') { $falseWakes += [int]$row.verified }
        else { $falseWakes += [int]$row.verified - [int]$row.hitSlots }
        $falseWakes += [int]$row.playbackHits
        if ($block -eq 'self' -and [int]$row.mutedTicks -ne 16250) { throw 'Playback gate was not tested' }
    }
    if ($falseWakes) { throw "$falseWakes unexpected wakes. Keep the report and reject the profile." }
}
