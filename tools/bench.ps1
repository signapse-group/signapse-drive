param(
    [Parameter(Mandatory)][string]$Lab,
    [string]$Adb = "$env:LOCALAPPDATA\BS12-Tools\tools\platform-tools\adb.exe",
    [switch]$Stage,
    [switch]$ClipsOnly,
    [switch]$Pipeline, [switch]$PrepareOnly, [string]$MusicVerifier,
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
        'real-stop/conditions')]
    [string]$Set = 'validation',
    [ValidateSet('PAD100','BEAM16','STABLE','RECHECK','ALIGN300','COMPACT','REPEAT','BACKGROUND')][string]$Profile = 'BEAM16',
    [ValidateSet('tiny','base','vi','vi-r4','vi-c16','vi-c32')][string[]]$Models = @('tiny','base','vi'),
    [ValidateRange(1,2)][int[]]$Threads = @(1,2)
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$pkg = 'com.signapse.drive.lab'
$apk = "$repo/app/build/outputs/apk/debug/app-debug.apk"
if ($Stage -and $ClipsOnly) { throw 'Use -Stage or -ClipsOnly' }
if ($MusicVerifier -and !$Pipeline) { throw 'MusicVerifier requires Pipeline.' }
if (!$MusicVerifier -and $Pipeline -and (Test-Path -LiteralPath "$Lab/music-veto.f32")) {
    $MusicVerifier = "$Lab/music-veto.f32"
}
if ($PrepareOnly -and ($Stage -or $ClipsOnly)) { throw 'PrepareOnly does not install or transfer files.' }
if ($Pipeline) {
    if (!$PSBoundParameters.ContainsKey('Models')) { $Models = @('vi') }
    if ($ClipsOnly -or 'tiny' -in $Models -or 'base' -in $Models) { throw 'Pipeline requires a Vietnamese model and a ZIP set.' }
    if (($Models -like 'vi-c*') -and $Profile -notin 'PAD100','BEAM16','STABLE') { throw 'Unsupported online profile.' }
    $Profile = $Profile.ToUpperInvariant()
    $Set = $Set.ToLowerInvariant()
    $route = if ($Set -like 'wake*') { 'WAKE' } else { 'FILE' }
    if ($Profile -eq 'BACKGROUND' -and ($route -ne 'FILE' -or !$MusicVerifier)) {
        throw 'BACKGROUND requires a file pipeline and both acoustic models.'
    }
    $path = if ($Set -like '*/*' -or $Set -in 'dev','test') { "$Lab/$Set.zip" } else { "$Lab/$Set/eval.zip" }
    $inputBatch = Get-Item -LiteralPath $path
    $inputHash = (Get-FileHash -LiteralPath $path).Hash
    $fixture = [IO.Compression.ZipFile]::OpenRead($inputBatch.FullName)
    try {
        $expected = if ($route -eq 'WAKE') { 48 } elseif ($Set -in 'scenario','noise') { 60 }
            elseif ($Set -like 'pairs*') { 100 }
            elseif ($Set -like 'field/pilot*') { 30 } elseif ($Set -like 'field/*') { 60 }
            elseif ($Set -match '^(vkyc/|negative|challenge)') { 96 } elseif ($Set -eq 'real-stop/pause') { 1 }
            elseif ($Set -eq 'real-stop/conditions') { 25 }
            elseif ($Set -eq 'dev') { 24 } elseif ($Set -in 'test','short') { 48 }
            elseif ($Set -eq 'off') { 63 } elseif ($Set -eq 'playback') { 27 } else { 36 }
        $entries = $expected + 2 * [int]($route -eq 'WAKE')
        if ($fixture.Entries.Count -ne 2 * $entries) { throw 'Unexpected ZIP size.' }
        for ($i = 0; $i -lt $entries; $i++) {
            if (!$fixture.GetEntry("$i.wav") -or !$fixture.GetEntry("$i.ref")) { throw "Missing case $i" }
        }
    } finally { $fixture.Dispose() }
} elseif ($PSBoundParameters.ContainsKey('Set') -or $PSBoundParameters.ContainsKey('Profile') -or ($Models -like 'vi-*')) {
    throw 'Use -Pipeline for this suite, profile or engine.'
}
$Models = @($Models | ForEach-Object { $_.ToLowerInvariant() })
$files = @()
if ($Stage -or $PrepareOnly) {
    $apkHash = (Get-FileHash -LiteralPath $apk).Hash
    $pins = Get-Content "$repo/app/src/main/assets/models.sha256"
    if ('vi-r4' -in $Models) { $pins += Get-Content "$repo/app/src/main/assets/r4.sha256" }
    if ($Models -like 'vi-c*') { $pins += Get-Content "$repo/app/src/main/assets/r1.sha256" }
    $files = @(foreach ($pin in ($pins | Select-Object -Unique)) {
        $hash, $name = $pin -split '  '
        $path = if ($name -match '^(ft|svm)\.') {
            if (!$Pipeline) { continue }
            "$repo/intent/v3/models/$name"
        } elseif ($name -eq 'silero.onnx') { "$Lab/$name" } elseif ($name -match '^(tiny|base)-') {
            if ($Matches[1] -notin $Models) { continue }
            "$Lab/sherpa-onnx-whisper-$($Matches[1])/$name"
        } elseif ($name -like 'r4-*') { "$Lab/cabin-r4/$name" }
        elseif ($name -match '^(r1|c16|c32)-') {
            if ($Matches[1] -ne 'r1' -and "vi-$($Matches[1])" -notin $Models) { continue }
            "$Lab/cabin-r1/$name"
        } elseif ($name -eq 'tokens.txt' -and 'vi' -notin $Models -and ($Models -like 'vi-*')) {
            if ('vi-r4' -in $Models) { "$Lab/cabin-r4/$name" } else { "$Lab/cabin-r1/$name" }
        } else {
            if ('vi' -notin $Models) { continue }
            "$Lab/sherpa-onnx-zipformer-vi-int8-2025-04-20/$name"
        }
        if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "Bad hash $name" }
        Get-Item -LiteralPath $path
    })
    if ($Pipeline -and $Profile -eq 'RECHECK') {
        if ((Get-FileHash -LiteralPath "$Lab/vocab.txt").Hash -ne 'ab5caba0472665f754bd0991c38186bfee9e6bb692b86b9b15f80b7d70865111') {
            throw 'Invalid vocabulary'
        }
        $files += Get-Item -LiteralPath "$Lab/vocab.txt"
    }
    if ($MusicVerifier) {
        $guard = Get-Item -LiteralPath $MusicVerifier
        if ($guard.Name -cne 'music-veto.f32' -or $guard.Length -ne 240780) { throw 'Bad music verifier file.' }
        $files += $guard
    }
    if ($Profile -eq 'BACKGROUND') {
        $bed = Get-Item -LiteralPath "$Lab/music-veto-bed.f32"
        if ($bed.Length -ne 240780) { throw 'Bad background verifier file.' }
        $files += $bed
    }
}
if ($Pipeline -and $route -eq 'WAKE') {
    $files += Get-Item -LiteralPath "$Lab/neural/clips/9.wav","$Lab/wake-refs.zip"
}
if (!$Pipeline -and ($Stage -or $ClipsOnly -or $PrepareOnly)) {
    $files += 0..10 | ForEach-Object { Get-Item -LiteralPath "$Lab/clips/$_.wav" }
}
if ($PrepareOnly) {
    $guardHash = if ($guard) { (Get-FileHash -LiteralPath $guard.FullName).Hash }
    $bedHash = if ($bed) { (Get-FileHash -LiteralPath $bed.FullName).Hash }
    [pscustomobject]@{ apk=$apkHash; assets=$files.Count; models=$Models -join ','; cases=$expected;
        batch=$inputHash; verifier=$guardHash; alternative=$bedHash }
    return
}

$bsTransport = $null
foreach ($line in (& $Adb devices -l)) {
    if ($line -notmatch '^\S+\s+device\s+.*model:DSB_0230\b.*transport_id:(\d+)') { continue }
    $candidate = $Matches[1]
    $serial = & $Adb -t $candidate shell getprop ro.serialno
    if (!$LASTEXITCODE -and "$serial".Trim() -eq '77d3be71') {
        $bsTransport = $candidate
        break
    }
}
if (!$bsTransport) { throw 'BS12 not connected' }
function Invoke-BoxCommand {
    $output = & $Adb -t $bsTransport @args
    if ($LASTEXITCODE) { throw "ADB failed: $($args[0])" }
    $output
}
if ($Pipeline) {
    $identity = Invoke-BoxCommand shell 'getprop ro.build.display.id; getprop ro.build.version.sdk; getprop ro.product.cpu.abi'
    if ($identity[0] -notmatch 'S10A_123\b' -or $identity[1] -ne '33' -or $identity[2] -ne 'arm64-v8a') {
        throw 'Unexpected BS12 firmware, Android version or ABI. No benchmark started.'
    }
}
if ($Stage) {
    Invoke-BoxCommand install -r $apk
    Invoke-BoxCommand shell "run-as $pkg mkdir -p files"
}
if ($files.Count) {
    $tmp = "/data/local/tmp/drive-$([guid]::NewGuid().ToString('N'))"
    try {
        foreach ($file in $files) {
            Invoke-BoxCommand push $file.FullName $tmp | Out-Null
            Invoke-BoxCommand shell "run-as $pkg sh -c 'umask 077; cat > files/$($file.Name)' < $tmp"
        }
    } finally {
        Invoke-BoxCommand shell "rm -f $tmp"
    }
}
function Send-BoxBatch {
    $info = [Diagnostics.ProcessStartInfo]::new($Adb)
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    $info.CreateNoWindow = $true
    foreach ($arg in '-t',$bsTransport,'exec-in',"run-as $pkg sh -c 'umask 077; cat > files/human.zip'") {
        $info.ArgumentList.Add($arg)
    }
    $proc = [Diagnostics.Process]::Start($info)
    try {
        $source = $inputBatch.OpenRead()
        try { $source.CopyTo($proc.StandardInput.BaseStream) } finally { $source.Dispose() }
        $proc.StandardInput.Close()
        if (!$proc.WaitForExit(60000) -or $proc.ExitCode) { throw 'Private batch transfer failed.' }
    } finally { $proc.Dispose() }
    $received = Invoke-BoxCommand shell "run-as $pkg sha256sum files/human.zip"
    if (($received -split '\s+')[0] -ne $inputHash) { throw 'Unexpected batch checksum.' }
}

function Invoke-BoxTrial([string]$Model, [int]$Count) {
    $request = "$Model $Count"
    if ($Pipeline) { $request += " human $Profile $route" }
    Invoke-BoxCommand shell "am force-stop $pkg"
    $report = $null
    try {
        if ($Pipeline) { Send-BoxBatch }
        Invoke-BoxCommand shell "run-as $pkg sh -c 'rm -f files/report && echo $request > files/batch'"
        Invoke-BoxCommand shell "am start -W -n $pkg/.LabActivity" | Out-Null
        $deadline = (Get-Date).AddMinutes(5)
        do {
            Start-Sleep -Seconds 1
            $report = Invoke-BoxCommand shell "run-as $pkg sh -c 'if test -f files/report; then cat files/report; fi'"
            if ((Get-Date) -gt $deadline) { throw 'No result in 5 minutes' }
            if (!$report -and !(Invoke-BoxCommand shell "pidof $pkg || true")) { throw 'Lab process exited' }
        } until ($report)
        if (@($report)[0] -notlike "model=$Model threads=$Count *") { throw 'Unexpected model or thread count.' }
        if ($Pipeline) {
            if (@($report -like 'route=* acoustic=*').Count -ne 1 -or
                [bool]($report -like 'route=* acoustic=true') -ne [bool]$MusicVerifier) {
                throw 'Check the ARM64 Lab verifier digest and the local model before comparing results.'
            }
            if ($report -notcontains "profile=$Profile" -or @($report -like "route=$route *").Count -ne 1 -or
                @($report -like 'caseId=*').Count -ne $expected -or $report[-1] -notmatch '^releasedPssKiB=\d+$') {
                throw 'Incomplete pipeline report'
            }
            $name = "arm64-$($Set.Replace('/','-'))-$Model-$Profile-$Count-$([DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))"
            $report | Set-Content -LiteralPath "$Lab/$name.txt" -Encoding utf8
            if (($report -like '*unsafe=true*') -or ($report -like '*keyword=false wakeVerified=true*')) {
                throw "Unexpected simulated action or wake in $name. Results retained."
            }
        } else {
            if (@($report -like 'id=*').Count -ne 7 -or ($Model -eq 'vi' -and @($report -like 'wakeId=*').Count -ne 10)) {
                throw 'Incomplete batch'
            }
            $report | Set-Content -LiteralPath "$Lab/$Model-$Count.txt" -Encoding utf8
        }
        $report
    } finally {
        if (!$report) { Invoke-BoxCommand shell "am force-stop $pkg && run-as $pkg rm -f files/batch" }
        if ($Pipeline) { Invoke-BoxCommand shell "run-as $pkg rm -f files/human.zip" }
    }
}
foreach ($model in $Models) {
    foreach ($count in $Threads) {
        Invoke-BoxTrial $model $count
    }
}
