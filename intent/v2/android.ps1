$ErrorActionPreference='Stop'
. "$PSScriptRoot/../../tools/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Intent VI v2/android' -Task {
    $container=Get-DriveContainer
    $api=Invoke-DriveAdb shell getprop ro.build.version.sdk
    $abi=Invoke-DriveAdb shell getprop ro.product.cpu.abi
    if ($api.Trim() -ne '33' -or $abi.Trim() -ne 'x86_64') { throw 'Expected API 33 x86_64' }
    $sdk=$env:ANDROID_HOME ?? $env:ANDROID_SDK_ROOT ?? "$env:LOCALAPPDATA/BS12-Tools/drive-sdk"
    $android="$sdk/platforms/android-35/android.jar"
    $lib=(Get-ChildItem "$HOME/.gradle/wrapper/dists/gradle-8.11.1-bin/*/gradle-8.11.1/lib/kotlin-compiler-embeddable-*.jar" | Select-Object -First 1).Directory.FullName
    $stdlib="$lib/kotlin-stdlib-2.0.20.jar"
    $id="drivevi"+[guid]::NewGuid().ToString('N')
    $work=(New-Item -ItemType Directory -Path "$env:TEMP/$id").FullName
    $dest="/data/local/tmp/$id"
    & java -cp "$lib/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-reflect -no-stdlib -cp "$stdlib;$android" -jvm-target 1.8 -d "$work/bench.jar" "$PSScriptRoot/IntentVi.kt" "$PSScriptRoot/Bench.kt"
    if ($LASTEXITCODE) { throw 'Kotlin compile failed' }
    & "$sdk/build-tools/35.0.0/d8.bat" --thread-count 4 --min-api 33 --lib $android --output "$work/code.zip" "$work/bench.jar" $stdlib
    if ($LASTEXITCODE) { throw 'd8 failed' }
    & jar uf "$work/code.zip" -C "$PSScriptRoot/../bridge/resources" drive-slots.weights
    if ($LASTEXITCODE) { throw 'Adding slot weights failed' }
    Invoke-DriveAdb shell mkdir -p "$dest/v1" "$dest/v2"
    foreach($file in 'code.zip','cases.csv','v1/svm.json','v1/svm.f32','v2/svm.json','v2/svm.f32'){
        $src=switch -Regex ($file){
            '^code' {"$work/$file"}
            '^cases' {"$PSScriptRoot/$file"}
            '^v1/' {"$PSScriptRoot/../models/"+$file.Substring(3)}
            '^v2/' {"$PSScriptRoot/models/"+$file.Substring(3)}
        }
        Copy-DriveFile $src "/tmp/$id-file"
        Invoke-DriveAdb push "/tmp/$id-file" "$dest/$file"
    }
    $timings=Invoke-DriveAdb shell "CLASSPATH=$dest/code.zip app_process /system/bin com.signapse.drive.intent.BenchKt $dest"
    $timings
    $results=Invoke-DriveAdb shell cat "$dest/android.csv"
    if ($results.Count -ne 1+2*(Get-Content "$PSScriptRoot/cases.csv").Count) { throw 'Incomplete Android results' }
    $results | Set-Content "$PSScriptRoot/android.csv" -Encoding utf8
    @('model,load_ms,p50_us,p95_us,process_pss_kib,matched')+$timings | Set-Content "$PSScriptRoot/android-time.csv"
    Invoke-DriveAdb shell rm -r $dest
    docker exec -u 0 $container rm "/tmp/$id-file"
}
