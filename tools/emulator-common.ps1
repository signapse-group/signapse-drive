$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$composeFile = Join-Path $repo 'emulator/docker-compose.yml'
$pkg = 'com.signapse.drive.lab'

function Invoke-DriveCompose {
    docker compose -f $composeFile @args
    if ($LASTEXITCODE) { throw "Compose failed: $($args[0])" }
}

function Get-DriveContainer {
    $id = Invoke-DriveCompose ps -q android
    if (!$id) { throw 'Start the emulator first.' }
    return $id
}

function Invoke-DriveAdb {
    docker exec $container adb -e @args
    if ($LASTEXITCODE) { throw "Emulator ADB failed: $($args[0])" }
}

function Copy-DriveFile($Source, $Destination) {
    docker cp $Source "${container}:$Destination"
    if ($LASTEXITCODE) { throw "Cannot copy $Source" }
}

function Start-DriveActivity {
    $result = Invoke-DriveAdb shell am start -S -W -n "$pkg/.LabActivity"
    if ($result -notcontains 'Status: ok') { throw ($result -join ' ') }
    Start-Sleep -Seconds 1
    Invoke-DriveAdb shell pidof $pkg | Out-Null
    if (!(Invoke-DriveAdb shell dumpsys activity activities | Select-String "mResumedActivity.*$pkg/|topResumedActivity.*$pkg/")) {
        throw 'LabActivity is not in the foreground.'
    }
    Write-Host 'Signapse Drive Lab running at http://localhost:6080/?autoconnect=true&resize=scale'
}
