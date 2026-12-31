# Signapse Drive Lab trên Docker-Android

Môi trường cho M1 khi không có BS12. Dùng [Docker-Android](https://github.com/budtmo/docker-android) bản Play Store Android 13 API 33 x86_64, màn hình ngang 1280×720, mật độ 160 dpi theo DHU. Android chạy trong container, Gradle chạy trên máy. Không cần kết nối box, ADB trên máy hay tài khoản Google để thử Lab.

## Chuẩn bị máy mới

- Windows 11 x64, ảo hóa CPU bật, WSL2 cập nhật và Docker Desktop dùng Linux containers với backend WSL2. Mở Docker Desktop lần đầu, chọn context desktop-linux. Máy ảo cần hỗ trợ nested virtualization. Cần KVM hoạt động bên trong Docker. Linux x86_64 có /dev/kvm, Docker Engine và Compose v2 cũng có thể dùng cùng Compose.
- Cài PowerShell 7 (pwsh), JDK 21, Android SDK Platform 35, Build Tools 35.0.0 và platform-tools. Có thể cài SDK bằng Android Studio SDK Manager. Đặt JAVA_HOME trỏ vào thư mục JDK và ANDROID_HOME trỏ vào SDK. Không cần cài Gradle riêng. SDK 35 dùng để build, API 33 dùng để chạy.
- Dành khoảng 15 GB trống cho Docker, SDK và bộ nhớ đệm. Cần mạng khi tải lần đầu. Lần khởi động Android đầu tiên có thể mất vài phút sau khi tải image. Dùng Docker context cục bộ. Các lệnh bên dưới chạy từ thư mục gốc repo trong PowerShell 7.

## Dùng chung giả lập

M1.1 và M1.3 dùng cùng container với M1.2. Một lượt đo giữ khóa từ trước bước chuẩn bị đến khi đã lấy kết quả và dọn tệp. Các script start, install, test, load, stop và benchmark Android của Intent VI tự lấy khóa trên máy chạy PowerShell. Nếu bận, phiên sau chờ tối đa 3.600 giây rồi báo lỗi trước khi đụng tới Docker. Khi script lỗi hoặc thoát, hệ điều hành cho phép lấy lại khóa.

Khi cần giữ nguyên APK và bộ mẫu qua nhiều lệnh, bọc cả lượt trong cùng tiến trình PowerShell. Có thể gọi lồng các script đã có khóa.

~~~powershell
. ./tools/emulator-common.ps1
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
Invoke-DriveExclusive -Owner 'M1.1 + M1.3' -Task {
    ./tools/emulator-test.ps1 -Lab $lab
    ./tools/emulator-test.ps1 -Lab $lab -Clips "$lab/neural/clips"
}
~~~

Với lệnh thủ công như restart hoặc build phục vụ benchmark, dùng cùng hàm và đặt tên bên chạy. Dùng `-WaitSeconds 0` khi cần báo bận ngay. Khóa là mutex có tên trên cùng phiên hệ điều hành, không chặn lệnh Docker chạy trực tiếp bên ngoài script hay từ máy khác. Không khởi động lại để giành lượt. Nếu một tiến trình chết, kiểm tra tác vụ Android còn chạy và bỏ kết quả dang dở trước khi đo lại. Chạy `./tools/test-emulator-lock.ps1` để kiểm tra bằng hai tiến trình PowerShell mà không cần thiết bị.

## Chạy ứng dụng

~~~powershell
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'Emulator setup' -Task {
    docker context show
    docker compose -f emulator/docker-compose.yml config -q
    ./tools/emulator-start.ps1
    ./tools/emulator-install.ps1
    ./tools/emulator-test.ps1
}
~~~

Mở [màn hình Android](http://localhost:6080/?autoconnect=true&resize=scale) và bấm Connect nếu được hỏi. Start nạp module KVM nếu cần trên Docker Desktop WSL2, chạy Compose và chờ Android sẵn sàng. Install tải Sherpa theo phiên bản CI nếu thiếu, kiểm SHA-256, build app/build/outputs/apk/emulator/app-emulator.apk rồi cài và mở Lab. Chạy lại install sau khi sửa code. Test không tham số mở lại Lab và kiểm tra tiến trình cùng Activity phía trước. Không tự cấp quyền mic.

Chỉ noVNC được mở trên loopback. Script dùng docker exec và adb -e trong container riêng. Không dùng tools/bench.ps1 cho giả lập. Lệnh assembleDebug vẫn tạo APK ARM64 cho box.

~~~powershell
./tools/emulator-stop.ps1
# Lần sau chạy lại emulator-start rồi emulator-install.
~~~

Stop dùng Compose down để xóa container thử nghiệm, gồm APK và dữ liệu Android tạm. Image đã tải vẫn còn. Lần sau chạy lại start và install. Tránh đăng nhập tài khoản cá nhân.

## Thử nhận diện tiếng Việt và wake word

Có thể dùng thư mục mẫu M1 có sẵn theo [LAB](../LAB.md) hoặc chuẩn bị mới bên ngoài repo. Dùng Python 3.11 hoặc 3.12, tar và curl. Trên Windows dùng python hoặc py tùy cách cài. Các lệnh dưới đây dùng thư mục mới để giữ nguyên mẫu cũ.

~~~powershell
$lab = Join-Path $HOME 'drive-emulator-lab'
New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
$model = 'sherpa-onnx-zipformer-vi-int8-2025-04-20'
curl -fLsS --retry 3 "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$model.tar.bz2" -o "$lab/model.tar.bz2"
if ($LASTEXITCODE -or (Get-FileHash "$lab/model.tar.bz2").Hash -ne '48D0FDC9B3515EB9B00C4DFEC2883207EE5EBE5C95B1959E7AFCE87FC3391938') { throw 'Zipformer download failed' }
tar -xf "$lab/model.tar.bz2" -C $lab
curl -fLsS --retry 3 https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx -o "$lab/silero.onnx"
python -m venv "$lab/venv"
$python = if ($IsWindows) { "$lab/venv/Scripts/python.exe" } else { "$lab/venv/bin/python" }
& $python -m pip install numpy espeakng-loader==0.2.4
& $python tools/samples.py "$lab/clips"
./tools/emulator-test.ps1 -Lab $lab
~~~

Script kiểm checksum trước khi chép model và 11 WAV tổng hợp vào vùng riêng của Lab. Chạy Zipformer VI một luồng, Silero VAD, 7 ca phân loại và 10 phép so khoảng cách wake word. Báo cáo in ra terminal, không ghi đè kết quả BS12. Hoàn tất phép đo không đồng nghĩa mọi câu đều đúng. Để dùng bộ Piper theo LAB.md, chạy ./tools/emulator-test.ps1 -Lab $lab -Clips "$lab/neural/clips". Không commit model, âm thanh, khóa hoặc báo cáo riêng tư.

## M1.1 và M1.3 tách khỏi Intent VI

Lượt M1.1 dưới đây dùng model gốc. Có thể thêm `-Optimized` nếu APK đã ghim encoder Extended. Chuẩn bị bộ validation, VKYC và 11 WAV Piper trong neural/clips theo các mục bên dưới. Dùng Python có Piper để sinh bộ wake một lần rồi giữ nguyên WAV cho các lượt sau. Không chép âm thanh hoặc nhãn vào Git.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$python = "$lab/venv/Scripts/python.exe"
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'VAD and wake checks' -Task {
    if (!(Test-Path "$lab/wake/eval.zip")) {
        & $python tools/neural_samples.py "$lab/wake" "$lab/vi_VN-vais1000-medium.onnx" --wake
    }
    if (!(Test-Path "$lab/wakecheck/eval.zip")) {
        & $python tools/neural_samples.py "$lab/wakecheck" "$lab/vi_VN-vais1000-medium.onnx" --wake-check
    }
    foreach ($set in 'audit','final') {
        if (!(Test-Path "$lab/wake$set/eval.zip")) {
            & $python tools/neural_samples.py "$lab/wake$set" "$lab/vi_VN-vais1000-medium.onnx" "--wake-$set"
        }
    }
    ./tools/emulator-test.ps1 -Lab $lab -Profile AUDIO -Validation | Set-Content "$lab/audio-piper.txt"
    ./tools/emulator-test.ps1 -Lab $lab -Profile AUDIO -Human vkyc/dev | Set-Content "$lab/audio-dev.txt"
    ./tools/emulator-test.ps1 -Lab $lab -WakeSet dev | Set-Content "$lab/wake.txt"
    & $python tools/audio_report.py "$lab/audio-piper.txt" "$lab/audio-dev.txt" "$lab/wake.txt"
    foreach ($set in 'dev','check','audit','final') {
        ./tools/emulator-test.ps1 -Lab $lab -WakeSet $set -Profile VERIFY | Set-Content "$lab/verify-$set.txt"
        & $python tools/audio_report.py "$lab/verify-$set.txt"
    }
}
~~~

- `AUDIO` đo Silero VAD trên khung 512 mẫu (32 ms), thêm 1 giây im lặng để quan sát kết thúc. `ready650` và `ready450` là vị trí mẫu khi có đoạn hoàn chỉnh đầu tiên, -1 khi không có. Cả hai yêu cầu ít nhất 250 ms tiếng nói. Chỉ so chênh lệch lúc hai bên đều có đúng một đoạn. Đây là thời gian trên trục âm thanh, không phải thời gian suy luận. `segmentsBrief` đếm riêng số đoạn khi hạ yêu cầu xuống 150 ms với ngưỡng im lặng 450 ms. Ba mẫu không có giọng gồm im lặng, nhiễu đều và chuỗi xung.
- Giải mã greedy bản đầy đủ và bản giảm im lặng cuối, giữ nguyên phần đầu của PAD100. Không sửa câu bằng gợi ý. Bản thử giữ 200 ms sau cả biên VAD 450 ms và mẫu cuối có biên độ trên 0,005. Không cắt khi có nhiều đoạn, mất tiếng hoặc tiết kiệm dưới 100 ms. So lỗi từ và CPU của từng cặp thực sự rút ngắn. Bỏ qua giải mã lặp khi âm giống hệt nhau. Thời gian CPU không gồm chi phí VAD.
- `-WakeSet` mặc định chỉ tính khoảng cách DTW, không nạp ASR. Mỗi bộ có 48 WAV Piper ngoài các tệp mẫu. Các bộ dùng chung mẫu “trợ lý ơi”, mẫu gần âm “trợ lý mới” và 40 khung có tín hiệu đầu tiên của neural/clips/9.wav. Đo ngưỡng 0,25 cho mẫu đọc riêng, so thêm mẫu âm tính và thử chấp nhận nếu mẫu đọc riêng đạt hoặc khoảng cách đến mẫu nói liền ≤0,16. Chọn 40 khung và 0,16 trên dev. Thử yêu cầu khoảng cách mẫu nói liền dưới 80% khoảng cách mẫu âm tính sau khi xem check. Công cụ Python tính điều kiện này từ số đo, không áp dụng trong ứng dụng.
- `-WakeSet ... -Profile VERIFY` nạp ASR một lần, chỉ giải mã các ứng viên của hai mẫu dương. Kiểm tra ba từ đầu phải đúng cả dấu. Dùng toàn bộ tệp để sàng lọc, không dùng kết quả để gửi lệnh, không bật nghe nền và không suy ra báo nhầm mỗi giờ. Tập final được tạo sau khi chốt quy tắc này. Bài 7 câu và 10 khoảng cách gốc vẫn chạy riêng.

## So sánh thời gian nạp, bộ nhớ và lệnh ngắn

Chỉ dùng trong lab x86_64. Tạo encoder từ tệp INT8 đã ghim SHA-256 và tối ưu đồ thị trước bằng ONNX Runtime CPU mức Extended. Không đóng gói model vào APK. Bản build có tùy chọn dưới đây ghim SHA-256 của encoder vừa tạo, nên nếu tạo lại phải build và cài lại. Bản không truyền tùy chọn vẫn chạy được model gốc. Không chuyển encoder này sang ARM64 hoặc phát hành.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
uv venv --python 3.12 "$lab/opt"
uv pip install --python "$lab/opt/Scripts/python.exe" onnxruntime==1.28.0
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'Model load and audio' -Task {
    & "$lab/opt/Scripts/python.exe" tools/optimize_vi.py $lab
    ./tools/emulator-install.ps1 -OptimizedEncoder "$lab/extended.onnx"
    ./tools/emulator-test.ps1 -Lab $lab
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile PAD100
    ./tools/emulator-test.ps1 -Lab $lab -Clips "$lab/neural/clips"
    ./tools/emulator-test.ps1 -Lab $lab -Clips "$lab/neural/clips" -Optimized -Profile PAD100
}
~~~

Với Python đã cài Piper theo [LAB](../LAB.md), tạo thêm bộ thử riêng một lần. Đặt đường dẫn giọng theo máy. Giữ nguyên tệp ZIP cho mọi lượt. Có 5 lệnh và 7 câu âm tính ở mỗi hệ số độ dài 0,9, 1,1 và 1,2. Bộ này chỉ thử ASR và luật chấm, không chạy VAD hoặc wake word.

~~~powershell
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'Padding comparison' -Task {
    & "$lab/venv/Scripts/python.exe" tools/neural_samples.py "$lab/validation" "$lab/vi_VN-vais1000-medium.onnx" --validation
    foreach ($profile in 'BASE','PAD100','PAD') {
        ./tools/emulator-test.ps1 -Lab $lab -Validation -Profile $profile
        ./tools/emulator-test.ps1 -Lab $lab -Validation -Profile $profile -Optimized
    }
}
~~~

`BASE` giữ nguyên âm, `PAD100` và `PAD` thêm 100 và 200 ms im lặng trước câu dài tối đa 2 giây. Mặc định 1 luồng, có thể chọn `-Threads 2`. Mỗi lượt khởi động lại tiến trình Lab. `verifyMs` đo kiểm tra tệp, `loadMs` đo khởi tạo ASR, `readyMs` gồm cả hai. PSS lấy sau nạp và sau từng câu, không đo đỉnh liên tục. Với bộ 7 câu, `releasedPssKiB` lấy ngay sau nhả VAD và ASR, trước khi thử wake word.

## Lệnh nhạc ngắn và chẩn đoán thời gian nạp

Sau khi cài bản giả lập có encoder Extended, dùng môi trường Python có Piper. Chỉ sinh bộ 48 WAV một lần để giữ nguyên đầu vào. Script từ chối ghi đè ZIP đã có. Tệp vocab.txt được xuất từ bpe.model trong bộ Zipformer đã tải, kiểm SHA-256 trước khi dùng.

~~~powershell
$python = "$lab/venv/Scripts/python.exe"
uv pip install --python $python sentencepiece==0.2.3
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'Short music commands and load' -Task {
    & $python tools/vi_vocab.py $lab
    & $python tools/neural_samples.py "$lab/short" "$lab/vi_VN-vais1000-medium.onnx" --short
    & $python tools/neural_samples.py "$lab/playback" "$lab/vi_VN-vais1000-medium.onnx" --playback
    foreach ($profile in 'PAD100','BEAM16','MUSIC') {
        ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile $profile -Validation
        ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile $profile -Short
    }
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile PAD100 -Playback
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile MUSIC -Playback
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile MUSIC
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Profile MUSIC -Clips "$lab/neural/clips"
    ./tools/emulator-load.ps1 -Lab $lab -Runs 10 | Export-Csv "$lab/load.csv"
}
~~~

`BEAM16` dùng modified beam search với tối đa 16 đường giải mã. `MUSIC` thêm lượt gợi ý cho câu ngắn chưa khớp. Cả hai đệm 100 ms. `-Short` gồm 2 lệnh và 14 câu âm tính ở mỗi hệ số 0,85, 1,0 và 1,15. Xem [kết quả và giới hạn](M1.md).

Script đo nạp chuẩn bị trước một lượt eSpeak, sau đó khởi động lại tiến trình Lab cho từng lượt, giữ nguyên tệp và cache hệ điều hành. Mỗi lượt chạy 7 câu, 10 phép so wake word và trả số câu đúng trong cột matches. Các cột verify và load tách kiểm tra tệp và tạo recognizer. CpuMs đo CPU luồng làm việc, WaitMs đo thời gian luồng sẵn sàng nhưng phải chờ CPU theo schedstat. ReadKiB là số KiB đọc từ thiết bị lưu trữ theo /proc/self/io của tiến trình Android. Giá trị -1 báo thiếu bộ đếm. Số đo trong Android không cho biết Windows có phân trang hay vCPU bị tạm dừng hay không.

## Giọng người thật và lệnh gần âm

Chạy sau khi đã chuẩn bị Extended và vocab.txt như trên. Dùng [VKYC](https://github.com/nmnhut/vkyc-data/tree/79fecf4d6b988cd09b2fc64132664eb722ce255c) của nmnhut (repo ghi MPL-2.0) và [Google FLEURS vi_vn](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/vi_vn) (CC BY 4.0). Script lấy bản thu từ recordings của VKYC và câu đọc FLEURS, kiểm SHA-256, chuẩn hóa WAV mono PCM16 16 kHz. Giữ tệp và nhãn ngoài repo, không đóng gói lại để phát hành. Bản sao human.zip nằm trong vùng riêng của app và được xóa sau mỗi lượt. Dữ liệu trên PC vẫn ở thư mục Lab để lặp phép đo.

~~~powershell
uv pip install --python $python soundfile==0.14.0
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'VKYC regression' -Task {
    & $python tools/vkyc.py $lab
    & $python tools/fleurs.py $lab
    $reports = foreach ($set in 'vkyc/dev','vkyc/test1','vkyc/test2','vkyc/test3','test') {
        $profiles = if ($set -eq 'vkyc/dev') { 'PAD100','MUSIC','GUARDED' } else { 'GUARDED' }
        foreach ($profile in $profiles) {
            $name = $set.Replace('/','-')
            $path = "$lab/human-$name-$profile.txt"
            ./tools/emulator-test.ps1 -Lab $lab -Optimized -Human $set -Profile $profile | Set-Content $path
            $path
        }
    }
    & $python tools/command_report.py @reports
}
~~~

VKYC dùng sáu nhóm theo thứ tự mở nhạc, tắt nhạc, mở cửa, mở tivi, tắt tivi, tắt email. Chọn tệp hợp lệ đầu tiên theo tên ở mỗi nhóm cho mỗi mã người nói, tối đa 12 giây. Xếp mã chung giữa sáu nhóm theo SHA-256, dành 16 mã đầu cho dev, 48 mã tiếp theo chia ba lô test. Nhãn lấy từ thư mục nguồn, chưa nghe kiểm từng câu. FLEURS test là 48 câu đọc, dùng để kiểm tra ngoài phạm vi. Không dùng để kết luận nhận lệnh nhạc.

`GUARDED` ghi nhận riêng trường hợp cần xác nhận. `correct` chỉ đếm lệnh được chấp nhận đúng ngay. `clarify` đếm lệnh cần hỏi lại, `correctCandidate` là phần trong số đó có ứng viên đúng. `wrong` là lệnh bị hiểu thành hành động khác. Với câu âm tính, `falseActions` và `falsePrompts` lần lượt là số lần đề xuất hành động và số lần hỏi lại không cần thiết. Không tính số lần hỏi lại là lệnh thành công. Lab không gửi hành động, không phát lời hỏi và không lưu transcript nhận dạng.

## Kiểm tra lại lệnh tắt nhạc

Sau khi chạy tools/vkyc.py, hai lô off1 và off2 dùng 64 mã người nói mới sau 64 mã của vòng trước. Mỗi lô có 32 câu tắt nhạc, 32 câu tắt tivi và 32 câu tắt email. Không trùng WAV hay mã người nói với dev và test1–3. Bộ Piper off bổ sung 3 câu tắt nhạc và 60 câu cần từ chối, gồm phủ định, câu ghép, câu thiếu từ và câu gần âm. Chỉ tạo ZIP một lần.

~~~powershell
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'RECHECK paired commands' -Task {
    & $python tools/neural_samples.py "$lab/off" "$lab/vi_VN-vais1000-medium.onnx" --off
    ./tools/emulator-test.ps1 -Lab $lab -Optimized -Off -Profile RECHECK
    foreach ($set in 'vkyc/off1','vkyc/off2') {
        foreach ($profile in 'GUARDED','RECHECK') {
            $name = $set.Replace('/','-')
            ./tools/emulator-test.ps1 -Lab $lab -Optimized -Human $set -Profile $profile |
                Set-Content "$lab/human-$name-$profile.txt"
        }
    }
    $paired = (Get-ChildItem "$lab/human-vkyc-off*.txt").FullName
    & $python tools/command_report.py --require-zero @paired
    if ($LASTEXITCODE) { throw 'Kiểm tra lại hành động sai hoặc báo cáo không hợp lệ.' }
}
~~~

Tùy chọn `--require-zero` trả mã lỗi khi một lệnh được chấp nhận sai hành động hoặc có hành động trên câu âm tính. Xem riêng falsePrompts để theo dõi trường hợp làm phiền người dùng. Phép đo này chỉ chấm quyết định sau khi đã có đoạn âm đầu vào.

Với một mẫu “dừng nhạc” có nhãn, có thể dùng `-Human real-stop/pause`. Công cụ đọc `$lab/real-stop/pause.zip` chứa 0.wav mono PCM16 16 kHz và 0.ref UTF-8, không tự tải hoặc đưa bản thu vào APK. Nguồn thử được ghi trong [báo cáo](M1.md). Cột confirm đánh dấu cần hỏi lại, không phải lệnh đã thực hiện.

## M1.3 · Luồng âm thanh liên tục

Xem [số đo và giới hạn](M1-stream.md). Dùng PowerShell 7 tại gốc repo. Cần các bộ wake, wakecheck, wakeaudit, wakefinal và neural/clips ở trên. Tệp 24 giây dùng cho bài nhạc ở ngoài Git. Trên máy khác có thể thay bằng bản nhạc không lời có quyền sử dụng, WAV 48 kHz. Ghi SHA mới khi thay âm thanh. Bộ giọng người FLEURS tải thêm tập train, cần chỗ trống cho cả tệp nguồn và khoảng 1 GB PCM.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$python = "$lab/venv/Scripts/python.exe"
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'M1.3 fixtures' -Task {
    foreach ($kind in 'positives','near','self','negatives','holdout') {
        & $python tools/wake_streams.py $lab $kind
        if ($LASTEXITCODE) { throw "Check $kind" }
    }
    & $python tools/wake_streams.py $lab music $instrumental
    if ($LASTEXITCODE) { throw 'Check instrumental' }
}
~~~

Gán trước `$instrumental` bằng đường dẫn WAV. Chỉ sinh từng bộ một lần. Dùng các bộ quiet, noisy, near, self, music, bed để sàng lọc. Chốt ngưỡng trước khi xem clean2, noise2 và 16 lô âm tính. Có thể chỉ chạy nhóm Validation nếu không có nhạc. Mỗi lô dài 30 phút âm thanh, phát lại tăng tốc. Không mở micro hoặc gọi app đích.

~~~powershell
./tools/emulator-stream.ps1 -Lab $lab -Optimized -Group Validation -Output "$lab/kws-validation.csv"
~~~

Lệnh trên yêu cầu APK đã ghim encoder Extended. Nếu dùng model gốc, bỏ `-Optimized`. Tham số `-Group All` chạy cả Screen và Validation. Thêm `-Resume` để tiếp tục cùng tệp khi APK, bộ mẫu và cấu hình còn khớp. Thử `-Group Retention` trên bốn lô âm tính đầu với `-KeepSeconds 5`, `60` hoặc `180` và tệp kết quả riêng. Thời gian giữ tính theo độ dài nguồn. Sau khi chấp nhận từ gọi, giữ tối thiểu 60 giây. Ứng viên bị từ chối không rút ngắn thời gian đó. Một lần đánh thức nhầm làm lệnh báo lỗi, kết quả vẫn được giữ.

Thêm `-BandCheck` để đo bộ kiểm tra phổ thứ hai trước khi nạp ASR. Dùng CSV riêng với cùng các ZIP ở cả hai lượt. `bandRejected` là số ứng viên bị loại thêm, nằm trong `filtered`. Chỉ dùng bộ so này trong luồng liên tục. Bài PREFIX phía dưới thử một cách khác trên tệp rời.

### Âm cuối và câu gọi nối lệnh

Chuẩn bị một lần sau bộ wake gốc. Mẫu ghi danh dùng riêng cho việc so âm cuối. Lưu bản ghi danh và các ZIP đầu vào để phát lại chính xác vì Piper có thể tạo biến thể khác ở lượt tiếp theo. Các bài này cần APK đã ghim hai encoder Extended và bộ kiểm tra nhạc theo hướng dẫn M1.5.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 difficult wake samples' -Task {
    & $python tools/wake_streams.py $lab enroll
    if ($LASTEXITCODE) { throw 'Enrollment' }
    foreach ($name in 'joined','contrast','blind') {
        & $python tools/neural_samples.py "$lab/wake$name" "$lab/vi_VN-vais1000-medium.onnx" "--wake-$name"
        if ($LASTEXITCODE) { throw $name }
    }
    & $python tools/wake_streams.py $lab stress
    if ($LASTEXITCODE) { throw 'Stress' }
}
Invoke-DriveExclusive -Owner 'M1.3 difficult wake checks' -Task {
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/calls" -Models vi-r4-opt -Profiles COMPACT `
        -Sets wakecheck,wakeaudit,wakefinal,wakejoined,wakecontrast,wakeblind
    & $python tools/pipeline_report.py --require-zero "$lab/calls"
    if ($LASTEXITCODE) { throw 'Wake or simulated action error' }
    ./tools/emulator-stream.ps1 -Lab $lab -Group Stress -Optimized -KeepSeconds 5 -Output "$lab/kws-stress.csv"
}
~~~

Báo riêng nhóm `Stress`. Không cộng các đoạn lặp của nhóm này vào 8 giờ âm tính.

Sau khi chuẩn bị quiet, clean2 và WAV nhạc nền, tạo thêm thử thách 0 dB bằng `& $python tools/wake_streams.py $lab loud $instrumental` và `& $python tools/wake_streams.py $lab loud2 $instrumental`. Chạy hai nhóm `-Group Loud` và `-Group Loud2` bằng emulator-stream, mỗi nhóm một CSV riêng. Mỗi CSV có 100 câu với nhiễu và 100 câu với nhạc. Nhóm thứ hai thay câu, tốc độ, đoạn nhạc và seed. Cả hai vẫn dùng cùng model giọng.

### So sánh bộ nhớ khi nghe nền

Lưu riêng hai thời gian giữ cho cùng bốn tệp. Lệnh kiểm tra từ chối lô thiếu, sai thời lượng, trùng nguồn và hai cấu hình có APK hoặc đầu vào khác nhau. Bài `All` dùng lại bốn lô 5 giây đã xong nếu giữ nguyên tệp CSV và dùng `-Resume`. Để so lại hai thời gian giữ, giữ bản sao bốn lô trước khi mở rộng sang `All`.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 retention' -Task {
    foreach ($ttl in 5,60) {
        ./tools/emulator-stream.ps1 -Lab $lab -Group Retention -KeepSeconds $ttl -Optimized -Output "$lab/keep-$ttl.csv"
    }
    & $python tools/stream_report.py --retention --require-zero "$lab/keep-5.csv" "$lab/keep-60.csv"
    if ($LASTEXITCODE) { throw 'Retention results' }
    if (Test-Path -LiteralPath "$lab/full-5.csv") { throw 'Use a new output for All' }
    Copy-Item -LiteralPath "$lab/keep-5.csv" -Destination "$lab/full-5.csv" -ErrorAction Stop
    ./tools/emulator-stream.ps1 -Lab $lab -Group All -KeepSeconds 5 -Optimized -Output "$lab/full-5.csv" -Resume
    & $python tools/stream_report.py --require-zero "$lab/full-5.csv"
    if ($LASTEXITCODE) { throw 'Full wake test' }
}
~~~

### Đối chiếu bộ lọc phổ

Với APK có SPECTRAL, thêm `-BandCheck` để dùng [bước kiểm tra phổ trước khi nạp model](../app/src/main/java/com/signapse/drive/lab/WakeBandGate.kt). Xác minh cùng ZIP gồm mẫu đăng ký và nguồn thử khi so hai cấu hình. Mỗi nhóm cần tệp mới. Phép tính sau dùng lại `full-5.csv` của mục trên.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 spectral' -Task {
    foreach ($group in 'Stress','Loud','Loud2','All') {
        ./tools/emulator-stream.ps1 -Lab $lab -Group $group -Optimized -KeepSeconds 5 -BandCheck -Output "$lab/band-$group.csv"
    }
    & $python tools/stream_report.py --require-zero "$lab/full-5.csv" "$lab/band-All.csv"
    if ($LASTEXITCODE) { throw 'Check the sources and any unintended wake' }
}
~~~

### Phát giọng thật liên tục

Sau khi tạo đủ các bộ VN-SLU, `human` ghép riêng bốn luồng của các lô kiểm tra 3 và 4. Tạo một lần ở ngoài Git. Hai luồng dương, hai luồng âm tính, mỗi luồng có đúng 640 giây kể cả khoảng nghỉ. Điều kiện gốc và có nhiễu dùng cùng câu. Đọc [mô tả VN-SLU](M1-vnslu.md) trước khi diễn giải số đo.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 continuous Vietnamese speech' -Task {
    & $python tools/wake_streams.py $lab human
    if ($LASTEXITCODE) { throw 'Check VN-SLU input groups' }
    ./tools/emulator-stream.ps1 -Lab $lab -Group Human -Optimized -KeepSeconds 5 -Output "$lab/utterances.csv"
    ./tools/emulator-stream.ps1 -Lab $lab -Group Human -Optimized -KeepSeconds 5 -BandCheck -Output "$lab/bands.csv"
    & $python tools/stream_report.py --human --require-zero "$lab/utterances.csv" "$lab/bands.csv"
    if ($LASTEXITCODE) { throw 'Check detections outside the expected windows' }
}
~~~

## M1.4 và M1.5 · Đo toàn chuỗi

Phiên Intent VI cung cấp bốn tệp nguồn trong `intent/v2`, `intent/v3` và `intent/bridge`. Gradle chỉ lấy mã suy luận và bộ kiểm thử biên. Các trọng số trong `intent/v3/models` được kiểm tra và chép riêng khi dùng `-Pipeline`. Xem [mô tả Hybrid v3](../intent/cascade/README.md). Giữ dữ liệu người nói, APK, encoder tối ưu và kết quả từng câu ngoài Git.

Với [phép so ASR trên PC](M1-integration.md#sàng-lọc-thêm-asr-trên-pc), dùng môi trường có Sherpa-ONNX 1.13.8 và NumPy. Cần chuẩn bị VKYC dev, field/pilot, pairs, negative và tùy chọn real-stop/pause. Kiểm tra phạm vi sử dụng của từng bản trước khi chạy. Script chỉ tải trọng số ONNX và bảng từ đã ghim của những tên được chọn.

~~~powershell
Invoke-DriveExclusive -Owner 'PC speech models' -Task {
    & $python tools/asr_screen.py $lab r2 r3 r4 pilot g15 g4 g3
    if ($LASTEXITCODE) { throw 'ASR comparison incomplete' }
}
~~~

Chuẩn bị các mẫu và model trong phần trước. Chạy từng bước chuẩn bị còn thiếu. Hai model Cabin là ứng viên bổ sung, không bắt buộc cho bản VI gốc. R4 là Zipformer offline. R1 xử lý theo khối 320 hoặc 640 ms. [Tệp tải đã ghim](../tools/cabin.py) chỉ chứa ONNX và bảng token. Bộ tối ưu Extended chạy trong môi trường ONNX Runtime CPU 1.28.0 riêng.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$python = "$lab/venv/Scripts/python.exe"
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'M1.5 fixtures' -Task {
    & $python tools/cabin.py $lab
    if ($LASTEXITCODE) { throw 'R4' }
    & $python tools/cabin.py $lab --streaming
    if ($LASTEXITCODE) { throw 'R1' }
    & "$lab/opt/Scripts/python.exe" tools/optimize_vi.py $lab --cabin
    if ($LASTEXITCODE) { throw 'R4 Extended' }
    & $python tools/pipeline_samples.py $lab "$lab/vi_VN-vais1000-medium.onnx"
    if ($LASTEXITCODE) { throw 'Paired commands' }
    & $python tools/pipeline_samples.py $lab "$lab/vi_VN-vais1000-medium.onnx" --negatives
    if ($LASTEXITCODE) { throw 'Negatives' }
    & $python tools/pipeline_samples.py $lab "$lab/vi_VN-vais1000-medium.onnx" --pairs
    if ($LASTEXITCODE) { throw 'Minimal pairs' }
    & $python tools/pipeline_samples.py $lab "$lab/vi_VN-vais1000-medium.onnx" --challenge
    if ($LASTEXITCODE) { throw 'Extra negatives' }
    & $python tools/vkyc.py $lab --unseen
    if ($LASTEXITCODE) { throw 'VKYC reserved speakers' }
    & $python tools/vkyc.py $lab --second
    if ($LASTEXITCODE) { throw 'VKYC alternate takes' }
    & $python tools/vkyc.py $lab --outside
    if ($LASTEXITCODE) { throw 'VKYC extra negatives' }
}
~~~

### Kiểm tra âm cuối lệnh nhạc

Chỉ dùng cục bộ sau khi có VKYC và Piper ở trên. Nếu đã có `music-veto.f32` đã kiểm tra, dùng lại đúng tệp. Nếu chưa có, lệnh sau tạo bộ kiểm tra từ nhóm phát triển và người nói không thuộc các tập kiểm tra. Không ghi đè model cũ. Việc tổng hợp mẫu mới có thể cho SHA-256 khác. Ghim đúng bản sẽ đo, chạy lại đầy đủ phép thử an toàn khi đổi tệp.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.1 local acoustic verifier' -Task {
    & $python tools/music_verifier.py $lab "$lab/music-veto.f32"
    if ($LASTEXITCODE) { throw 'Check verifier' }
}
~~~

Không có model ghim sẵn thì hai câu “mở nhạc” và “tắt nhạc” cần xác nhận. Khi đã ghim, nếu tệp bị thiếu hoặc băm sai, dừng cả lượt. Không ghi trọng số vào APK hay Git. Với APK ARM64, truyền `"-PmusicVerifierSha256=$pin"` cho Gradle, trong đó `$pin = (Get-FileHash "$lab/music-veto.f32").Hash.ToLowerInvariant()`.

Để thử trọng số thứ hai, dùng hai tệp nhạc không lời 48 kHz có quyền sử dụng. Gán `$trainingBed` cho bản dùng để tăng dữ liệu huấn luyện và `$heldBed` cho bản độc lập dài tối thiểu 12 giây. Kiểm tra nguồn của chúng khác nhau, kể cả khi đã cắt đoạn. Giữ nguyên APK đầu, model, ZIP và báo cáo gốc để có thể phát lại. Ví dụ sau cần bộ mẫu VKYC và Piper ở trên. Mỗi ZIP chỉ tạo một lần.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.1 music background comparison' -Task {
    if ((Get-FileHash $trainingBed).Hash -eq (Get-FileHash $heldBed).Hash) { throw 'Repeated background' }
    $null = New-Item -ItemType Directory -Path "$lab/robust" -Force
    $guard = "$lab/robust/music-veto.f32"
    & $python tools/music_verifier.py $lab $guard --music $trainingBed
    if ($LASTEXITCODE) { throw 'Training failed' }
    & $python tools/vkyc.py $lab --hold-music $heldBed
    if ($LASTEXITCODE) { throw 'Third takes' }
    $sets = 'vkyc/track1','vkyc/track1-10db','vkyc/track1-0db','vkyc/track2','vkyc/track2-10db','vkyc/track2-0db'
    foreach ($arm in 'original','robust') {
        $weights = if ($arm -eq 'original') { "$lab/music-veto.f32" } else { $guard }
        ./tools/emulator-install.ps1 -OptimizedEncoder "$lab/extended.onnx" -CabinEncoder "$lab/r4-extended.onnx" `
            -MusicVerifier $weights
        ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/$arm-tracks" -Models vi-r4-opt `
            -Sets $sets -Profiles REPEAT -MusicVerifier $weights
    }
    & $python tools/paired_report.py "$lab/original-tracks" "$lab/robust-tracks"
    if ($LASTEXITCODE) { throw 'Check paired runs' }
}
~~~

`-MusicVerifier` chỉ định tệp tên `music-veto.f32` trong thư mục riêng, phải khớp băm đã ghim trong APK. Áp dụng cùng tùy chọn cho lượt đo tải. So cả bản sạch, nhiễu, cặp gần âm, phủ định và câu ngoài phạm vi trước khi chọn trọng số. Mã người nói không trùng 16 người của thử nghiệm nhạc đầu nhưng một số có các bản thu khác trong phép thử trước đây.

### Chọn bộ lọc theo mức nền

Cấu hình BACKGROUND dùng cùng ASR và các kiểm tra an toàn như REPEAT. [Quy tắc mức nền](M1-integration.md#đổi-trọng-số-kiểm-tra-âm-thanh) chỉ đọc PCM và chọn trước một trong hai bộ trọng số. Không thử bộ thứ hai sau một quyết định từ chối. Dùng lần thu thứ tư để kiểm tra sau khi chốt quy tắc và không thay đổi tập này khi chưa lập đợt đo mới.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.1 background' -Task {
    $bed = "$lab/music-veto-bed.f32"
    if (!(Test-Path $bed)) { Copy-Item -LiteralPath "$lab/robust/music-veto.f32" -Destination $bed }
    if ((Get-FileHash $bed).Hash -ne (Get-FileHash "$lab/robust/music-veto.f32").Hash) { throw 'Different weights' }
    & $python tools/vkyc.py $lab --fourth $heldBed
    if ($LASTEXITCODE) { throw 'Check fourth takes' }
    ./tools/emulator-install.ps1 -OptimizedEncoder "$lab/extended.onnx" -CabinEncoder "$lab/r4-extended.onnx" `
        -MusicVerifier "$lab/music-veto.f32" -MusicBed $bed
    $folder = "$lab/fourth"
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output $folder -Models vi-r4-opt -Profiles REPEAT,BACKGROUND `
        -Sets vkyc/track3,vkyc/track3-10db,vkyc/track3-0db,vkyc/track4,vkyc/track4-10db,vkyc/track4-0db
    & $python tools/paired_report.py $folder $folder --before REPEAT --after BACKGROUND
    if ($LASTEXITCODE) { throw 'Unpaired or unsafe results' }
}
~~~

Để chuẩn bị bản thử ARM64 cho BACKGROUND, ghim cả hai băm SHA-256 chữ thường với thuộc tính Gradle `musicVerifierSha256` và `musicBedSha256`. Dùng `-PrepareOnly` trước khi cài thử theo quy trình của thiết bị.

### Lặp phép đo

Lượt so sánh mẫu bên dưới cần các ZIP đã tạo. Chạy nhiều script trong cùng tiến trình giữ khóa. Tên thư mục kết quả phải mới. Thêm `-Resume` khi tiếp tục với cùng APK, firmware, mẫu và báo cáo. Script thay đổi thứ tự sau mỗi lô. Dùng cùng một bộ và `-Repeats 10` để có 10 lần mở lạnh mỗi cấu hình. Chỉ chạy một phép so biến thể mỗi lượt.

~~~powershell
$output = Join-Path $lab 'paired-m15'
Invoke-DriveExclusive -Owner 'M1.5 compare' -Task {
    ./tools/emulator-install.ps1 -OptimizedEncoder "$lab/extended.onnx" -CabinEncoder "$lab/r4-extended.onnx" -MusicVerifier "$lab/music-veto.f32"
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output $output -Sets validation,scenario,noise,vkyc/dev -Models vi-opt,vi-r4-opt,vi-c16,vi-c32 -Profiles STABLE
    & $python tools/pipeline_report.py --require-zero $output
    if ($LASTEXITCODE) { throw 'Check simulated actions' }
    & $python tools/vad_report.py $lab $output
    if ($LASTEXITCODE) { throw 'Check VAD inputs' }
}
~~~

- `vi` và `vi-r4` dùng encoder gốc. Hậu tố `-opt` chọn bản Extended dành riêng cho giả lập. `vi-c16` và `vi-c32` chạy OnlineRecognizer, phát lại gói 100 ms theo đúng thứ tự và chỉ chuyển kết quả cuối sang Intent VI. Mốc thời gian gồm xử lý tệp, không mô phỏng thời gian người nói.
- `PAD100` và `BEAM16` là đối chứng greedy và beam. `STABLE` kiểm tra chéo các lệnh hai từ kết thúc bằng “nhạc”. `ALIGN300` đổi đệm đầu cho câu đến 5 giây. `RECHECK` thử gợi ý và yêu cầu xác nhận khi thiếu bằng chứng. Hai cấu hình cuối chỉ dùng với ASR offline. Tất cả đều giữ phủ quyết của Intent VI và xác minh ứng viên trước khi chấp nhận.
- `COMPACT` chỉ áp dụng cho model offline, thử bỏ đuôi im lặng ở lượt giải mã đầu khi câu dài hơn 2 giây. Các lượt xác minh vẫn nhận toàn bộ âm thanh ban đầu.
- `REPEAT` dùng COMPACT và có thể thử lại “tắt nhạc” trên chính tín hiệu thu được. Điều kiện gồm hai từ phù hợp, không có từ chặn, có bằng chứng âm học và nhiều lượt giải mã nguyên cụm không gợi ý. Thử riêng các tập `challenge,challenge-noise` gồm 96 lượt cần từ chối mỗi tập, cùng `vkyc/outside1` đến `outside4` và `vkyc/outsidenoise1` đến `outsidenoise4`. Bốn cặp giọng thật gồm mở, tắt điều hòa và mở email.
- `pairs` và `pairs-noise` gồm 20 lệnh đúng và 80 câu gần âm ở mỗi điều kiện. Hai tập này chứa cùng một giọng tổng hợp, dùng để phát hiện lỗi chứ chưa đánh giá được giọng vùng miền.
- `scenario` và `noise` có 36 lệnh, 24 câu âm tính mỗi bộ. `negative` và `negative-noise` có 96 câu cần chặn mỗi bộ. `wakefinal` và `wakeaudit` bao gồm xác minh từ khóa đầu câu. Nhóm `vkyc/unseen1` đến `unseen3` cùng `vkyc/noise1` đến `noise3` ghép 48 người mới, tách khỏi 128 người trước. Không chọn ngưỡng theo nhóm dành riêng.
- Mỗi báo cáo chỉ ghi mã ca và chỉ số. Chạy `tools/pipeline_report.py` trên thư mục để kiểm tra hàm băm từng tệp, hoặc truyền đường dẫn báo cáo riêng. Dùng `--require-zero` để báo lỗi nếu có hành động sai, hành động trên câu âm tính hoặc đánh thức nhầm. Giữ kết quả trượt. Thời gian ấm chỉ gồm các câu đi qua ASR sau câu đầu.
- Nhóm `vkyc/second1` đến `second3` cùng `vkyc/secondnoise1` đến `secondnoise3` dùng bản thu khác của 48 mã từ test1–3 và off1–2. Cả nhóm nằm ngoài huấn luyện và ngoài 48 mã của unseen. Một số bản thu trước của chính những người này đã được dùng để kiểm tra.
- Đối chiếu 7 câu và 10 khoảng cách theo từng giọng với `./tools/emulator-controls.ps1 -Lab $lab -Output "$lab/controls.csv"`. Script kiểm tra khoảng cách có đổi khi thay cấu hình ASR hay không.
- Thử tải với R4 Extended một luồng, kịch bản scenario. Lặp mỗi 5 giây theo đồng hồ Android, giữ cùng tiến trình, nhả model cuối lượt và đo lại sau 60 giây. Giữ khóa suốt bài thử. Xem `soak.csv.progress` bên ngoài Docker tại mốc 10, 50 và mỗi 60 phiên. Không dùng số câu lặp để tăng cỡ mẫu đánh giá độ chính xác. Chỉ chạy BACKGROUND sau khi ghim đủ hai bộ trọng số. Bỏ `-Profile` sẽ dùng COMPACT.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.5 soak and verify' -Task {
    ./tools/emulator-soak.ps1 -Lab $lab -Output "$lab/soak.csv" -Profile BACKGROUND -Seconds 7200
    & $python tools/soak_report.py "$lab/soak.csv"
    if ($LASTEXITCODE) { throw 'Check the full two-hour run, including release' }
}
~~~

### Kiểm tra hồi quy theo từng ca

[Bộ so sánh](../tools/regression.py) dùng một cấu hình, một lượt mỗi lô. Bản chuẩn giữ băm ZIP, mẫu ghi danh, cấu hình, APK, băm báo cáo cùng các ký hiệu nhóm và kết quả. Vị trí ký hiệu là mã ca bắt đầu từ 0. Bộ chấm chỉ đọc câu tham chiếu khi tạo chuẩn. Không xuất câu nói, tham số, ID cá nhân hay đường dẫn bản ghi. Dùng thư mục ngoài Git cho báo cáo gốc. Chỉ tạo chuẩn mới sau khi xem kết quả, không ghi đè bản đã chọn.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.5 compare decisions' -Task {
    $frozen = "$lab/reference.csv"
    if (Test-Path $frozen) { throw 'Preserve the frozen reference' }
    & $python tools/regression.py --freeze $lab "$lab/reference-runs" > $frozen
    if ($LASTEXITCODE) { throw 'Incomplete or unsafe reference' }
    & $python tools/regression.py --baseline $frozen "$lab/candidate-runs" > "$lab/differences.csv"
    if ($LASTEXITCODE) { throw 'Missing evidence or unsafe candidate' }
}
~~~

Để đối chiếu một phần, thêm `--subset` khi dùng `--baseline`. Mỗi nhóm trong một điều kiện có cùng mẫu số ở hai bản. Chia `extraAfter` cho `eligible` để tính tỷ lệ hỏi thừa trên lệnh có thể chấp hành ngay. Không chia cho 0. Giữ riêng `requiredPrompts` trên nhóm cần xác nhận và `negativePrompts` trên câu âm tính. Cảnh báo `WARN` khi đúng ít hơn hoặc hỏi thừa nhiều hơn. Chặn `BLOCK` kể cả khi bản chuẩn từng mắc lỗi khác và tổng điểm không đổi. Trượt khi sai hành động hoặc tham số, tự làm trên câu âm tính, bỏ xác nhận, tự làm khi có xung đột hoặc đánh thức nhầm. Những câu cần xác nhận vẫn tính trượt trong điểm đúng ngay của toàn bộ lệnh hợp lệ.

### Chuẩn bị 30 câu mỗi người

`tools/field_samples.py` dùng 10 câu bản đồ, 10 câu nhạc, 5 câu mở ứng dụng và 5 câu cần từ chối. Hai lệnh nhạc có tên bài gần âm và hai lệnh có tên người gần âm đều dùng tên giả. Khi chưa có bản thu, chạy `& $python tools/field_samples.py $lab pilot` với Piper rồi thử `-Sets field/pilot,field/pilotnoise`. Hai bộ tổng hợp không tính vào 360 lượt thật.

Để kiểm tra khả năng nhận giọng khác, `& $python tools/samples.py $lab --transfer` sinh ba cặp `field/pilotnorth` và `field/pilotnorthnoise`, tương tự cho `central` và `south`. Đánh thức dùng `wakenorth,wakecentral,wakesouth`, mỗi bộ 48 lượt với mẫu đăng ký Piper cũ. Đây là cấu hình phát âm eSpeak, không đại diện cho người nói thật. Các ZIP không được ghi đè.

Để đổi riêng mẫu đăng ký trên cùng 144 câu, chạy `& $python tools/samples.py $lab --register`. Lệnh tạo `$lab/registered` từ dữ liệu mới sinh và eSpeak Bắc trong `$lab/clips`. Khi kiểm tra với R4 Extended, chuẩn bị `silero.onnx`, `music-veto.f32`, `r4-extended.onnx`, `cabin-r4` giống hệt thư mục Lab gốc trong thư mục thử này. Đặt bản sao `$lab/clips/9.wav` tại `$lab/registered/neural/clips/9.wav`. Chạy lại ba bộ wake với `-Lab "$lab/registered"` và thư mục kết quả khác. Không lấy tệp chấm điểm làm mẫu đăng ký.

Với bản thu VKYC bổ sung, `& $python tools/vkyc.py $lab --music $instrumental` cần nhạc nền được phép dùng, WAV 48 kHz tối thiểu 12 giây. Dùng 16 mã có bản thu thứ hai sau nhóm second, nằm ngoài huấn luyện và ngoài unseen. Thử `-Sets vkyc/musicref,vkyc/music10,vkyc/music0`. Một đoạn nhạc giống nhau được thêm vào từng bản thu ở SNR 10 và 0 dB, tính theo toàn tệp, có giảm biên độ chung để tránh bão hòa. Không cộng các biến thể thành người mới.

Chỉ thu sau khi có đồng ý và thống nhất thời hạn lưu. `& $python tools/field_samples.py $lab prompts` xuất danh sách đánh số bên ngoài Git. Tổ chức các bản thu đã kiểm tra đúng lời ở `$lab/field/wav/01/quiet/00.wav` đến `06/noise/29.wav`. Dùng mã 01–06, không dùng tên người. Cần PCM16 mono 16 kHz, tối đa 12 giây. `& $python tools/field_samples.py $lab prepare` kiểm tra định dạng, trùng nội dung và đóng gói 6 lô, mỗi lô hai người. Dành riêng 05–06 cho kiểm tra cuối bằng `-Sets field/quiet3,field/noise3`. Không dùng hai người này để điều chỉnh.

Khi có mẫu của hai người cuối, dùng thư mục kết quả riêng cho hai lô này. Chấm bằng `& $python tools/pipeline_report.py --require-field "$lab/held-out"`. Cần cùng cấu hình, đúng ít nhất 48/50 câu yên, 45/50 câu ồn và không có hành động sai. Script kiểm tra cấu trúc, kết quả và mã băm. Người quản lý tập vẫn cần kiểm tra nguồn bản thu, sự đồng ý và tách người nói. Lệnh này chỉ kiểm tra quyết định Lab.

### Câu gọi trong bản thu VN-SLU

[VN-SLU](https://github.com/tuyen-tran1/VN-SLU) cung cấp tệp cho nghiên cứu. Ghi nhận phiên bản đang dùng và giới hạn quyền trước khi tải. Đặt `train.jsonl`, `dev.jsonl`, `test.jsonl` và `data.zip` của nhóm tác giả trong `$lab/vnslu`. Dùng lại ba tệp mẫu đăng ký Piper từ phần M1.3. Chuẩn bị bộ một lần với `tools/vn_wake.py`. Không dùng lời nói hoặc tên gốc làm nhãn trên Android. Bộ chấm chỉ cần biết có từ gọi ở đầu câu hay không. Không đọc WER từ các báo cáo này.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 human prefix' -Task {
    & $python tools/vn_wake.py prepare $lab
    if ($LASTEXITCODE) { throw 'Check VN-SLU inputs' }
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/human-calls" -Profiles REPEAT -Models vi-r4-opt `
        -Sets vnslu/calls1,vnslu/noise1,vnslu/calls2,vnslu/noise2,vnslu/calls3,vnslu/noise3,vnslu/calls4,vnslu/noise4
    & $python tools/vn_wake.py report "$lab/human-calls"
    if ($LASTEXITCODE) { throw 'Check the wake and action counts' }
}
~~~

Mỗi lô có 28 câu gọi và 50 câu đối chứng. Bản thêm nhiễu 10 dB dùng lại câu gốc. Gán lô 1–2 cho phát triển, lô 3–4 cho đối chiếu. Thứ tự dựa vào hàm băm tên bản thu trong từng nhóm. Chỉ báo số bản thu, chưa xác minh được việc tách người nói. Báo riêng lỗi không có đoạn nói, nhiều đoạn, số ứng viên đã gọi ASR, số từ gọi xác nhận và hành động ngoài ý muốn.

Để thử [bộ lọc đầu câu](M1-vnslu.md), giữ nguyên ZIP và báo cáo R4 Extended REPEAT một luồng. Dùng VAD đã đo để lấy mốc đầu câu. Dữ liệu bổ sung gồm FLEURS dev, VKYC dev, Piper và nhạc nền huấn luyện. Trong lệnh dưới đây, `$trainingBed` là tệp WAV 48 kHz dùng riêng cho huấn luyện. Nếu bỏ `--two`, script chỉ học từ lô 1 rồi xem hiệu quả trên lô 2. Có `--two` thì cả hai lô đều dùng để học. Trọng số mới cần ghim lại, không tái dùng kết quả lần trước.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.3 prefix filter' -Task {
    $null = New-Item -ItemType Directory -Path "$lab/prefix" -Force
    $prefix = "$lab/prefix/wake-prefix.f32"
    & $python tools/train_wake_prefix.py $lab "$lab/human-calls" $trainingBed $prefix --two
    if ($LASTEXITCODE) { throw 'Prefix training failed' }
    ./tools/emulator-install.ps1 -OptimizedEncoder "$lab/extended.onnx" -CabinEncoder "$lab/r4-extended.onnx" `
        -MusicVerifier "$lab/music-veto.f32" -WakePrefix $prefix
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/real-prefix" -Profiles PREFIX -Models vi-r4-opt `
        -Sets vnslu/calls1,vnslu/noise1,vnslu/calls2,vnslu/noise2,vnslu/calls3,vnslu/noise3,vnslu/calls4,vnslu/noise4
    & $python tools/vn_wake.py report "$lab/real-prefix"
    if ($LASTEXITCODE) { throw 'Unexpected activation' }
}
~~~

### Encoder ở định dạng ORT

Thử riêng trên x86_64 với đúng ONNX Runtime CPU 1.28.0, cùng R4 decoder và joiner. Dùng `& "$lab/opt/Scripts/python.exe" tools/optimize_vi.py $lab --cabin --ort` trong khóa chung rồi truyền thêm `-OrtEncoder "$lab/r4.ort"` khi build. Chọn `-Models vi-r4-opt,vi-r4-ort` để so hai encoder. So lại hành động và câu gần âm sau khi đổi định dạng. Không dùng ORT tạo trên máy này cho APK vật lý.

### Tách bộ nhớ native của ASR

Để so bộ cấp phát, dùng cùng các tệp ghim khi build, chỉ thay cờ `-NoArena` của `emulator-install.ps1`. Cờ này tương ứng với `-PdisableAsrArena=true` và chỉ có hiệu lực trong APK giả lập, trên đường nhận dạng tiếng Việt offline của toàn chuỗi và luồng wake. Đường 7 câu và bản online giữ cấu hình cũ. Kiểm tra `arenaDisabled=1` trong kết quả trước khi đối chiếu. Build và cài xong mới đo. Dùng thư mục mới cho mỗi APK.

~~~powershell
Invoke-DriveExclusive -Owner 'M1.5 allocator' -Task {
    ./tools/emulator-install.ps1 -NoArena -OptimizedEncoder "$lab/extended.onnx" -CabinEncoder "$lab/r4-extended.onnx" `
        -OrtEncoder "$lab/r4.ort" -WakePrefix "$lab/prefix/wake-prefix.f32" `
        -MusicVerifier "$lab/music-veto.f32" -MusicBed "$lab/music-veto-bed.f32"
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/long-no-arena" -Sets test -Profiles BACKGROUND `
        -Models vi-r4-opt,vi-r4-ort -Threads 1 -Repeats 3
    & $python tools/pipeline_report.py --require-zero "$lab/long-no-arena"
    if ($LASTEXITCODE) { throw 'Review long utterances' }
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/short-no-arena" -Sets validation -Profiles BACKGROUND `
        -Models vi-r4-opt,vi-r4-ort -Threads 1 -Repeats 10 -HostCounters
    & $python tools/pipeline_report.py --require-zero --repeats 10 "$lab/short-no-arena"
    if ($LASTEXITCODE) { throw 'Review repeated timings' }
}
~~~

### Nhiều bản thu dừng nhạc

[Bộ SmartRoomSimulator](M1-pause-real.md) được thử riêng. Chỉ dùng khi có quyền thử tại máy. Đặt đúng ZIP từ nguồn ở `$lab/room/speech.zip`, giữ nguyên cấu trúc. Không giải nén vào repo. Cần Python 3.11 trở lên, NumPy, soundfile, model và hai bộ trọng số của cấu hình BACKGROUND. Dùng `$heldBed` ở trên cho nhạc thử, tách khỏi nhạc dùng huấn luyện. Bỏ phần nhạc nếu chỉ cần bản gốc và nhiễu. Mỗi lệnh prepare tạo ZIP một lần, không ghi đè. Lần phát lại dùng thư mục kết quả mới.

~~~powershell
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'M1.1 room speech' -Task {
    & $python tools/room_samples.py prepare $lab
    if ($LASTEXITCODE) { throw 'Check source version and duplicate counts' }
    & $python tools/room_samples.py prepare $lab --music $heldBed
    if ($LASTEXITCODE) { throw 'Check original music bed' }
    foreach ($group in 'pause','rivals','music') {
        $sets = @(foreach ($kind in 'pause','rivals') {
            if ($kind -ne $group -and $group -ne 'music') { continue }
            $last = if ($kind -eq 'pause') { 2 } else { 6 }
            foreach ($n in 1..$last) {
                if ($group -eq 'music') { "room/$kind$n-10db"; "room/$kind$n-0db" }
                else { "room/$kind$n"; "room/${kind}noise$n" }
            }
        })
        $models = if ($group -eq 'pause') { @('vi-r4-opt','vi-r4-ort','vi-opt') } else { @('vi-r4-opt') }
        $out = "$lab/room-check-$group"
        ./tools/emulator-pipeline.ps1 -Lab $lab -Output $out -Sets $sets -Models $models -Profiles BACKGROUND
        & $python tools/room_samples.py report $out
        if ($LASTEXITCODE) { throw 'An action was accepted or a report is invalid' }
    }
}
~~~

Không cộng mẫu lặp giữa các điều kiện hay các model. Với câu dừng, `exactConfirm` chỉ tính khi nhận đúng hai từ và cần xác nhận, `asks` gồm mọi lần cần hỏi. Mọi hành động mô phỏng ở cả hai nhóm đều làm phép thử trượt.

### Chấm riêng câu dừng, thời gian nạp và trạng thái nghỉ

Giữ khóa cho từng chuỗi. Phép thử dừng cần bản thu đã được phép dùng ở `real-stop/pause.zip` và WAV nhạc nền trong biến `$instrumental`. Tạo bộ biến thể một lần. Cách chấm `--pause --require-zero` yêu cầu không tự chấp nhận kể cả nhãn PAUSE. Một lần hỏi lại đúng lời vẫn chưa hoàn thành hành động.

~~~powershell
Invoke-DriveExclusive -Owner 'M1 ambiguous pause' -Task {
    & $python tools/field_samples.py $lab pause --music $instrumental
    if ($LASTEXITCODE) { throw 'Pause conditions' }
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/pause-check" -Models vi-r4-opt,vi-opt `
        -Profiles REPEAT -Sets real-stop/conditions
    & $python tools/pipeline_report.py --pause --require-zero "$lab/pause-check"
    if ($LASTEXITCODE) { throw 'Pause should require confirmation' }
}
~~~

Trên Windows, `-HostCounters` lấy số đo hệ thống trước và sau từng lô, gồm cả khâu chép tệp và giải mã. Bỏ cờ này trên Linux. Báo cáo `--repeats` tính p95 theo hạng gần nhất, không lấy trung bình các p95. Đo nghỉ trên màn hình Lab, giữ micro và KWS tắt. Không dùng dữ liệu đó để chứng nhận lớp phủ trên xe.

~~~powershell
Invoke-DriveExclusive -Owner 'M1 timings' -Task {
    ./tools/emulator-pipeline.ps1 -Lab $lab -Output "$lab/times" -Models vi-r4,vi-r4-opt `
        -Profiles REPEAT -Sets validation -Threads 1,2 -Repeats 10 -HostCounters
    & $python tools/pipeline_report.py --require-zero --repeats 10 "$lab/times"
    if ($LASTEXITCODE) { throw 'Incomplete load trials' }
    ./tools/emulator-idle.ps1 -Output "$lab/idle.csv"
}
~~~

## Đối chiếu với BS12

Trên Windows 11 và Docker Desktop WSL2, Android báo API 33, x86_64, 1280×720, 160 dpi và chế độ 30 Hz. Zipformer VI một luồng cho cùng kết quả đúng/sai từng mẫu với báo cáo M1 của box trên hai bộ WAV đã dùng. eSpeak đạt 2/7 (ID 5 và 6), Piper đạt 4/7 (ID 2, 4, 5 và 6). Cả hai lượt đều có 10 dòng wakeId. Đây là kết quả so sánh chức năng trên bộ mẫu cố định. Tốc độ, RAM và chất lượng thu mic phải đo riêng trên BS12.

Không cần ADB hoặc BS12 khi dùng `./tools/bench.ps1 -Lab $lab -PrepareOnly -Pipeline -Models vi,vi-r4 -Set scenario -Profile STABLE`. Lệnh kiểm tra cục bộ các model, APK debug ARM64 và bộ mẫu. Khi có thiết bị và được phép thử, làm theo [quy trình cài và hoàn tác](../DELIVERY-AND-TEST.md#5-cài-thử-và-hoàn-tác-sau-phê-duyệt). Bản vật lý dùng encoder gốc. `-Stage` cài và chép tài sản, phải có phê duyệt. Mọi lệnh nhắm thiết bị dùng transport đã đối chiếu serial. ZIP tiếng nói chỉ qua vùng riêng của ứng dụng và được xóa sau lượt thử.

Sau khi chạy thành công một lượt Pipeline, nút **Thử lệnh 4 giây** dùng lại cấu hình đó. Cần tự bấm và cấp quyền micro. Sau khi cấp quyền, bấm lại để bắt đầu. Rời màn hình để hủy. Micro được nhả trước khi nạp ASR. Màn hình chỉ hiện trạng thái, mã nhãn, có hay không tham số và chỉ số kỹ thuật. Không ghi báo cáo cho lần nói này, không lưu âm hay lời nói và không gửi lệnh. Nút **Đo tín hiệu micro** vẫn dùng cho bài đo 2 giây độc lập.

## Chẩn đoán

~~~powershell
. ./tools/emulator-common.ps1
Invoke-DriveExclusive -Owner 'M1 diagnostics' -Task {
    Invoke-DriveCompose ps
    Invoke-DriveCompose logs --tail 60 android
    $container = Get-DriveContainer
    Invoke-DriveAdb shell getprop sys.boot_completed
    Invoke-DriveAdb shell wm size
    Invoke-DriveAdb shell wm density
}
~~~

- Nếu thiếu KVM, kiểm tra trên Windows bằng wsl -d docker-desktop -- ls -l /dev/kvm và xem [hướng dẫn WSL2 của dự án](https://github.com/budtmo/docker-android#WSL2-hardware-acceleration-windows-11-only). Nếu host không hỗ trợ KVM, dùng máy Linux x86_64 có KVM.
- Nếu máy chậm, dùng ./tools/emulator-start.ps1 -TimeoutSeconds 900. Nếu cổng 6080 bận, đổi cổng phía host trong Compose và dùng URL tương ứng.
- Thiết bị ảo dùng kích thước gốc ngang 1280×720, đặt hw.lcd.vsync=30 trong drive.ini. Đây là Android chung. Firmware S10A_123, hiệu năng ARM64, 30 Hz thực, micro và loa xe, phím vô lăng, camera lùi, ngủ/thức và tích hợp xe cần kiểm tra trên phần cứng thật.
