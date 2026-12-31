# Isolated laboratory APK. Never install over Drive or modify its private files.
param(
    [Parameter(Mandatory)][string]$Lab,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$JoinerSha,
    [string[]]$Sets,
    [switch]$Build, [switch]$Resume,
    [ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ReinstallApkSha,
    [ValidatePattern('^[a-z][a-z0-9]{1,20}$')][string]$Study,
    [string]$JoinerPath,
    [ValidatePattern('^[a-fA-F0-9]{64}$')][string]$TemporalSha,
    [ValidatePattern('^[a-z]+[0-9]*$')][string]$Block,
    [switch]$RemoveStudy,
    [ValidateSet('paired','ort','onnx')][string]$Cold,
    [ValidateRange(1,50)][int]$Repeats = 1,
    [switch]$AlignWake,
    [switch]$LongOnset,
    [switch]$RivalVeto,
    [switch]$SlowWake,
    [switch]$ExtendedRetry,
    [switch]$RumbleFilter,
    [switch]$IsolateOnset,
    [switch]$Sustained,
    [switch]$MatchOnset,
    [switch]$CheckEdge,
    [ValidateSet('observe','music')][string]$Recovery,
    [ValidateSet('software','mapped','background','control','external','pages','layout')][string]$WakeMemory,
    [ValidateSet('observe','music')][string]$Tempo,
    [ValidateSet('observe','music')][string]$Peer,
    [ValidateSet('10','0')][string]$CarNoise,
    [ValidateSet('tcar','start')][string]$CarSource='tcar',
    [switch]$TraceWake
)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'M1 R4 isolated joiner' -WaitSeconds 0 -Task {
    $origin = $repo
    if ($Sustained -and (!$RumbleFilter -or $IsolateOnset -or $CheckEdge -or $MatchOnset)) { throw 'Use sustained filtering only' }
    if ($IsolateOnset -and (!$RumbleFilter -or $CheckEdge -or $MatchOnset)) { throw 'Use independent onset filtering only' }
    if ($Peer -and (!$Build -or $Tempo -ne 'music')) { throw 'Peer needs a new tempo study' }
    if ($CarNoise -and ($Block -notin 'human','humanother' -or $TraceWake -or $RemoveStudy)) {
        throw 'Use a single clean source block for the car mixture'
    }
    if ($Tempo -and $Recovery -ne 'music') { throw 'Tempo requires the isolated V6 music route.' }
    if ($WakeMemory -and (!$Study -or !$Build -or !$TemporalSha)) { throw 'Use an isolated wake build' }
    if ($TraceWake -and !$Block) { throw 'TraceWake requires one stream block' }
    if ($SlowWake -and !$LongOnset) { throw 'Slow retry requires the long ONSET history.' }
    if ($ExtendedRetry -and !$SlowWake) { throw 'Extended retry requires SlowWake' }
    if ($CheckEdge -and (!$RumbleFilter -or $MatchOnset)) { throw 'Choose one timing test after RumbleFilter' }
    if ($MatchOnset -and !$RumbleFilter) { throw 'Use the staged noise filter' }
    if ($RumbleFilter -and (!$Build -or !$ExtendedRetry)) { throw 'Rumble filter needs the staged context experiment' }
    if ($Recovery -and (!$Study -or !$Build -or $RivalVeto)) {
        throw 'Use a new recovery study without the rejected rival filter.'
    }
    if ($LongOnset -and !$AlignWake) { throw 'Long ONSET requires aligned replay' }
    if ($RivalVeto -and (!$Build -or !$Study)) { throw 'Stage rival veto on a new isolated build only.' }
    if ($AlignWake -and (!$Build -or !$Study -or
        $TemporalSha -ne 'c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502')) {
        throw 'Select aligned wake only when building a new consensus study'
    }
    if (($Cold -and (!$Study -or $Block)) -or (!$Cold -and $Repeats -ne 1)) {
        throw 'Use an isolated file study for cold starts.'
    }
    if ($Build -and $ReinstallApkSha) { throw 'Choose either build or verified reinstall.' }
    $Lab = (Resolve-Path -LiteralPath $Lab).Path
    $relative = [IO.Path]::GetRelativePath($origin, $Lab)
    if ($relative -notmatch '^\.\.[/\\]' -and ![IO.Path]::IsPathRooted($relative)) {
        throw 'Private lab must be outside the checkout'
    }
    $work = "$Lab/research-r4"
    $JoinerSha = $JoinerSha.ToLowerInvariant()
    $id = 'com.signapse.drive.m1study.v' + $JoinerSha.Substring(0,12)
    $snapshot = "$work/android-$($JoinerSha.Substring(0,12))"
    if (!$Study -and ($Block -or $RemoveStudy -or $JoinerPath -or $TemporalSha -or !$Sets)) { throw 'Specify study or regular fixture sets.' }
    if ($Study) {
        if ($RemoveStudy -and ($Build -or $ReinstallApkSha -or $Block -or $Sets)) { throw 'Cleanup only' }
        if ($Block -and (!$TemporalSha -or $Sets)) { throw 'Stream needs hybrid study and no file sets' }
        $work = "$Lab/research-joint/$Study"
        $snapshot = "$work/snapshot"
        $id = "com.signapse.drive.m1joint.$Study"
        if (!$JoinerPath) { $JoinerPath = "$Lab/research-r4/candidate-half.onnx" }
        if ((Get-FileHash -LiteralPath $JoinerPath).Hash -ne $JoinerSha) { throw 'Unexpected joiner' }
        $candidate = $JoinerPath
    } else {
        $matchesByHash = @(Get-ChildItem -LiteralPath $work -File -Filter 'candidate*.onnx' |
            Where-Object { (Get-FileHash -LiteralPath $_.FullName).Hash -eq $JoinerSha })
        if ($matchesByHash.Count -ne 1) { throw 'Missing or ambiguous joiner' }
        $candidate = $matchesByHash[0].FullName
    }
    $container = Get-DriveContainer
    $wasAsleep = Invoke-DriveAdb shell dumpsys power | Select-String 'mWakefulness=Asleep'
    if ($Build) {
        if (Test-Path -LiteralPath $snapshot) { throw 'Keep the existing snapshot. Reuse without -Build.' }
        foreach ($folder in 'app/libs','app/src','tools','emulator','intent/v3','intent/v2','intent/bridge','weights') {
            New-Item -ItemType Directory -Path "$snapshot/$folder" -Force | Out-Null
        }
        foreach ($name in 'gradlew.bat','gradlew','gradle.properties','settings.gradle.kts','app/build.gradle.kts',
                 'app/libs/sherpa.aar','tools/emulator-common.ps1','tools/emulator-test.ps1','tools/emulator-pipeline.ps1',
                 'emulator/docker-compose.yml','intent/v2/IntentVi.kt','intent/v3/Fusion.kt',
                 'intent/bridge/IntentBridge.kt','intent/bridge/Evidence.kt') {
            Copy-Item -LiteralPath "$origin/$name" -Destination "$snapshot/$name"
        }
        foreach ($name in 'gradle','app/src/main','intent/v3/models') {
            Copy-Item -LiteralPath "$origin/$name" -Destination "$snapshot/$name" -Recurse
        }
        # Exclude M3/M4 instrumentation targeting the application package.
        Copy-Item "$origin/app/src/emulator/res" "$snapshot/app/src/emulator/res" -Recurse
        if ((Get-FileHash "$snapshot/app/libs/sherpa.aar").Hash -ne ((Get-Content "$snapshot/gradle/sherpa.sha256") -split '\s+')[0]) {
            throw 'Unexpected Sherpa runtime'
        }
        Copy-Item -LiteralPath $candidate -Destination "$snapshot/weights/r4-joiner.onnx"
        function Set-StudyLiteral([string]$Name,[string]$Old,[string]$New) {
            $file = "$snapshot/$Name"
            $content = Get-Content -LiteralPath $file -Raw
            if (!$content.Contains($Old)) { throw "Missing expected field in $Name" }
            Set-Content -LiteralPath $file -Value $content.Replace($Old,$New) -NoNewline -Encoding utf8
        }
        Set-StudyLiteral 'app/build.gradle.kts' 'applicationId = "com.signapse.drive.lab"' ('applicationId = "'+$id+'"')
        if ($TemporalSha) {
            $temporal = "$Lab/research-wake-v2/temporal.f32"
            if ($TemporalSha -eq 'c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502') {
                $temporal = "$Lab/research-wake-v2/consensus.f32"
            }
            if ((Get-FileHash $temporal).Hash -ne $TemporalSha) { throw 'Unexpected temporal weights' }
            Copy-Item $temporal "$snapshot/weights/temporal.f32"
            Copy-Item "$origin/tools/emulator-stream.ps1" "$snapshot/tools"
            Set-StudyLiteral 'tools/emulator-stream.ps1' '$seen = @{}' 'if ($singleBlock -notin $blocks) { throw "Bad stream block" }; $blocks = @($singleBlock); $seen = @{}'
            Set-StudyLiteral 'tools/emulator-test.ps1' '$files += $prefixFile' '$files += $prefixFile; $files += Get-Item "$repo/weights/temporal.f32"'
            & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_hybrid.py" $snapshot
            if ($LASTEXITCODE) { throw 'Cannot stage stream detector' }
            & "$Lab/venv/Scripts/python.exe" "$origin/tools/stage_joint.py" $snapshot $TemporalSha
            if ($LASTEXITCODE) { throw 'Cannot stage joint file replay' }
            if ($AlignWake) {
                & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_aligned.py" $snapshot
                if ($LASTEXITCODE) { throw 'Cannot stage aligned wake' }
                if ($LongOnset) {
                    & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_lead.py" $snapshot
                    if ($LASTEXITCODE) { throw 'Cannot stage ONSET history' }
                    if ($SlowWake) {
                        & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_retry.py" $snapshot
                        if ($LASTEXITCODE) { throw 'Cannot stage broadband retry' }
                        if ($ExtendedRetry) {
                            & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_context.py" $snapshot
                            if ($LASTEXITCODE) { throw 'Cannot stage delayed retry' }
                            if ($RumbleFilter) {
                                $rumbleArgs = @()
                                if ($IsolateOnset) { $rumbleArgs += '--isolated' }
                                if ($Sustained) { $rumbleArgs += '--stable' }
                                & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_rumble.py" $snapshot @rumbleArgs
                                if ($LASTEXITCODE) { throw 'Cannot stage rumble filter' }
                                if ($CheckEdge) {
                                    & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_edge.py" $snapshot
                                    if ($LASTEXITCODE) { throw 'Cannot stage speech edge test' }
                                }
                                if ($MatchOnset) {
                                    & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_coincidence.py" $snapshot
                                    if ($LASTEXITCODE) { throw 'Cannot stage token timing' }
                                }
                            }
                        }
                    }
                }
            }
        }
        if ($Recovery) {
            $recoveryArgs = @()
            if ($Recovery -eq 'music') { $recoveryArgs += '--apply-music' }
            & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_music/stage_recovery.py" $snapshot @recoveryArgs
            if ($LASTEXITCODE) { throw 'Cannot stage recovery' }
            if ($Tempo) {
                $tempoArgs = @()
                if ($Tempo -eq 'music') { $tempoArgs += '--apply-music' }
                & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_music/stage_tempo.py" $snapshot @tempoArgs
                if ($LASTEXITCODE) { throw 'Cannot stage tempo verification' }
                if ($Peer) {
                    $peerArgs = @()
                    if ($Peer -eq 'music') { $peerArgs += '--apply-music' }
                    & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_music/stage_peer.py" $snapshot @peerArgs
                    if ($LASTEXITCODE) { throw 'Cannot stage peer verification' }
                }
            }
        }
        if ($RivalVeto) {
            & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_music/stage_rival.py" $snapshot
            if ($LASTEXITCODE) { throw 'Cannot stage rival veto' }
        }
        Set-StudyLiteral 'app/src/main/assets/r4.sha256' '757c0432dcffd92990d75f9c87b5eae5e9ec83a1405f3fcddf4ec1ff7dc36cbd' $JoinerSha
        Set-StudyLiteral 'tools/emulator-common.ps1' "'com.signapse.drive.lab'" "'$id'"
        Set-StudyLiteral 'tools/emulator-common.ps1' '$pkg/.LabActivity' '$pkg/com.signapse.drive.lab.LabActivity'
        Set-StudyLiteral 'tools/emulator-common.ps1' 'git -C $repo' 'git -C $origin'
        Set-StudyLiteral 'tools/emulator-test.ps1' 'elseif ($Cabin) { "$Lab/cabin-r4/$name" }' 'elseif ($name -eq "r4-joiner.onnx") { "$repo/weights/$name" } elseif ($Cabin) { "$Lab/cabin-r4/$name" }'
        # File replay only. No launcher, microphone, overlay or other app permission.
        @'
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <application android:allowBackup="false" android:label="Drive M1 Study" android:theme="@android:style/Theme.Material.NoActionBar">
    <activity android:name="com.signapse.drive.lab.LabActivity" android:exported="true" />
  </application>
</manifest>
'@ | Set-Content "$snapshot/app/src/main/AndroidManifest.xml"
        if ($WakeMemory) {
            if ($WakeMemory -in 'mapped','background','pages') {
                Copy-Item "$Lab/research-memory-v7/wake.ort" "$snapshot/weights/wake.ort"
            }
            if ($WakeMemory -eq 'external') {
                Copy-Item "$Lab/research-memory-v7/wake.onnx","$Lab/research-memory-v7/wake.bin" "$snapshot/weights"
            }
            if ($WakeMemory -in 'pages','layout') {
                $modelBytes = 70210488
                if ($WakeMemory -eq 'layout') {
                    $flags = Invoke-DriveAdb shell "grep -m1 flags /proc/cpuinfo"
                    if ($flags -notmatch '\bavx\b' -or $flags -match 'avx512') { throw 'Wrong x86 vector layout' }
                    Copy-Item "$Lab/research-memory-v8/layout.ort" "$snapshot/weights/wake.ort"
                    $modelBytes = 70211064
                }
                if ((Get-Item "$snapshot/weights/wake.ort").Length -ne $modelBytes) { throw 'Wrong model length' }
                $compiler = "$Lab/research-memory-v7/compiler/ziglang/zig.exe"
                # Link against the emulator ABI. Never bundle libc in the APK.
                $libc = "$Lab/research-memory-v7/libc.so"
                $systemLib = '/apex/com.android.runtime/lib64/bionic/libc.so'
                $systemHash = 'a2be19723153d464951803a80ee7296ac250315522c57c7f574c7cec58762da9'
                if ((Invoke-DriveAdb shell getprop ro.product.cpu.abi) -ne 'x86_64' -or
                    (Invoke-DriveAdb shell getprop ro.build.version.sdk) -ne '33' -or
                    ((Invoke-DriveAdb shell sha256sum $systemLib) -split '\s+')[0] -ne $systemHash) {
                    throw 'Expected verified x86_64 API 33 Lab ABI'
                }
                if (!(Test-Path -LiteralPath $libc)) {
                    $tempLib = "/tmp/m1-abi-$([guid]::NewGuid().ToString('N')).so"
                    try {
                        Invoke-DriveAdb pull $systemLib $tempLib
                        docker cp "${container}:$tempLib" $libc
                        if ($LASTEXITCODE) { throw 'Cannot obtain emulator ABI' }
                    } finally { Invoke-DriveCompose exec -T --user 0 android rm -f $tempLib }
                }
                if ((Get-FileHash $libc).Hash -ne $systemHash) { throw 'Unexpected local libc' }
                $jni = "$snapshot/app/src/emulator/jniLibs/x86_64"
                New-Item -ItemType Directory -Path $jni -Force | Out-Null
                & $compiler cc -target x86_64-linux-android -O2 -fPIC -shared -nostdlib -fno-builtin -fno-sanitize=all "-DMODEL_BYTES=$($modelBytes)UL" `
                    ('-DSTUDY="'+$id+'"') '-Wl,-soname,libwakewindow.so' '-Wl,--no-undefined' -o "$jni/libwakewindow.so" "$origin/tools/m1_wake/window.c" $libc
                if ($LASTEXITCODE) { throw 'Cannot build model page helper' }
            }
            & "$Lab/venv/Scripts/python.exe" "$origin/tools/m1_wake/stage_memory.py" $snapshot $WakeMemory
            if ($LASTEXITCODE) { throw 'Cannot stage wake memory experiment' }
        }
        function Get-StudyPin([string]$Name) { (Get-FileHash -LiteralPath "$Lab/$Name").Hash.ToLowerInvariant() }
        $oldSdk = $env:ANDROID_HOME
        if (!$oldSdk -and !$env:ANDROID_SDK_ROOT) { $env:ANDROID_HOME = "$env:LOCALAPPDATA/BS12-Tools/drive-sdk" }
        $encoderArgs = @()
        if ($Cold) {
            $ortSha = Get-StudyPin 'r4.ort'
            if ($ortSha -ne 'ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81' -or
                (Get-StudyPin 'r4-extended.onnx') -ne '349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734') {
                throw 'Expected the two R4 Extended exports'
            }
            $encoderArgs += "-PcabinOrtSha256=$ortSha"
        }
        if ($TemporalSha) { $encoderArgs += "-PviEncoderSha256=$(Get-StudyPin 'extended.onnx')" }
        Push-Location $snapshot
        try {
            ./gradlew.bat --offline --no-daemon --max-workers=1 '-Dorg.gradle.jvmargs=-Xmx512m -Dfile.encoding=UTF-8' `
                '-Pkotlin.compiler.execution.strategy=in-process' '-PdisableAsrArena=true' `
                "-PmusicVerifierSha256=$(Get-StudyPin 'music-veto.f32')" "-PmusicBedSha256=$(Get-StudyPin 'music-veto-bed.f32')" `
                "-PcabinEncoderSha256=$(Get-StudyPin 'r4-extended.onnx')" "-PwakePrefixSha256=$(Get-StudyPin 'prefix/wake-prefix.f32')" `
                @encoderArgs :app:assembleEmulator
            if ($LASTEXITCODE) { throw 'Isolated build failed' }
        } finally { Pop-Location; $env:ANDROID_HOME = $oldSdk }
    }
    $apk = "$snapshot/app/build/outputs/apk/emulator/app-emulator.apk"
    $xml = [xml](Get-Content "$snapshot/app/build/intermediates/merged_manifests/emulator/processEmulatorManifest/AndroidManifest.xml" -Raw)
    if ($xml.manifest.package -ne $id -or $xml.SelectNodes('//uses-permission').Count -or
        (Get-FileHash "$snapshot/weights/r4-joiner.onnx").Hash -ne $JoinerSha) { throw 'Unexpected study APK or assets' }
    if ($TemporalSha -and (Get-FileHash "$snapshot/weights/temporal.f32").Hash -ne $TemporalSha) { throw 'Changed CNN' }
    if ($RemoveStudy) {
        $installed = Invoke-DriveAdb shell "sha256sum `$(pm path $id | head -n 1 | cut -d: -f2)"
        if (($installed -split '\s+')[0] -ne (Get-FileHash $apk).Hash) { throw 'Unexpected installed APK' }
        Invoke-DriveAdb uninstall $id
        return
    }
    if ($Build -or $ReinstallApkSha) {
        if ($ReinstallApkSha -and (Get-FileHash -LiteralPath $apk).Hash -ne $ReinstallApkSha) {
            throw 'Unexpected study APK digest'
        }
        if ((Invoke-DriveAdb shell pm list packages $id) -contains "package:$id") { throw 'Study package already installed' }
        $tmp = "/tmp/m1-$([guid]::NewGuid().ToString('N')).apk"
        try {
            Copy-DriveFile $apk $tmp
            Invoke-DriveAdb install $tmp
        } finally { Invoke-DriveCompose exec -T --user 0 android rm -f $tmp }
    }
    function Get-StudyRoute([string]$Fixture) {
        if ($Fixture -like 'wake*') { return 'PREFIX' }
        if ($Fixture -like 'vnslu/*') { return 'speech' }
        if ($Fixture -like 'room/*') { return 'room' }
        if ($Fixture -match '^vkyc/track[34]') { return 'fourth' }
        return 'BACKGROUND'
    }
    if (!$Sets -and !$Block) { return }
    $route = if ($Sets) { Get-StudyRoute $Sets[0] }
    foreach ($set in $Sets) {
        if ((Get-StudyRoute $set) -ne $route) { throw 'Use one fixture family per replay' }
    }
    $profile = if ($route -in 'PREFIX','speech') { 'PREFIX' } else { 'BACKGROUND' }
    try {
        if ($wasAsleep) {
            Invoke-DriveAdb shell input keyevent KEYCODE_WAKEUP
            Start-Sleep -Seconds 2
        }
        if ($Block) {
            $singleBlock = $Block
            $group = switch -Regex ($Block) {
                '^humandev' { 'HumanDev'; break }
                '^human' { 'Human'; break }
                '^stress$' { 'Stress'; break }
                '^low.*2$' { 'Loud2'; break }
                '^low' { 'Loud'; break }
                default { 'All' }
            }
            $streamFolder = $work
            $streamLab = $Lab
            if ($CarNoise) {
                $streamLab = "$Lab/research-data-v8/$CarSource-$CarNoise"
                $streamFolder = "$work/$CarSource-$CarNoise"
                [void][IO.Directory]::CreateDirectory($streamFolder)
            }
            if ($TraceWake) {
                $streamFolder = "$work/trace"
                [void][IO.Directory]::CreateDirectory($streamFolder)
            }
            & "$snapshot/tools/emulator-stream.ps1" -Lab $streamLab -Output "$streamFolder/$Block.csv" -Group $group `
                -KeepSeconds 5 -BandCheck -OnsetCheck -Optimized -Resume:$Resume -TraceMemory:$TraceWake
            return
        }
        if ($Cold) {
            $models = switch ($Cold) {
                'paired' { 'vi-r4-opt'; 'vi-r4-ort' }
                'ort' { 'vi-r4-ort' }
                'onnx' { 'vi-r4-opt' }
            }
            & "$snapshot/tools/emulator-pipeline.ps1" -Lab $Lab -Output "$work/cold-$Cold-$route" `
                -Sets $Sets -Models $models -Profiles $profile -Threads 1 -Resume:$Resume -HostCounters -Repeats $Repeats
            return
        }
        & "$snapshot/tools/emulator-pipeline.ps1" -Lab $Lab -Output "$work/results-$JoinerSha-$route" `
            -Sets $Sets -Models vi-r4-opt -Profiles $profile -Threads 1 -Resume:$Resume
    } finally {
        Invoke-DriveAdb shell am force-stop $id
        if ($wasAsleep) { Invoke-DriveAdb shell input keyevent KEYCODE_SLEEP }
    }
}
