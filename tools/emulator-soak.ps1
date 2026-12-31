param([Parameter(Mandatory)][string]$Lab, [Parameter(Mandatory)][string]$Output, [string]$MusicVerifier,
      [ValidateRange(5,7200)][int]$Seconds = 7200,
      [ValidateSet('vi','vi-opt','vi-r4','vi-r4-opt','vi-r4-ort')][string]$Model='vi-r4-opt',
      [ValidateSet('COMPACT','STABLE','BEAM16','REPEAT','BACKGROUND')][string]$Profile='COMPACT',
      [ValidateRange(1,2)][int]$Threads=1)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1.5 timed Lab sessions' -Task {
    $container = Get-DriveContainer
    $build = Get-DriveBuild
    $log = "$Output.progress"
    if ((Test-Path -LiteralPath $Output) -or (Test-Path -LiteralPath $log)) {
        throw 'Keep previous attempts intact. Choose a new output file.'
    }
    $Model = $Model.ToLowerInvariant()
    $Profile = $Profile.ToUpperInvariant()
    $row = [ordered]@{
        apk=$build.apk; firmware=$build.firmware; revision=$build.revision; sdk=$build.sdk; abi=$build.abi
        inputSha=(Get-FileHash -LiteralPath "$Lab/scenario/eval.zip").Hash
        startedUtc=[DateTime]::UtcNow.ToString('o')
    }
    "started $($row.startedUtc) apk=$($build.apk) model=$Model profile=$Profile seconds=$Seconds" |
        Set-Content -LiteralPath $log
    $report = & "$PSScriptRoot/emulator-test.ps1" -Lab $Lab -Pipeline -Scenario -Profile $Profile -MusicVerifier $MusicVerifier `
        -Optimized:($Model -like '*-opt') -Cabin:($Model -like 'vi-r4*') -Ort:($Model -eq 'vi-r4-ort') `
        -Threads $Threads -SoakSeconds $Seconds 6>&1 |
        ForEach-Object {
            if ($_ -is [Management.Automation.InformationRecord]) {
                if ("$_" -like 'progress *') {
                    "$_" | Add-Content -LiteralPath $log
                    Write-Host "$_"
                }
            } else {
                if ("$_" -match '^(model|profile|route|soakSeconds|releasedPssKiB|idle60PssKiB)=') {
                    "$_" | Add-Content -LiteralPath $log
                    "$_"
                }
            }
        }
    foreach ($line in $report) {
        foreach ($item in ($line -split ' ')) {
            $key, $value = $item -split '=',2
            if (!$value -or $row.Contains($key)) { throw "Malformed or duplicate metric: $key" }
            $row[$key] = $value
        }
    }
    if ($row.model -ne $Model -or $row.profile -ne $Profile -or $row.route -ne 'FILE' -or
        [int]$row.soakSeconds -ne $Seconds -or [long]$row.wallMs -lt 1000L*$Seconds -or
        [long]$row.cases -lt 1 -or ($Seconds -ge 300 -and ([long]$row.cases -lt 50 -or [long]$row.idle60PssKiB -lt 1))) {
        throw 'Incomplete continuous run. See the progress file.'
    }
    $row.finishedUtc = [DateTime]::UtcNow.ToString('o')
    [pscustomobject]$row | Export-Csv -LiteralPath $Output
    [pscustomobject]$row
}
