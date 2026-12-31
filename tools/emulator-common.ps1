$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot
$composeFile = Join-Path $repo 'emulator/docker-compose.yml'
$pkg = 'com.signapse.drive.lab'

function Invoke-DriveExclusive {
    param(
        [Parameter(Mandatory)][string]$Owner,
        [Parameter(Mandatory)][scriptblock]$Task,
        [ValidateRange(0,86400)][int]$WaitSeconds = 3600
    )
    # Compose uses the same project across worktrees. A named mutex is also
    # reentrant for nested scripts on this PowerShell thread (load -> test).
    $gate = [Threading.Mutex]::new($false, 'Signapse.Drive.DockerAndroid.v1')
    $held = $false
    try {
        try {
            $held = $gate.WaitOne(0)
            if (!$held -and $WaitSeconds) {
                Write-Host "[Docker Android] $Owner (PID $PID) waiting for the current run to finish."
                $timer = [Diagnostics.Stopwatch]::StartNew()
                while (!$held -and $timer.Elapsed.TotalSeconds -lt $WaitSeconds) {
                    $held = $gate.WaitOne(250)
                }
            }
        } catch [Threading.AbandonedMutexException] {
            # WaitOne grants ownership when the former owner exits unexpectedly.
            $held = $true
            Write-Warning 'The previous Docker Android runner exited unexpectedly. Discard its partial results.'
        }
        if (!$held) { throw "Docker Android busy. $Owner waited $WaitSeconds s. No task started." }
        Write-Verbose "[Docker Android] $Owner (PID $PID) acquired the lock."
        & $Task
    } finally {
        try {
            if ($held) { $gate.ReleaseMutex() }
        } finally { $gate.Dispose() }
    }
}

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
    # Android sh treats carriage returns from Windows multiline strings as input.
    if ($args.Count -eq 2 -and $args[0] -eq 'shell') {
        $args[1] = $args[1].Replace("`r`n", "`n")
    }
    docker exec $container adb -e @args
    if ($LASTEXITCODE) { throw "Emulator ADB failed: $($args[0])" }
}

function Copy-DriveFile($Source, $Destination) {
    docker cp $Source "${container}:$Destination"
    if ($LASTEXITCODE) { throw "Cannot copy $Source" }
}

function Get-DriveBuild {
    param([switch]$TrialEmulator)
    # Called only from a runner holding the shared lock.
    $variant = if ($TrialEmulator) { "trialEmulator" } else { "emulator" }
    $apk = (Get-FileHash -LiteralPath "$repo/app/build/outputs/apk/$variant/app-$variant.apk").Hash
    $info = @(Invoke-DriveAdb shell "getprop ro.build.version.sdk; getprop ro.product.cpu.abi; getprop ro.build.display.id; sha256sum `$(pm path $pkg | head -n 1 | cut -d: -f2)")
    if ($info.Count -ne 4 -or $info[0] -ne '33' -or $info[1] -ne 'x86_64' -or
        ($info[3] -split '\s+')[0] -ne $apk) { throw 'Expected API 33 x86_64 with the current Lab APK.' }
    $revision = git -C $repo rev-parse HEAD
    if ($LASTEXITCODE) { throw 'Cannot determine source revision.' }
    if (git -C $repo status --porcelain) { $revision += '+dirty' }
    [pscustomobject]@{apk=$apk; revision=$revision; firmware=$info[2]; sdk=$info[0]; abi=$info[1]}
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
