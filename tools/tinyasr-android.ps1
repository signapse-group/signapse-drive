# PS7. Local trial assets stay outside Git. Requires Rust GNU and the two Android std targets.
param([string]$Lab=(Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'),
      [string]$Ndk="$Lab/tiny-v8/android/android-ndk-r27d")
. "$PSScriptRoot/emulator-common.ps1"
Invoke-DriveExclusive -Owner 'TinyASR Android libraries' -Task {
    $root="$Lab/tiny-v8"
    $src="$root/native"
    $out="$root/android"
    $clang="$Ndk/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe"
    $model="$root/fit1/vi-tdt.tzf.gz"
    if ((Get-FileHash $model).Hash -ne '887e95d94c0797a2269ea2ea148ebb9969a6e94684c8a1acb4ff675d1a23dce5'){throw 'Wrong TinyASR weights'}
    foreach ($line in Get-Content "$repo/gradle/tinyasr.sha256") {
        $hash,$name=$line -split '  '
        if ((Get-FileHash "$src/$name").Hash -ne $hash){throw "Wrong TinyASR source $name"}
    }
    [void][IO.Directory]::CreateDirectory($out)
    $inputFile=[IO.File]::OpenRead($model)
    try {
        $gzip=[IO.Compression.GzipStream]::new($inputFile,[IO.Compression.CompressionMode]::Decompress)
        try {
            $file=[IO.File]::Create("$out/vi-tdt.tzf")
            try {$gzip.CopyTo($file)} finally {$file.Dispose()}
        } finally {$gzip.Dispose()}
    } finally {$inputFile.Dispose()}
    Push-Location $src
    try {
        foreach ($arch in 'aarch64-linux-android','x86_64-linux-android') {
            $abi=if($arch.StartsWith('aarch64')){'arm64-v8a'}else{'x86_64'}
            cargo rustc --offline --release --features c-api --target $arch --crate-type staticlib
            if ($LASTEXITCODE){throw "Rust failed for $arch"}
            $lib="$out/jni/$abi"
            [void][IO.Directory]::CreateDirectory($lib)
            & $clang "--target=${arch}33" -fPIC -O2 -shared -Iinclude "$repo/app/src/main/cpp/tiny_jni.c" `
                "target/$arch/release/libtinyasr.a" '-Wl,--exclude-libs,ALL' '-Wl,-z,max-page-size=16384' `
                '-Wl,-z,defs' '-Wl,-soname,libdrive_tiny.so' -ldl -lm -llog -o "$lib/libdrive_tiny.so"
            if ($LASTEXITCODE){throw "JNI link failed for $arch"}
        }
    } finally {Pop-Location}
}
