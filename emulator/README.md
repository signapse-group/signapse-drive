# Signapse Drive Lab trên Docker-Android

Môi trường cho M1 khi không có BS12. Dùng [Docker-Android](https://github.com/budtmo/docker-android) bản Play Store Android 13 API 33 x86_64, màn hình ngang 1280×720, mật độ 160 dpi theo DHU. Android chạy trong container, Gradle chạy trên máy. Không cần kết nối box, ADB trên máy hay tài khoản Google để thử Lab.

## Chuẩn bị máy mới

- Windows 11 x64, ảo hóa CPU bật, WSL2 cập nhật và Docker Desktop dùng Linux containers với backend WSL2. Mở Docker Desktop lần đầu, chọn context desktop-linux. Máy ảo cần hỗ trợ nested virtualization. Cần KVM hoạt động bên trong Docker. Linux x86_64 có /dev/kvm, Docker Engine và Compose v2 cũng có thể dùng cùng Compose.
- Cài PowerShell 7 (pwsh), JDK 21, Android SDK Platform 35, Build Tools 35.0.0 và platform-tools. Có thể cài SDK bằng Android Studio SDK Manager. Đặt JAVA_HOME trỏ vào thư mục JDK và ANDROID_HOME trỏ vào SDK. Không cần cài Gradle riêng. SDK 35 dùng để build, API 33 dùng để chạy.
- Dành khoảng 15 GB trống cho Docker, SDK và bộ nhớ đệm. Cần mạng khi tải lần đầu. Lần khởi động Android đầu tiên có thể mất vài phút sau khi tải image. Dùng Docker context cục bộ. Các lệnh bên dưới chạy từ thư mục gốc repo trong PowerShell 7.

## Chạy ứng dụng

~~~powershell
docker context show
docker compose -f emulator/docker-compose.yml config -q
./tools/emulator-start.ps1
./tools/emulator-install.ps1
./tools/emulator-test.ps1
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

## Đối chiếu với BS12

Trên Windows 11 và Docker Desktop WSL2, Android báo API 33, x86_64, 1280×720, 160 dpi và chế độ 30 Hz. Zipformer VI một luồng cho cùng kết quả đúng/sai từng mẫu với báo cáo M1 của box trên hai bộ WAV đã dùng. eSpeak đạt 2/7 (ID 5 và 6), Piper đạt 4/7 (ID 2, 4, 5 và 6). Cả hai lượt đều có 10 dòng wakeId. Đây là kết quả so sánh chức năng trên bộ mẫu cố định. Tốc độ, RAM và chất lượng thu mic phải đo riêng trên BS12.

## Chẩn đoán

~~~powershell
docker compose -f emulator/docker-compose.yml ps
docker compose -f emulator/docker-compose.yml logs --tail 60 android
docker compose -f emulator/docker-compose.yml exec android adb -e shell getprop sys.boot_completed
docker compose -f emulator/docker-compose.yml exec android adb -e shell wm size
docker compose -f emulator/docker-compose.yml exec android adb -e shell wm density
~~~

- Nếu thiếu KVM, kiểm tra trên Windows bằng wsl -d docker-desktop -- ls -l /dev/kvm và xem [hướng dẫn WSL2 của dự án](https://github.com/budtmo/docker-android#WSL2-hardware-acceleration-windows-11-only). Nếu host không hỗ trợ KVM, dùng máy Linux x86_64 có KVM.
- Nếu máy chậm, dùng ./tools/emulator-start.ps1 -TimeoutSeconds 900. Nếu cổng 6080 bận, đổi cổng phía host trong Compose và dùng URL tương ứng.
- Thiết bị ảo dùng kích thước gốc ngang 1280×720, đặt hw.lcd.vsync=30 trong drive.ini. Đây là Android chung. Firmware S10A_123, hiệu năng ARM64, 30 Hz thực, micro và loa xe, phím vô lăng, camera lùi, ngủ/thức và tích hợp xe cần kiểm tra trên phần cứng thật.
