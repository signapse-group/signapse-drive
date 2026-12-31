param([Parameter(Mandatory)][string]$Lab, [ValidateRange(1,50)][int]$Runs = 10)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Audio emulator-load' -Task {
    $container = Get-DriveContainer
    # Stage once so that ADB transfers stay outside the repeated process starts.
    & "$PSScriptRoot/emulator-test.ps1" -Lab $Lab -Optimized -Profile PAD100 | Out-Null
    foreach ($run in 1..$Runs) {
        $report = Invoke-DriveAdb shell "am force-stop $pkg &&
            run-as $pkg sh -c 'rm -f files/report && echo vi-opt 1 clips PAD100 > files/batch' &&
            am start -W -n $pkg/.LabActivity >/dev/null &&
            run-as $pkg sh -c 'for i in `$(seq 1 120); do
                if test -f files/report; then cat files/report; break; fi
                sleep 1
            done'"
        if (@($report)[0] -notlike 'model=vi-opt threads=1 *loadWaitMs=*' -or
            $report -notcontains 'profile=PAD100' -or @($report -like 'id=*').Count -ne 7 -or
            @($report -like 'wakeId=*').Count -ne 10) {
            Invoke-DriveAdb shell "am force-stop $pkg && run-as $pkg rm -f files/batch"
            throw "Incomplete load trial $run"
        }
        $row = [ordered]@{ run=$run; matches=@($report -like 'id=*match=true*').Count }
        foreach ($field in ($report[0] -split ' ')) {
            $key, $value = $field -split '=',2
            $row[$key] = $value
        }
        [pscustomobject]$row
    }
}
