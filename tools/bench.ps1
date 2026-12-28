param(
    [Parameter(Mandatory)][string]$Lab,
    [string]$Adb = "$env:LOCALAPPDATA\BS12-Tools\tools\platform-tools\adb.exe",
    [switch]$Stage,
    [switch]$ClipsOnly,
    [ValidateSet('tiny','base','vi')][string[]]$Models = @('tiny','base','vi'),
    [ValidateRange(1,2)][int[]]$Threads = @(1,2)
)
$ErrorActionPreference = 'Stop'
$bsTransport = $null
foreach ($line in (& $Adb devices -l)) {
    if ($line -notmatch '^\S+\s+device\s+.*model:DSB_0230\b.*transport_id:(\d+)') { continue }
    $candidate = $Matches[1]
    if ((& $Adb -t $candidate shell getprop ro.serialno) -eq '77d3be71') {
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
$pkg = 'com.signapse.drive.lab'
if ($Stage -and $ClipsOnly) { throw 'Use -Stage or -ClipsOnly' }
$files = @()
if ($Stage) {
    $apk = "$PSScriptRoot/../app/build/outputs/apk/debug/app-debug.apk"
    Invoke-BoxCommand install -r $apk
    Invoke-BoxCommand shell "run-as $pkg mkdir -p files"
    $files = foreach ($pin in (Get-Content "$PSScriptRoot/../app/src/main/assets/models.sha256")) {
        $hash, $name = $pin -split '  '
        $path = if ($name -eq 'silero.onnx') { "$Lab/$name" } elseif ($name -match '^(tiny|base)-') {
            if ($Matches[1] -notin $Models) { continue }
            "$Lab/sherpa-onnx-whisper-$($Matches[1])/$name"
        } else {
            if ('vi' -notin $Models) { continue }
            "$Lab/sherpa-onnx-zipformer-vi-int8-2025-04-20/$name"
        }
        if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "Bad hash $name" }
        Get-Item -LiteralPath $path
    }
}
if ($Stage -or $ClipsOnly) {
    $files += 0..10 | ForEach-Object { Get-Item -LiteralPath "$Lab/clips/$_.wav" }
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
foreach ($model in $Models) {
    foreach ($count in $Threads) {
        Invoke-BoxCommand shell "am force-stop $pkg"
        Invoke-BoxCommand shell "run-as $pkg sh -c 'rm -f files/report && echo $model $count > files/batch'"
        Invoke-BoxCommand shell "am start -W -n $pkg/.LabActivity" | Out-Null
        $deadline = (Get-Date).AddMinutes(3)
        do {
            Start-Sleep -Seconds 1
            $report = Invoke-BoxCommand shell "run-as $pkg sh -c 'if test -f files/report; then cat files/report; fi'"
            if ((Get-Date) -gt $deadline) { throw 'No result in 3 minutes' }
            if (!$report -and !(Invoke-BoxCommand shell "pidof $pkg || true")) { throw 'Lab process exited' }
        } until ($report)
        $report
        if ($report[0] -notlike "model=$model threads=$count *" -or @($report -like 'id=*').Count -ne 7) {
            throw 'Incomplete batch'
        }
        $report | Set-Content "$Lab/$model-$count.txt" -Encoding utf8
    }
}
