param([string]$OptimizedEncoder, [string]$CabinEncoder, [string]$MusicVerifier, [string]$OrtEncoder,
      [string]$WakePrefix, [string]$MusicBed, [switch]$NoArena)
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'Audio emulator-install' -Task {
    $container = Get-DriveContainer
    if ($IsWindows) {
        if (!$env:ANDROID_HOME -and !$env:ANDROID_SDK_ROOT -and !(Test-Path "$repo/local.properties")) {
            foreach ($sdk in 'Android/Sdk','BS12-Tools/drive-sdk') {
                $path = Join-Path $env:LOCALAPPDATA $sdk
                if (Test-Path "$path/platforms/android-35/android.jar") { $env:ANDROID_HOME = $path; break }
            }
        }
        if (!$env:JAVA_HOME -and !(Get-Command java -ErrorAction SilentlyContinue)) {
            $jdk = Get-ChildItem "$HOME/.jdks/*21*/bin/java.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($jdk) { $env:JAVA_HOME = $jdk.Directory.Parent.FullName }
        }
    }
    $aar = Join-Path $repo 'app/libs/sherpa.aar'
    $hash = ((Get-Content "$repo/gradle/sherpa.sha256") -split '\s+')[0]
    if (!(Test-Path $aar)) {
        New-Item -ItemType Directory -Force (Split-Path $aar) | Out-Null
        $tmp = New-TemporaryFile
        try {
            Invoke-WebRequest 'https://github.com/k2-fsa/sherpa-onnx/releases/download/v1.13.8/sherpa-onnx-1.13.8.aar' -OutFile $tmp.FullName
            if ((Get-FileHash $tmp.FullName).Hash -ne $hash) { throw 'Sherpa checksum mismatch' }
            Move-Item -LiteralPath $tmp.FullName -Destination $aar
        } finally {
            if (Test-Path $tmp.FullName) { Remove-Item -LiteralPath $tmp.FullName }
        }
    }
    if ((Get-FileHash $aar).Hash -ne $hash) { throw 'Sherpa checksum mismatch' }
    Push-Location $repo
    try {
        $buildArgs = @(':app:assembleEmulator')
        if ($NoArena) { $buildArgs += '-PdisableAsrArena=true' }
        if ($OptimizedEncoder) {
            $pin = (Get-FileHash -LiteralPath $OptimizedEncoder).Hash.ToLowerInvariant()
            $buildArgs += "-PviEncoderSha256=$pin"
        }
        if ($CabinEncoder) {
            $pin = (Get-FileHash -LiteralPath $CabinEncoder).Hash.ToLowerInvariant()
            $buildArgs += "-PcabinEncoderSha256=$pin"
        }
        if ($MusicVerifier) {
            $pin = (Get-FileHash -LiteralPath $MusicVerifier).Hash.ToLowerInvariant()
            $buildArgs += "-PmusicVerifierSha256=$pin"
        }
        if ($OrtEncoder) {
            $pin = (Get-FileHash -LiteralPath $OrtEncoder).Hash.ToLowerInvariant()
            $buildArgs += "-PcabinOrtSha256=$pin"
        }
        if ($WakePrefix) {
            $pin = (Get-FileHash -LiteralPath $WakePrefix).Hash.ToLowerInvariant()
            $buildArgs += "-PwakePrefixSha256=$pin"
        }
        if ($MusicBed) {
            $pin = (Get-FileHash -LiteralPath $MusicBed).Hash.ToLowerInvariant()
            $buildArgs += "-PmusicBedSha256=$pin"
        }
        if ($IsWindows) { .\gradlew.bat @buildArgs }
        else { bash ./gradlew @buildArgs }
        if ($LASTEXITCODE) { throw 'Gradle failed' }
    } finally { Pop-Location }
    Copy-DriveFile "$repo/app/build/outputs/apk/emulator/app-emulator.apk" /tmp/drive.apk
    Invoke-DriveAdb install -r /tmp/drive.apk
    Start-DriveActivity
}
