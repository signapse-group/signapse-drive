# PowerShell 7. Requires M3 debug targets and the pinned R build with Piper clips.
param([switch]$TrialEmulator,[string[]]$Cases = @('key','joined','pause','longPause','partial','bare','negative','cancel','stop','sleep','call','mic','tts'))
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M4 foreground service' -Task {
    $container = Get-DriveContainer
    $ns = $pkg
    $entry = "DriveActivity"
    if ($TrialEmulator) {
        $pkg = "com.signapse.drive.bs12test"
        $entry = "TrialActivity"
    }
    Get-DriveBuild -TrialEmulator:$TrialEmulator | Format-List
    $maps = 'com.signapse.mock.maps'
    $music = 'com.signapse.mock.music'
    $before = Invoke-DriveAdb shell settings get secure assistant
    $permissions = Invoke-DriveAdb shell dumpsys package $pkg
    $added = @()
    try {
        if (!($permissions -match 'android.permission.POST_NOTIFICATIONS: granted=true')) {
            $deny = Invoke-DriveAdb shell am instrument -w -e case denied "$pkg/$ns.M4Probe"
            if (!($deny -match 'result=DENIED')) { throw "Notification opt-out failed: $deny" }
            Write-Host 'Blocked without notification permission'
        }
        foreach ($name in 'RECORD_AUDIO','POST_NOTIFICATIONS') {
            if (!($permissions -match "android.permission.${name}: granted=true")) {
                Invoke-DriveAdb shell pm grant $pkg "android.permission.$name"
                $added += $name
            }
        }
        foreach ($case in $Cases) {
            if ($case -notin 'key','joined','pause','longPause','partial','bare','negative','cancel','stop','sleep','call','mic','tts') {
                throw "Unknown fixture $case"
            }
            $log = Invoke-DriveAdb shell @"
am start -W -n $maps/.MainActivity -a mock.RESET --es mode ok >/dev/null &&
am start -W -n $music/.MainActivity -a mock.RESET --es mode ok --ez playing true >/dev/null &&
am instrument -w -e case $case $pkg/$ns.M4Probe
sleep 0.5
run-as $maps cat files/state.json
echo
run-as $music cat files/state.json
echo
"@
            if (!($log -match 'hidden=yes') -or !($log -match 'INSTRUMENTATION_CODE: -1') -or
                ($log -join ' ') -notmatch 'result=([A-Za-z_/]+)') { throw "Probe failed: $case $log" }
            $result = $Matches[1]
            $map = $log[-2] | ConvertFrom-Json
            $song = $log[-1] | ConvertFrom-Json
            $check = if (($log -join ' ') -match 'wake=([A-Z]+)') { $Matches[1] } else { 'NONE' }
            Write-Host "$case $result wake=$check maps=$($map.count)/$($map.state) music=$($song.count)/$($song.state)"
            $opened = $result -ceq 'ACCEPT/OPEN_APP/true'
            if ($case -in 'cancel','stop','sleep','call','mic','tts' -and $result -ne 'STOP') {
                throw "Expected immediate stop $case $result"
            }
            if ($song.count -ne 0 -or $song.state -ne 'playing' -or $map.count -ne [int]$opened -or
                ($opened -and ($map.action -ne 'OPEN' -or $map.state -ne 'open')) -or
                (!$opened -and $map.state -ne 'idle') -or ($case -eq 'key' -and !$opened) -or
                ($case -notin 'key','joined','pause','longPause' -and $opened)) { throw "Unexpected delivery $case $log" }
            if (!$opened -and $case -in 'joined','pause','longPause') { Write-Warning "Wake miss: $case" }
        }
    } finally {
        foreach ($name in $added) { Invoke-DriveAdb shell pm revoke $pkg "android.permission.$name" }
        Invoke-DriveAdb shell am start -W -n "$pkg/$ns.$entry"
        if ((Invoke-DriveAdb shell settings get secure assistant) -ne $before) { throw 'Assistant changed' }
    }
}
