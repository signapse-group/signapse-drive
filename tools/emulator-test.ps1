param([string]$Lab, [string]$Clips)
. "$PSScriptRoot/emulator-common.ps1"
$container = Get-DriveContainer
if (!$Lab) {
    if ($Clips) { throw 'Specify -Lab for the model directory.' }
    Start-DriveActivity
    return
}
# Use the existing M1 fixture layout. Never write to physical-device reports.
$files = foreach ($pin in Get-Content "$repo/app/src/main/assets/models.sha256") {
    $hash, $name = $pin -split '  '
    if ($name -match '^(tiny|base)-') { continue }
    $path = if ($name -eq 'silero.onnx') { "$Lab/$name" }
            else { "$Lab/sherpa-onnx-zipformer-vi-int8-2025-04-20/$name" }
    if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "Bad hash: $name" }
    Get-Item -LiteralPath $path
}
if (!$Clips) { $Clips = Join-Path $Lab 'clips' }
$files += 0..10 | ForEach-Object { Get-Item -LiteralPath "$Clips/$_.wav" }
Invoke-DriveAdb shell am force-stop $pkg
Invoke-DriveAdb shell run-as $pkg mkdir -p files
$tmp = "drive-$([guid]::NewGuid().ToString('N'))"
try {
    foreach ($file in $files) {
        Copy-DriveFile $file.FullName "/home/androidusr/$tmp"
        Invoke-DriveAdb push "/home/androidusr/$tmp" "/data/local/tmp/$tmp" | Out-Null
        Invoke-DriveAdb shell "run-as $pkg sh -c 'umask 077; cat > files/$($file.Name)' < /data/local/tmp/$tmp"
    }
} finally {
    docker exec $container rm -f "/home/androidusr/$tmp"
    Invoke-DriveAdb shell rm -f "/data/local/tmp/$tmp"
}
Invoke-DriveAdb shell "run-as $pkg sh -c 'rm -f files/report && echo vi 1 > files/batch'"
Start-DriveActivity
$deadline = (Get-Date).AddMinutes(3)
do {
    Start-Sleep 1
    $report = Invoke-DriveAdb shell "run-as $pkg sh -c 'if test -f files/report; then cat files/report; fi'"
    if ((Get-Date) -gt $deadline) { throw 'Benchmark timed out' }
    Invoke-DriveAdb shell pidof $pkg | Out-Null
} until ($report)
$report
if (@($report)[0] -notlike 'model=vi threads=1 *' -or @($report -like 'id=*').Count -ne 7 -or
    @($report -like 'wakeId=*').Count -ne 10) { throw 'Incomplete Zipformer or wake probe report' }
Write-Host "Completed. Classification matches: $(@($report -like 'id=*match=true*').Count)/7"
