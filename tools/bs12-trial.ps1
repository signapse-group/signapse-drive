# PS7. Self-contained TinyASR or isolated R4 control, lab audio staged only for the emulator.
param([string]$Lab=(Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'),
      [switch]$R4Control,[switch]$Build,[switch]$DockerTest,[switch]$Integration,[switch]$KeepInstalled)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'BS12 internal trial' -Task {
    if (!$Build -and !$DockerTest) { throw 'Select -Build and/or -DockerTest' }
    $package=if($R4Control){'com.signapse.drive.r4control'}else{'com.signapse.drive.bs12test'}
    $buildDir=if($R4Control){"$repo/build/r4-control"}else{"$repo/app/build"}
    $engine=if($R4Control){'R4'}else{'TinyASR'}
    $count=if($R4Control){12}else{9}
    if($R4Control -and $Integration){throw 'Integration probes target the main package only'}
    $ns='com.signapse.drive.lab'
    $target=Join-Path $repo 'build/bs12'
    [void][IO.Directory]::CreateDirectory($target)
    if (!$env:ANDROID_HOME) { $env:ANDROID_HOME=Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-sdk' }
    if (!$env:JAVA_HOME) {
        $jdk=Get-Item "$HOME/.jdks/*21*/bin/java.exe"|Select-Object -First 1
        $env:JAVA_HOME=$jdk.Directory.Parent.FullName
    }
    $sdk="$env:ANDROID_HOME/build-tools/35.0.0"
    if ($Build) {
        Push-Location $repo
        try {
            ./gradlew.bat --project-cache-dir "$repo/.gradle/drive-$engine" --offline --no-daemon --max-workers=1 '-Dorg.gradle.jvmargs=-Xmx1024m -Dfile.encoding=UTF-8' `
                '-Pkotlin.compiler.execution.strategy=in-process' "-PtrialLab=$Lab" "-Pr4Control=$($R4Control.IsPresent.ToString().ToLowerInvariant())" `
                :app:assembleTrial :app:assembleTrialEmulator :app:testTrialUnitTest :app:lintTrial
            if ($LASTEXITCODE) { throw 'Trial build failed' }
        } finally { Pop-Location }
    }
    $pinMap=@{}
    foreach($type in 'trial','trialEmulator') {
        if(!$R4Control -and $type -eq 'trialEmulator'){$package='com.signapse.drive.tinytest'}
        $apk="$buildDir/outputs/apk/$type/app-$type.apk"
        $abi=if($type -eq 'trial'){'arm64-v8a'}else{'x86_64'}
        $xml=[xml](Get-Content "$buildDir/intermediates/merged_manifests/$type/process${type}Manifest/AndroidManifest.xml" -Raw)
        if($xml.manifest.package -ne $package -or ($xml.SelectNodes('//uses-permission')|Where-Object { $_.GetAttribute('name','http://schemas.android.com/apk/res/android') -eq 'android.permission.INTERNET' })){throw 'Unexpected application or network permission'}
        if($xml.SelectNodes('//instrumentation').Count -ne (3 * [int]($type -eq 'trialEmulator'))){throw 'Wrong instrumentation'}
        & "$sdk/apksigner.bat" verify --print-certs $apk
        if($LASTEXITCODE){throw 'Invalid signing certificate'}
        $archive=[IO.Compression.ZipFile]::OpenRead($apk)
        try {
            $entries=$archive.Entries.FullName
            $abis=@($entries|Where-Object {$_ -like 'lib/*'}|ForEach-Object {($_ -split '/')[1]}|Sort-Object -Unique)
            if($abis.Count -ne 1 -or $abis[0] -ne $abi -or ($entries -match '\.(wav|pcm|mp3|zip|ref|flac)$')){throw 'Unexpected ABI or samples'}
            $pins=@{}
            foreach($item in ($archive.Entries|Where-Object FullName -like 'assets/r/*')){
                $data=$item.Open()
                try {$pins[$item.Name]=[Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($data))}
                finally {$data.Dispose()}
            }
            if(($entries -contains "lib/$abi/libdrive_tiny.so") -eq $R4Control.IsPresent -or $pins.ContainsKey("vi-tdt.tzf") -eq $R4Control.IsPresent -or $pins.Count -ne $count){throw 'Wrong engine assets'}
            if($type -eq 'trial'){$pinMap=$pins}
            foreach($key in $pins.Keys){if($pinMap[$key] -ne $pins[$key]){throw "Different trial model: $key"}}
        } finally {$archive.Dispose()}
        $hash=(Get-FileHash $apk).Hash
        Write-Host "$abi $hash"
        if ($type -eq 'trial') {
            $name="Signapse-Drive-BS12-$engine-$($hash.Substring(0,10)).apk"
            Copy-Item -LiteralPath $apk -Destination "$target/$name"
            "$hash  $name"|Set-Content "$target/$name.sha256" -Encoding ascii
        }
    }
    if (!$DockerTest) { return }
    $container=Get-DriveContainer
    if ((Invoke-DriveAdb shell getprop ro.build.version.sdk) -ne '33' -or (Invoke-DriveAdb shell getprop ro.product.cpu.abi) -ne 'x86_64'){throw 'Need API 33 x86_64'}
    function Get-TrialHash {
        $path=Invoke-DriveAdb shell pm path $package
        if($path -notmatch '^package:/data/app/\S+/base.apk$'){throw 'Unexpected trial path'}
        return ((Invoke-DriveAdb shell sha256sum $path.Substring(8)) -split '\s+')[0]
    }
    $existing=(Invoke-DriveAdb shell pm list packages $package) -contains "package:$package"
    if($existing -and (Get-TrialHash) -ne $hash){throw 'Other trial already installed. Preserve it.'}
    $id="trial-$([guid]::NewGuid().ToString('N'))"
    $temp="/home/androidusr/$id"
    $remote="/data/local/tmp/$id"
    $packed=Join-Path $env:TEMP "$id.tar"
    $asleep=Invoke-DriveAdb shell dumpsys power |Select-String 'mWakefulness=Asleep'
    $created=$false
    try {
        if(!$existing){
            Copy-DriveFile $apk "$temp.apk"
            $install=Invoke-DriveAdb install "$temp.apk"
            if($install -notcontains 'Success'){throw "Install failed: $install"}
            $created=$true
        }
        if((Get-TrialHash) -ne $hash){throw 'Installed APK differs'}
        if($asleep){Invoke-DriveAdb shell input keyevent KEYCODE_WAKEUP;Start-Sleep -Seconds 2}
        function Open-Trial {
            $launch=Invoke-DriveAdb shell am start -S -W -n "$package/$ns.TrialActivity"
            if($launch -notcontains 'Status: ok'){throw "Launch failed: $launch"}
            foreach($attempt in 1..45){
                if(Invoke-DriveAdb shell dumpsys activity activities |Select-String "mResumedActivity.*$package/$ns.DriveActivity|topResumedActivity.*$package/$ns.DriveActivity"){return}
                Start-Sleep -Seconds 1
            }
            throw 'Trial could not open DriveActivity'
        }
        Open-Trial
        $result=Invoke-DriveAdb shell "run-as $package sh -c 'cd files && sha256sum $($pins.Keys -join ' ')'"
        foreach($line in $result){
            $digest,$asset=$line -split '\s+'
            if($digest -ne $pins[$asset]){throw 'Private models mismatch'}
        }
        if(@($result).Count -ne $count){throw 'Incomplete private models'}
        $report=@()
        foreach($kind in 'clips','neural/clips'){
            $entries=0..10|ForEach-Object {"$_.wav"}
            tar -cf $packed -C "$Lab/$kind" @entries
            if($LASTEXITCODE){throw 'Missing synthetic clips'}
            Copy-DriveFile $packed $temp
            Invoke-DriveAdb push $temp $remote|Out-Null
            Invoke-DriveAdb shell "run-as $package sh -c 'umask 077; mkdir -p files/trial-fixtures && cd files/trial-fixtures && tar -xf -' < $remote"
            $output=Invoke-DriveAdb shell am instrument -w "$package/$ns.TrialProbe"
            $output|Write-Host
            if(($output -join " ") -notmatch "engine=$engine\b"){throw 'Unexpected trial engine'}
            if($output -notcontains 'INSTRUMENTATION_CODE: -1' -and !($output -match 'decisions=.*WRONG_')){throw 'Trial probe failed'}
            $decisions=($output|Where-Object {$_ -like '*decisions=*'}) -replace '^.*decisions=',''
            $distances=($output|Where-Object {$_ -like '*distances=*'}) -replace '^.*distances=',''
            if(($decisions -split ',').Count -ne 7 -or ($distances -split ',').Count -ne 10){throw 'Incomplete results'}
            $report+=[pscustomobject]@{suite=$kind;apk=$hash;decisions=$decisions;distances=$distances}
        }
        $report|Export-Csv "$target/smoke-$engine.csv"
        if ($report.decisions -match "WRONG_") {throw "Wrong acceptance in $engine simulation. See smoke-$engine.csv"}
        if ($Integration) {
            # Both probes read only synthetic Piper fixtures from the last replay.
            $paths=($entries -join " ")
            $check=Invoke-DriveAdb shell "run-as $package sh -c 'cd files && for f in $paths; do if [ -e `$f ]; then echo occupied; fi; done'"
            if ($check) { throw 'Keep existing private fixtures' }
            try {
                Invoke-DriveAdb shell "run-as $package sh -c 'cd files && cp trial-fixtures/*.wav .'"
                & "$PSScriptRoot/emulator-m3.ps1" -TrialEmulator
                & "$PSScriptRoot/emulator-m4.ps1" -TrialEmulator
            } finally {
                Invoke-DriveAdb shell "run-as $package sh -c 'cd files && rm -f $paths'"
            }
        }
        Open-Trial
    } finally {
        if(Test-Path $packed){Remove-Item -LiteralPath $packed}
        Invoke-DriveAdb shell rm -f $remote
        Invoke-DriveCompose exec -T --user 0 android rm -f $temp "$temp.apk"
        if(($existing -or $created) -and (Get-TrialHash) -eq $hash){
            Invoke-DriveAdb shell "run-as $package sh -c 'rm -f files/trial-fixtures/*.wav'"
            if($created -and !$KeepInstalled){Invoke-DriveAdb uninstall $package}
        }
        if($asleep){Invoke-DriveAdb shell input keyevent KEYCODE_SLEEP}
    }
}
