. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Audio emulator-stop' -Task {
    Invoke-DriveCompose down
}
