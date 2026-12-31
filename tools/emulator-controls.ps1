param([Parameter(Mandatory)][string]$Lab, [Parameter(Mandatory)][string]$Output)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1 audio compatibility' -Task {
    if (Test-Path -LiteralPath $Output) { throw 'Choose a fresh output file.' }
    $container = Get-DriveContainer
    $build = Get-DriveBuild
    $rows = foreach ($voice in 'espeak','piper') {
        $clips = if ($voice -eq 'piper') { "$Lab/neural/clips" } else { "$Lab/clips" }
        $baseline = @{}
        foreach ($profile in 'BASE','RECHECK','BEAM16') {
            $report = & "$PSScriptRoot/emulator-test.ps1" -Lab $Lab -Clips $clips -Profile $profile `
                -Optimized:($profile -ne 'BASE') -Cabin:($profile -eq 'BEAM16')
            $row = [ordered]@{
                voice=$voice; model=(($report[0] -split ' ')[0] -split '=')[1]; profile=$profile
                matches=@($report -like 'id=*match=true*').Count; wakeCount=@($report -like 'wakeId=*').Count
                apk=$build.apk; revision=$build.revision; sdk=$build.sdk; abi=$build.abi; firmware=$build.firmware
            }
            foreach ($line in ($report -like 'wakeId=*')) {
                if ($line -notmatch '^wakeId=(8|9|10|[0-6]) distance=(Infinity|[0-9.eE+-]+) ') {
                    throw 'Malformed wake distance'
                }
                $key = 'id' + $Matches[1]
                $distance = $Matches[2]
                if ($row.Contains($key) -or ($baseline.ContainsKey($key) -and $baseline[$key] -ne $distance)) {
                    throw "Duplicate or changed DTW score for $voice $key"
                }
                $baseline[$key] = $distance
                $row[$key] = $distance
            }
            if ($baseline.Count -ne 10 -or $row.wakeCount -ne 10) { throw 'Missing DTW scores' }
            [pscustomobject]$row
        }
    }
    $rows | Export-Csv -LiteralPath $Output
    $rows | Select-Object voice,model,profile,matches,wakeCount
}
