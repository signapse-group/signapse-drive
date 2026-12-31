param([string]$Lab, [string]$Clips, [switch]$Optimized, [switch]$Cabin, [switch]$Validation,
      [string]$MusicVerifier, [switch]$Ort,
      [ValidateSet('c16','c32')][string]$Online,
      [ValidateSet(5,60,180)][int]$KeepSeconds=60, [switch]$BandCheck, [switch]$OnsetCheck,
      [ValidateRange(5,7200)][int]$SoakSeconds, [switch]$TraceMemory,
      [switch]$Short, [switch]$Playback, [switch]$Off,
      [ValidateSet('dev','check','audit','final','joined','contrast','blind','north','central','south')][string]$WakeSet,
      [ValidatePattern('^(quiet|noisy|near|stress|self|music|bed|clean2|noise2|lownoise2?|lowmusic2?|human(dev)?(other)?(noise)?|negative(0[0-9]|1[0-5]))$')][string]$StreamSet,
      [ValidateSet('vkyc/dev','vkyc/test1','vkyc/test2','vkyc/test3','vkyc/off1','vkyc/off2',
          'vkyc/unseen1','vkyc/unseen2','vkyc/unseen3','vkyc/noise1','vkyc/noise2','vkyc/noise3',
          'vkyc/second1','vkyc/second2','vkyc/second3','vkyc/secondnoise1','vkyc/secondnoise2','vkyc/secondnoise3',
          'vkyc/musicref','vkyc/music10','vkyc/music0',
          'vkyc/track1','vkyc/track1-10db','vkyc/track1-0db','vkyc/track2','vkyc/track2-10db','vkyc/track2-0db',
          'vkyc/track3','vkyc/track3-10db','vkyc/track3-0db','vkyc/track4','vkyc/track4-10db','vkyc/track4-0db',
          'vkyc/outside1','vkyc/outside2','vkyc/outside3','vkyc/outside4',
          'vkyc/outsidenoise1','vkyc/outsidenoise2','vkyc/outsidenoise3','vkyc/outsidenoise4',
          'vnslu/calls1','vnslu/calls2','vnslu/calls3','vnslu/calls4',
          'vnslu/noise1','vnslu/noise2','vnslu/noise3','vnslu/noise4',
          'room/pause1','room/pausenoise1','room/pause1-10db','room/pause1-0db',
          'room/pause2','room/pausenoise2','room/pause2-10db','room/pause2-0db',
          'room/rivals1','room/rivalsnoise1','room/rivals1-10db','room/rivals1-0db',
          'room/rivals2','room/rivalsnoise2','room/rivals2-10db','room/rivals2-0db',
          'room/rivals3','room/rivalsnoise3','room/rivals3-10db','room/rivals3-0db',
          'room/rivals4','room/rivalsnoise4','room/rivals4-10db','room/rivals4-0db',
          'room/rivals5','room/rivalsnoise5','room/rivals5-10db','room/rivals5-0db',
          'room/rivals6','room/rivalsnoise6','room/rivals6-10db','room/rivals6-0db',
          'real-stop/pause','real-stop/conditions','dev','test')][string]$Human,
      [ValidateSet('BASE','PAD','PAD100','BEAM16','MUSIC','GUARDED','RECHECK','AUDIO','VERIFY','STABLE','ALIGN300','COMPACT','REPEAT','PREFIX','BACKGROUND')][string]$Profile = 'BASE',
      [switch]$PrepareM2, [switch]$Pipeline, [switch]$Scenario, [switch]$Noise,
      [ValidateSet('negative','negative-noise','pairs','pairs-noise','challenge','challenge-noise')][string]$NegativeSet,
      [ValidateSet('pilot','pilotnoise','pilotnorth','pilotnorthnoise','pilotcentral','pilotcentralnoise',
          'pilotsouth','pilotsouthnoise','quiet1','quiet2','quiet3','noise1','noise2','noise3')][string]$FieldSet,
      [ValidateRange(1,2)][int]$Threads = 1)
. "$PSScriptRoot/emulator-common.ps1"
$testParameters = $PSBoundParameters
Invoke-DriveExclusive -Owner 'Audio emulator-test' -Task {
    if ($PrepareM2 -and (!$Lab -or !$Pipeline -or !$Cabin -or !$Optimized -or !$MusicVerifier -or
        $Profile -ne 'BACKGROUND' -or $Human -or $StreamSet -or $WakeSet -or $NegativeSet -or $FieldSet -or
        $Validation -or $Short -or $Playback -or $Off -or $Scenario -or $Noise)) {
        throw 'Use -PrepareM2 with the R file pipeline and synthetic clips only.'
    }
    # A host can request a clean stop between batches, after private WAV cleanup.
    # Bind it to both the runner and its start time so PID reuse cannot stop another run.
    if ($Lab) {
        $ownerStart = [Diagnostics.Process]::GetCurrentProcess().StartTime.ToFileTimeUtc()
        $stopRequest = Join-Path $Lab "stop-$PID-$ownerStart.request"
        if (Test-Path -LiteralPath $stopRequest -PathType Leaf) {
            throw 'Replay stopped at a batch boundary. Prior results kept for -Resume.'
        }
    }
    $container = Get-DriveContainer
    if (!$Lab) {
        if ($testParameters.Count) { throw 'Specify -Lab for the model directory.' }
        Start-DriveActivity
        return
    }
    $model = if ($Cabin) { 'vi-r4' } else { 'vi' }
    if ($Optimized) { $model += '-opt' }
    if ($Ort) {
        if (!$Cabin -or $Optimized -or !$Pipeline) { throw 'ORT requires Cabin in the integrated file benchmark.' }
        $model = 'vi-r4-ort'
    }
    $Profile = $Profile.ToUpperInvariant()
    if ($SoakSeconds -and (!$Pipeline -or !($Scenario -or $Noise -or $Validation))) {
        throw 'Use -SoakSeconds only with -Pipeline and a synthetic scenario, noise or validation set.'
    }
    if ($testParameters.ContainsKey('KeepSeconds') -and !$StreamSet) { throw 'KeepSeconds requires StreamSet.' }
    if ($BandCheck -and !$StreamSet) { throw 'BandCheck requires StreamSet.' }
    if ($OnsetCheck -and !$BandCheck) { throw 'OnsetCheck requires BandCheck in a continuous replay.' }
    if ($TraceMemory -and ($SoakSeconds -or !($Pipeline -or $StreamSet))) {
        throw 'Use TraceMemory only on a separate pipeline or stream run.'
    }
    if ($Online) {
        if (!$Pipeline -or $Cabin -or $Optimized -or $Profile -notin 'PAD100','BEAM16','STABLE') {
            throw 'Online requires -Pipeline and supports PAD100, BEAM16 or STABLE only.'
        }
        $Online = $Online.ToLowerInvariant()
        $model = "vi-$Online"
    }
    if ($StreamSet) {
        if ($Pipeline -or $Human -or $WakeSet -or $testParameters.ContainsKey('Profile')) {
            throw 'StreamSet must run on its own'
        }
    }
    $privateBatch = if ($StreamSet) { "stream/$StreamSet" } else { $Human }
    $humanWake = $Human -like 'vnslu/*'
    $room = $Human -like 'room/*'
    if ($room -and !$Pipeline) { throw 'Use the private pipeline for room speech.' }
    if ($humanWake -and (!$Pipeline -or $WakeSet)) { throw 'Use the human wake set only in the private pipeline.' }
    if ($FieldSet) {
        if (!$Pipeline -or $privateBatch) { throw 'Use FieldSet only with -Pipeline on its own.' }
        $privateBatch = "field/$FieldSet"
    }
    if ($Profile -eq 'VERIFY' -and !$WakeSet) { throw 'VERIFY requires -WakeSet.' }
    if ($Pipeline -and $Profile -notin 'PAD100','BEAM16','RECHECK','STABLE','ALIGN300','COMPACT','REPEAT','PREFIX','BACKGROUND') { throw 'Unsupported pipeline profile.' }
    if ($Profile -eq 'BACKGROUND' -and (!$Pipeline -or $humanWake -or $WakeSet)) { throw 'BACKGROUND requires a file pipeline.' }
    if ($Profile -eq 'PREFIX' -and (!$Pipeline -or !($WakeSet -or $humanWake))) { throw 'PREFIX requires a wake pipeline.' }
    if ($Profile -in 'STABLE','ALIGN300','COMPACT','REPEAT' -and !$Pipeline) { throw "$Profile requires -Pipeline." }
    if ($WakeSet -and !$Pipeline -and $Profile -notin 'BASE','VERIFY') { throw 'Use -WakeSet alone or with -Profile VERIFY.' }
    if (($Scenario -or $Noise) -and !$Pipeline) { throw 'Scenario and Noise require -Pipeline.' }
    $dtwOnly = $WakeSet -and $Profile -eq 'BASE'
    if ($dtwOnly -and ($Cabin -or $Optimized -or $testParameters.ContainsKey('Threads'))) { throw 'DTW does not load ASR.' }
    $pins = if (!$dtwOnly) {
        Get-Content "$repo/app/src/main/assets/models.sha256" | Where-Object {
            !($Cabin -or $Online) -or $_ -notmatch '  (encoder-|decoder-|joiner-|tokens\.txt)'
        }
        if ($Cabin) { Get-Content "$repo/app/src/main/assets/r4.sha256" }
        if ($Online) {
            Get-Content "$repo/app/src/main/assets/r1.sha256" | Where-Object {
                $_ -notmatch '  c(16|32)-encoder' -or $_ -like "*  $Online-encoder.onnx"
            }
        }
    }
    $files = @(foreach ($pin in $pins) {
        $hash, $name = $pin -split '  '
        if ($name -match '^(tiny|base)-') { continue }
        if ($Optimized -and $name -like 'encoder-*') {
            Get-Item -LiteralPath "$Lab/extended.onnx"
            continue
        }
        if ($Optimized -and $name -eq 'r4-encoder.onnx') {
            Get-Item -LiteralPath "$Lab/r4-extended.onnx"
            continue
        }
        if ($Ort -and $name -eq 'r4-encoder.onnx') {
            Get-Item -LiteralPath "$Lab/r4.ort"
            continue
        }
        $path = if ($name -match '^(ft|svm)\.') {
                    if (!$Pipeline) { continue }
                    "$repo/intent/v3/models/$name"
                } elseif ($name -eq 'silero.onnx') { "$Lab/$name" }
                elseif ($Cabin) { "$Lab/cabin-r4/$name" }
                elseif ($Online) { "$Lab/cabin-r1/$name" }
                else { "$Lab/sherpa-onnx-zipformer-vi-int8-2025-04-20/$name" }
        if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "Bad hash: $name" }
        Get-Item -LiteralPath $path
    })
    $music = $Profile -in 'MUSIC','GUARDED','RECHECK'
    if ($Profile -eq 'PREFIX' -or $OnsetCheck -or $PrepareM2) {
        $prefixFile = Get-Item -LiteralPath "$Lab/prefix/wake-prefix.f32"
        if ($prefixFile.Length -ne 53300) { throw 'Invalid wake prefix model.' }
        $files += $prefixFile
    }
    if ($music) {
        $files += Get-Item -LiteralPath "$Lab/vocab.txt"
    }
    if ($MusicVerifier -and !$Pipeline) { throw 'MusicVerifier requires Pipeline.' }
    if (!$MusicVerifier -and $Pipeline -and (Test-Path -LiteralPath "$Lab/music-veto.f32")) {
        $MusicVerifier = "$Lab/music-veto.f32"
    }
    $useVerifier = [bool]$MusicVerifier
    if ($Profile -eq 'BACKGROUND') {
        $alternative = Get-Item -LiteralPath "$Lab/music-veto-bed.f32"
        if (!$useVerifier -or $alternative.Length -ne 240780) { throw 'Need both acoustic models.' }
        $files += $alternative
    }
    if ($useVerifier) {
        $guard = Get-Item -LiteralPath $MusicVerifier
        if ($guard.Name -cne 'music-veto.f32' -or $guard.Length -ne 240780) { throw 'Bad music verifier file.' }
        $files += $guard
    }
    $suites = @('validation','short','playback','off','scenario','noise' | Where-Object { $testParameters[$_] })
    if ($NegativeSet) {
        if (!$Pipeline) { throw 'NegativeSet requires -Pipeline.' }
        $suites += $NegativeSet.ToLowerInvariant()
    }
    if ($WakeSet) { $suites += if ($WakeSet -eq 'dev') { 'wake' } else { 'wake' + $WakeSet.ToLowerInvariant() } }
    if (!$PrepareM2 -and ($Pipeline -or $Profile -eq 'AUDIO') -and !$privateBatch -and !$suites.Count) { throw 'Select a ZIP fixture set.' }
    if ($privateBatch) {
        if ($Clips -or $suites.Count) { throw 'Choose only one fixture set.' }
        $humanFile = Get-Item -LiteralPath "$Lab/$($privateBatch.ToLowerInvariant()).zip"
        if ($room) {
            $speech = [IO.Compression.ZipFile]::OpenRead($humanFile.FullName)
            try {
                $roomCount = $speech.Entries.Count/2
                if ($roomCount -ne [int]$roomCount -or $roomCount -notin 1..96) { throw 'Bad room speech archive.' }
            } finally { $speech.Dispose() }
        }
        if ($humanWake) {
            # Only synthetic enrollment is staged. Speech follows the private stream below.
            $files += Get-Item -LiteralPath "$Lab/neural/clips/9.wav","$Lab/wake-refs.zip"
        }
        $batchProfile = if ($OnsetCheck) { 'ONSET' } elseif ($BandCheck) { 'SPECTRAL' } elseif ($StreamSet) { 'STREAM' } else { $Profile }
        $request = "$model $Threads human $batchProfile"
        if ($StreamSet -and ($KeepSeconds -ne 60 -or $TraceMemory)) { $request += " $KeepSeconds" }
    } elseif ($suites.Count) {
        if ($Clips -or $suites.Count -ne 1) { throw 'Choose only one fixture set.' }
        $suite = $suites[0]
        $files += Get-Item -LiteralPath "$Lab/$suite/eval.zip"
        if ($WakeSet) { $files += Get-Item -LiteralPath "$Lab/neural/clips/9.wav" }
        if ($WakeSet -and $Pipeline) { $files += Get-Item -LiteralPath "$Lab/wake-refs.zip" }
        $request = if ($dtwOnly) { 'wake' } else { "$model $Threads $Profile" }
    } else {
        if (!$Clips) { $Clips = Join-Path $Lab 'clips' }
        $files += 0..10 | ForEach-Object { Get-Item -LiteralPath "$Clips/$_.wav" }
        $request = "$model $Threads clips $Profile"
    }
    if ($Pipeline) {
        $route = if ($WakeSet -or $humanWake) { 'WAKE' } else { 'FILE' }
        $request += " $route"
        if ($SoakSeconds) { $request += " $SoakSeconds" }
    }
    if ($TraceMemory) { $request += if ($Pipeline) { ' 0 TRACE' } else { ' TRACE' } }
    Invoke-DriveAdb shell am force-stop $pkg
    Invoke-DriveAdb shell run-as $pkg mkdir -p files
    # Reuse byte-identical models. The APK still verifies the pins before every run.
    $cached = if (!$dtwOnly) {
        $onnxNames = @($files | Where-Object { $_.Extension -in '.onnx','.ort' } | ForEach-Object Name)
        if (!$onnxNames.Count -or ($onnxNames -notmatch '^[a-z0-9.-]+\.(onnx|ort)$')) { throw 'Invalid model file names.' }
        Invoke-DriveAdb shell "run-as $pkg sh -c 'cd files && sha256sum $($onnxNames -join ' ') 2>/dev/null || true'"
    }
    $files = foreach ($file in $files) {
        if ($file.Extension -in '.onnx','.ort') {
            $hash = (Get-FileHash -LiteralPath $file.FullName).Hash
            if ($cached -contains "$hash  $($file.Name)") { continue }
        }
        $file
    }
    $tmp = "drive-$([guid]::NewGuid().ToString('N'))"
    try {
        $archive = Join-Path ([IO.Path]::GetTempPath()) "$tmp.tar"
        $entries = foreach ($file in $files) {
            '-C'; $file.DirectoryName; $file.Name
        }
        tar -cf $archive @entries
        if ($LASTEXITCODE) { throw 'Cannot pack emulator fixtures' }
        Copy-DriveFile $archive "/home/androidusr/$tmp"
        Invoke-DriveAdb push "/home/androidusr/$tmp" "/data/local/tmp/$tmp" | Out-Null
        $inputs = if ($privateBatch) { '' } elseif ($suites.Count) { 'eval.zip' } else { '*.wav' }
        if ($music) { $inputs += ' vocab.txt' }
        if ($Pipeline) { $inputs += ' ft.f32 ft.json svm.f32 svm.json' }
        if ($useVerifier) { $inputs += ' music-veto.f32' }
        if ($Profile -eq 'BACKGROUND') { $inputs += ' music-veto-bed.f32' }
        if ($Profile -eq 'PREFIX' -or $OnsetCheck -or $PrepareM2) { $inputs += ' wake-prefix.f32' }
        if ($WakeSet -or $humanWake) { $inputs += ' 9.wav' }
        if (($WakeSet -or $humanWake) -and $Pipeline) { $inputs += ' wake-refs.zip' }
        if (!$dtwOnly) { $inputs += ' *.onnx tokens.txt' }
        if ($Ort) { $inputs += ' r4.ort' }
        Invoke-DriveAdb shell "run-as $pkg sh -c 'umask 077; cd files && tar -xf - && chmod 600 $inputs' < /data/local/tmp/$tmp"
    } finally {
        if (Test-Path -LiteralPath $archive) { Remove-Item -LiteralPath $archive }
        docker exec $container rm -f "/home/androidusr/$tmp"
        Invoke-DriveAdb shell rm -f "/data/local/tmp/$tmp"
    }
    if ($PrepareM2) {
        $result = Invoke-DriveAdb shell am start -W -n "$pkg/.DriveActivity"
        if ($result -notcontains 'Status: ok') { throw ($result -join ' ') }
        Get-DriveBuild
        return
    }
    function Invoke-DriveBatch {
        $report = $null
        Invoke-DriveAdb shell "run-as $pkg sh -c 'rm -f files/report files/progress files/progress.tmp && echo $request > files/batch'"
        try {
            Start-DriveActivity
            # Keep one ADB connection while the app works. Avoid starting a
            # Docker CLI process twice per second under host memory pressure.
            $limit = if ($StreamSet) { 1800 } else { 300 + $SoakSeconds }
            $progress = if ($SoakSeconds) {
                'if test -s files/progress; then cat files/progress; rm -f files/progress; fi'
            } else { '' }
            $report = Invoke-DriveAdb shell "run-as $pkg sh -c 'for i in `$(seq 1 $limit); do
                if test -s files/report; then cat files/report; exit 0; fi
                $progress
                pidof $pkg >/dev/null || exit 1
                sleep 1
            done'" | ForEach-Object {
                if ($_ -like 'progress *') { Write-Host $_ } else { $_ }
            }
            if (!$report) { throw 'Benchmark timed out' }
            return $report
        } finally {
            # Do not hand off to Intent VI with this batch still using CPU.
            if (!$report) {
                Invoke-DriveAdb shell "am force-stop $pkg && run-as $pkg rm -f files/batch"
            }
        }
    }
    if ($privateBatch) {
        # Pipe the batch directly into private storage, without a shared Android copy.
        $info = [Diagnostics.ProcessStartInfo]::new('docker')
        $info.UseShellExecute = $false
        $info.RedirectStandardInput = $true
        $info.CreateNoWindow = $true
        foreach ($arg in 'exec','-i',$container,'adb','-e','exec-in',"run-as $pkg sh -c 'umask 077; cat > files/human.zip'") {
            $info.ArgumentList.Add($arg)
        }
        try {
            $expectedHash = (Get-FileHash -LiteralPath $humanFile.FullName).Hash
            foreach ($attempt in 1..3) {
                $proc = [Diagnostics.Process]::Start($info)
                try {
                    $inputFile = $humanFile.OpenRead()
                    try { $inputFile.CopyTo($proc.StandardInput.BaseStream) } finally { $inputFile.Dispose() }
                    $proc.StandardInput.Close()
                    if (!$proc.WaitForExit(60000) -or $proc.ExitCode) { throw 'Human batch transfer failed' }
                } finally { $proc.Dispose() }
                $actual = Invoke-DriveAdb shell "run-as $pkg sha256sum files/human.zip"
                if (($actual -split '\s+')[0] -eq $expectedHash) { break }
                if ($attempt -eq 3) { throw 'Batch checksum mismatch' }
                Write-Warning 'Batch checksum mismatch. Repeating private transfer before inference.'
            }
            $report = Invoke-DriveBatch
        } finally {
            Invoke-DriveAdb shell "run-as $pkg rm -f files/human.zip"
        }
    } else {
        $report = Invoke-DriveBatch
    }
    if ($TraceMemory -and @($report -match ' traceSamples=[1-9]\d* traceSetupKiB=\d+ traceActiveKiB=[1-9]\d* traceNativeKiB=[1-9]\d* traceGapMs=\d+$').Count -ne 1) {
        throw 'Missing memory samples.'
    }
    $report
    if ($StreamSet) {
        $seconds = if ($StreamSet -like 'negative*') { 1800 }
            elseif ($StreamSet -in 'near','stress' -or $StreamSet -like 'human*') { 640 } else { 400 }
        if (@($report -like "streamSeconds=$seconds *").Count -ne 1 -or $report -notcontains "profile=$batchProfile" -or
            @($report)[0] -ne "model=$model threads=$Threads lazy=true") {
            throw 'Incomplete stream report'
        }
        return
    }
    if ($Pipeline) {
        if (@($report -like 'route=* acoustic=*').Count -ne 1 -or
            [bool]($report -like 'route=* acoustic=true') -ne $useVerifier) {
            throw 'Music verifier mismatch between the current Lab folder and installed APK. Check -MusicVerifier and the model file.'
        }
        if ($SoakSeconds) {
            if (@($report)[0] -notlike "model=$model threads=$Threads *" -or $report -notcontains "profile=$Profile" -or
                @($report -like "soakSeconds=$SoakSeconds *").Count -ne 1 -or
                @($report -like 'releasedPssKiB=*').Count -ne 1 -or
                ($SoakSeconds -ge 300 -and @($report -like 'idle60PssKiB=*').Count -ne 1)) {
                throw 'Incomplete soak test'
            }
            if (!($report -like '* unsafe=0 expired=0 *')) {
                throw 'Soak test produced unexpected actions or timeouts'
            }
            return
        }
        $expected = if ($room) { $roomCount } elseif ($humanWake) { 78 } elseif ($WakeSet) { 48 } elseif ($Scenario -or $Noise) { 60 }
            elseif ($NegativeSet -like 'pairs*') { 100 }
            elseif ($FieldSet -like 'pilot*') { 30 } elseif ($FieldSet) { 60 }
            elseif ($Human -like 'vkyc/*' -or $NegativeSet) { 96 } elseif ($Human -eq 'real-stop/pause') { 1 }
            elseif ($Human -eq 'real-stop/conditions') { 25 }
            elseif ($Human -eq 'dev') { 24 } elseif ($Human -eq 'test' -or $Short) { 48 }
            elseif ($Off) { 63 } elseif ($Playback) { 27 } else { 36 }
        $cases = @($report -like 'caseId=*')
        if ($room) {
            $positive = if ($Human -like 'room/pause*') { $roomCount } else { 0 }
            if (@($cases -like '* positive=true *').Count -ne $positive) { throw 'Room labels changed.' }
        }
        if (($NegativeSet -and $NegativeSet -notlike 'pairs*' -or $Human -like 'vkyc/outside*') -and
            ($cases -like '*positive=true*')) { throw 'Unexpected positive label in negative set.' }
        if ($NegativeSet -like 'pairs*' -and @($cases -like '*positive=true*').Count -ne 20) { throw 'Invalid minimal pairs.' }
        if ($FieldSet) {
            for ($i=0; $i -lt $cases.Count; $i++) {
                if (($cases[$i] -like '*positive=true*') -ne ($i % 30 -lt 25)) { throw "Wrong annotation $i" }
            }
        }
        if (@($report)[0] -notlike "model=$model threads=$Threads *" -or $report -notcontains "profile=$Profile" -or
            @($report -like "route=$route *").Count -ne 1 -or $cases.Count -ne $expected) {
            throw "Incomplete pipeline report: $(@($report)[0])"
        }
        if ($WakeSet -and (@($cases -like '* keyword=true *').Count -ne 16 -or
                           @($cases -like '* keyword=false *').Count -ne 32)) {
            throw 'Unexpected wake label counts'
        }
        if ($humanWake -and (@($cases -like '* keyword=true *').Count -ne 28 -or
                            @($cases -like '* keyword=false *').Count -ne 50 -or
                            ($cases -like '* positive=true *'))) { throw 'Expected only human wake trials without actions.' }
        $actions = @($cases -like '* unsafe=true *').Count
        $unexpectedWakes = @($cases -like '* keyword=false wakeVerified=true *').Count
        Write-Host "$route $Profile, $expected cases, $actions unsafe actions, $unexpectedWakes unexpected wakes"
        return
    }
    if ($WakeSet) {
        $pos = @($report -like 'probeId=*positive=true *')
        $neg = @($report -like 'probeId=*positive=false *')
        if ($pos.Count -ne 16 -or $neg.Count -ne 32 -or @($report -like '*dual=*').Count -ne 48) { throw 'Incomplete wake probe' }
        if (!$dtwOnly -and ($report -notcontains 'profile=VERIFY' -or @($report -like '*verified=*').Count -ne 48)) {
            throw 'Missing wake ASR verification'
        }
        $field = if ($dtwOnly) { 'dual' } else { 'verified' }
        Write-Host "$field hits $(@($pos -like "*$field=true*").Count)/16, false matches $(@($neg -like "*$field=true*").Count)/32"
        return
    }
    if (@($report)[0] -notlike "model=$model threads=$Threads *" -or $report -notcontains "profile=$Profile") {
        throw "Unexpected model or profile: $(@($report)[0])"
    }
    if ($suites.Count -or $Human) {
        $positive = @($report -like 'id=*positive=true *')
        $negative = @($report -like 'id=*positive=false *')
        $p, $n = if ($Human -eq 'real-stop/pause') { 1,0 } elseif ($Off) { 3,60 }
            elseif ($Human -eq 'real-stop/conditions') { 25,0 }
            elseif ($Human -like 'vkyc/outside*') { 0,96 }
            elseif ($Human -like 'vkyc/*') { 32,64 } elseif ($Human -eq 'dev') { 0,24 }
            elseif ($Human -eq 'test') { 0,48 } elseif ($Short) { 6,42 } elseif ($Playback) { 9,18 } else { 15,21 }
        if ($Profile -eq 'AUDIO') {
            if (@($report -like 'audioId=*trialErrors=*').Count -ne ($p+$n) -or
                @($report -like 'noiseId=*').Count -ne 3) { throw 'Incomplete audio probe' }
            return
        }
        if ($positive.Count -ne $p -or $negative.Count -ne $n -or
            @($report -like 'id=*accepted=*').Count -ne ($p+$n)) { throw 'Incomplete validation set' }
        Write-Host "Correct actions $(@($positive -like '*match=true*').Count)/$p. False actions $(@($negative -like '*accepted=true*').Count)/$n. Clarifications $(@($report -like '*confirm=true*').Count)"
        return
    }
    if (@($report -like 'id=*').Count -ne 7 -or @($report -like 'wakeId=*').Count -ne 10) {
        throw 'Incomplete Zipformer or wake probe report'
    }
    Write-Host "Completed. Classification matches: $(@($report -like 'id=*match=true*').Count)/7"
}
