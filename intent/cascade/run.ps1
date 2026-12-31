$ErrorActionPreference='Stop'
. "$PSScriptRoot/../../tools/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Intent VI cascade/run' -Task {
    $container=Get-DriveContainer
    $api=Invoke-DriveAdb shell getprop ro.build.version.sdk
    $abi=Invoke-DriveAdb shell getprop ro.product.cpu.abi
    if ($api.Trim() -ne '33' -or $abi.Trim() -ne 'x86_64') { throw 'Expected API 33 x86_64' }
    $sdk=$env:ANDROID_HOME ?? $env:ANDROID_SDK_ROOT ?? "$env:LOCALAPPDATA/BS12-Tools/drive-sdk"
    $android="$sdk/platforms/android-35/android.jar"
    $lib=(Get-ChildItem "$HOME/.gradle/wrapper/dists/gradle-8.11.1-bin/*/gradle-8.11.1/lib/kotlin-compiler-embeddable-*.jar" | Select-Object -First 1).Directory.FullName
    $stdlib="$lib/kotlin-stdlib-2.0.20.jar"
    $id="drivecascade"+[guid]::NewGuid().ToString('N')
    $work=(New-Item -ItemType Directory -Path "$env:TEMP/$id").FullName
    $dest="/data/local/tmp/$id"
    & java -cp "$lib/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-reflect -no-stdlib -cp "$stdlib;$android" -jvm-target 1.8 -d "$work/bench.jar" "$PSScriptRoot/../v2/IntentVi.kt" "$PSScriptRoot/../v3/Fusion.kt" "$PSScriptRoot/Cascade.kt" "$PSScriptRoot/Measure.kt"
    if ($LASTEXITCODE) { throw 'Kotlin compile failed' }
    & "$sdk/build-tools/35.0.0/d8.bat" --thread-count 4 --min-api 33 --lib $android --output "$work/code.zip" "$work/bench.jar" $stdlib
    if ($LASTEXITCODE) { throw 'd8 failed' }
    & jar uf "$work/code.zip" -C "$PSScriptRoot/../bridge/resources" drive-slots.weights
    if ($LASTEXITCODE) { throw 'Adding slot weights failed' }
    $containerFile = "/tmp/$id-file"
    Invoke-DriveAdb shell mkdir $dest
    try {
        foreach ($file in 'code.zip','cases.csv','svm.json','svm.f32','ft.json','ft.f32') {
            $source = switch ($file) {
                'code.zip' { "$work/code.zip" }
                'cases.csv' { "$PSScriptRoot/../v3/cases.csv" }
                default { "$PSScriptRoot/../v3/models/$file" }
            }
            Copy-DriveFile $source $containerFile
            Invoke-DriveAdb push $containerFile "$dest/$file"
        }
        $header='mode,round,n,load_ms,first_ms,first_fallback_ms,p50_us,p95_us,p99_us,thread_us,process_us,base_kib,loaded_kib,warm_kib,active_kib,settled_kib,peak_rss_kib'
        $records=@($header)
        foreach ($round in 0..5) {
            $order=if ($round%2) {'cascade','hybrid'} else {'hybrid','cascade'}
            foreach ($mode in $order){
                $row=Invoke-DriveAdb shell "CLASSPATH=$dest/code.zip app_process /system/bin com.signapse.drive.intent.MeasureKt $dest $mode $round"
                if ($row -notmatch "^$mode,$round,6144,") {throw "Bad benchmark output $row"}
                $records+=$row
                Write-Host $row
            }
        }
        foreach ($mode in 'hybrid','cascade'){
            $results=Invoke-DriveAdb shell cat "$dest/$mode.csv"
            if ($results.Count -ne 846) {throw "Missing results for $mode"}
            $results | Set-Content "$PSScriptRoot/$mode.csv" -Encoding utf8
        }
        $records | Set-Content "$PSScriptRoot/runs.csv" -Encoding utf8
    } finally {
        Invoke-DriveAdb shell rm -r $dest
        docker exec -u 0 $container rm $containerFile
    }
}
