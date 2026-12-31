# Requires the emulator build, synthetic clips and both debug targets.
param([switch]$TrialEmulator,[switch]$SkipWav)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M3 integration' -Task {
    $container = Get-DriveContainer
    $ns = $pkg
    $entry = "DriveActivity"
    if ($TrialEmulator) {
        $pkg = "com.signapse.drive.tinytest"
        $entry = "TrialActivity"
    }
    Get-DriveBuild -TrialEmulator:$TrialEmulator | Format-List
    $maps = 'com.signapse.mock.maps'
    $music = 'com.signapse.mock.music'
    $listener = "$pkg/$ns.MediaAccess"
    $prior = (Invoke-DriveAdb shell settings get secure enabled_notification_listeners) -split ':'
    $granted = $prior -contains $listener -or $prior -contains "$pkg/.MediaAccess"
    $failed = [Collections.Generic.List[string]]::new()
    function Test-DriveAction($case, $target, $action, $state, $track='1', $parameter='', $mode='ok',
                              [switch]$Playing, [switch]$Observed, [switch]$MayReject) {
        $start = $Playing.IsPresent.ToString().ToLowerInvariant()
        $log = Invoke-DriveAdb shell @"
am start -W -n $maps/.MainActivity -a mock.RESET --es mode $mode >/dev/null &&
am start -W -n $music/.MainActivity -a mock.RESET --es mode $mode --ez playing $start >/dev/null &&
am instrument -w -e case $case $pkg/$ns.M3Probe
sleep 0.4
run-as $maps cat files/state.json
echo
run-as $music cat files/state.json
echo
"@
        if (($log -join "\n") -notmatch 'result=([A-Za-z_/]+)') { throw "Probe failed: $log" }
        $result = $Matches[1]
        $mapState = $log[-2] | ConvertFrom-Json
        $song = $log[-1] | ConvertFrom-Json
        $dest = if ($target -eq 'maps') { $mapState } else { $song }
        $total = $mapState.count + $song.count
        Write-Host "$case/$mode $result count=$total $($dest.action) $($dest.state) track=$($song.track)"
        if ($MayReject -and $result -match '^(CONFIRM|REJECT|EXPIRED)/null/false/false$' -and $total -eq 0) {
            Write-Warning "$case not accepted by the selected engine"
            return
        }
        $sent = [bool]$action
        $expected = if ($state -eq 'navigation') { $parameter } else { '' }
        if ($result -notmatch "/$sent/$($Observed.IsPresent)$" -or $total -ne [int]$sent -or
            $dest.count -ne [int]$sent -or $dest.action -cne $action -or $dest.parameter -cne $parameter -or
            $dest.state -cne $state -or $song.track -cne $track -or $mapState.destination -cne $expected -or
            $song.mode -ne $mode -or $mapState.mode -ne $mode) {
            $failed.Add("$case/$mode")
            Write-Warning ($log -join ' ')
        }
    }
    try {
        Invoke-DriveAdb shell cmd notification disallow_listener $listener
        Test-DriveAction next music '' playing -Playing
        Invoke-DriveAdb shell cmd notification allow_listener $listener
        try {
            Invoke-DriveAdb shell pm disable-user --user 0 $maps
            $absent = Invoke-DriveAdb shell am instrument -w -e case navigate "$pkg/$ns.M3Probe"
            if (!($absent -match 'result=ACCEPT/NAVIGATE/false/false')) { throw "Missing target: $absent" }
        } finally {
            Invoke-DriveAdb shell pm default-state --user 0 $maps
        }
        Test-DriveAction play music PLAY playing -Observed
        Test-DriveAction pause music PAUSE paused -Playing -Observed
        Test-DriveAction duplicate music NEXT playing 2 -Playing -Observed
        Test-DriveAction previous music PREVIOUS playing 3 -Playing -Observed
        Test-DriveAction song music PLAY playing 'query-Lab test' 'Lab test' -Observed
        Test-DriveAction search music SEARCH paused 1 'Lab test'
        Test-DriveAction navigate maps NAVIGATE navigation 1 'hà nội'
        Test-DriveAction place maps SEARCH search 1 'trạm xăng'
        Test-DriveAction navigate maps NAVIGATE idle 1 'hà nội' offline
        Test-DriveAction next music NEXT playing -Playing -mode noop
        Test-DriveAction play music PLAY paused -mode deny
        foreach ($case in 'cancel','missing','confirm') { Test-DriveAction $case music '' playing -Playing }
        if (!$SkipWav) {
            Test-DriveAction wavCancel maps '' idle
            Test-DriveAction simulate maps '' idle
            Test-DriveAction wav0 maps OPEN open
            Test-DriveAction wav1 music PAUSE paused -Playing -Observed -MayReject
            Test-DriveAction wav2 music NEXT playing 2 -Playing -Observed -MayReject
            Test-DriveAction wav3 music PLAY playing -Observed -MayReject
            Test-DriveAction wav4 maps NAVIGATE navigation 1 'hà nội' -MayReject
            Test-DriveAction wav5 music '' paused
            Test-DriveAction wav6 music '' paused
        }
        if ($failed.Count) { throw "Unexpected M3 results: $failed" }
    } finally {
        if (!$granted) { Invoke-DriveAdb shell cmd notification disallow_listener $listener }
        Invoke-DriveAdb shell am start -W -n "$pkg/$ns.$entry"
    }
}
