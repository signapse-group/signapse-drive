param([int]$TimeoutSeconds = 600)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Audio emulator-start' -Task {
    docker info --format '{{.OSType}}' 2>$null | Out-Null
    if ($LASTEXITCODE) {
        docker desktop start
        if ($LASTEXITCODE) { throw 'Start Docker Desktop in Linux container mode.' }
    }
    if ($IsWindows -and (docker context show) -eq 'desktop-linux' -and !(Invoke-DriveCompose ps -q android)) {
        wsl.exe -d docker-desktop -- sh -c 'test -c /dev/kvm || modprobe kvm_intel || modprobe kvm_amd'
        if ($LASTEXITCODE) { throw 'KVM unavailable. See emulator/README.md.' }
    }
    Invoke-DriveCompose up -d android
    $container = Get-DriveContainer
    Write-Host 'Waiting for Android to boot. The first boot can take several minutes.'
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        if ((docker exec $container adb -e shell getprop sys.boot_completed 2>$null) -eq '1') { break }
        if ((Get-Date) -gt $deadline -or (docker inspect -f '{{.State.Running}}' $container) -ne 'true') {
            Invoke-DriveCompose logs --tail 40 android
            throw 'Android boot failed. See emulator/README.md.'
        }
        Start-Sleep 3
    } while ($true)
    if ((Invoke-DriveAdb shell getprop ro.build.version.sdk) -ne '33' -or
        (Invoke-DriveAdb shell getprop ro.product.cpu.abi) -ne 'x86_64') { throw 'Expected API 33 x86_64' }
    Invoke-DriveAdb shell wm size reset
    Invoke-DriveAdb shell wm density reset
    Invoke-DriveAdb shell wm user-rotation lock 0
    Invoke-DriveAdb shell svc power stayon true
    Invoke-DriveAdb shell input keyevent KEYCODE_WAKEUP
    Invoke-DriveAdb shell wm dismiss-keyguard
    $screen = (Invoke-DriveAdb shell dumpsys display) | Select-String 'DisplayDeviceInfo.*Built-in Screen' | Select-Object -First 1
    if (!$screen -or $screen.Line -notmatch '1280 x 720.*fps=30\..*density 160') {
        throw 'Unexpected display mode. Recreate the emulator with drive.ini.'
    }
    Write-Host 'Android 13 ready at http://localhost:6080/?autoconnect=true&resize=scale'
}
