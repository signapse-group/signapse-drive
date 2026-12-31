# Signapse Drive — hướng dẫn cho phiên làm việc mới

## Bắt đầu từ đây

1. Đọc [README](README.md) để biết phạm vi, [DESIGN](DESIGN.md) để hiểu kiến trúc và [DELIVERY-AND-TEST](DELIVERY-AND-TEST.md) để chọn đúng mốc M0–M5. Kiểm tra git status và thay đổi hiện có trước khi làm việc.
2. Repo có bản Lab M1. Đọc [biên bản M0–M1](LAB.md) khi cần đối chiếu kết quả. Chỉ triển khai, cài thử hoặc đổi thiết lập thiết bị khi yêu cầu của người dùng bao gồm bước đó. Nếu làm tài liệu hoặc phân tích, ưu tiên kiểm tra chỉ đọc.
3. Đây là ứng dụng Kotlin độc lập dùng Sherpa-ONNX trên Android ARM64. Nhận diện và hiểu lệnh tiếng Việt ngay trên box. Dùng package và khóa ký riêng, không lấy mã, model, khóa hoặc dữ liệu của Kiki. Kiểm tra giấy phép từng model trước khi đóng gói.
4. Giữ micro nổi tĩnh, wake word, phím vô lăng, bản đồ và nhạc. Không thêm quảng cáo, telemetry hoặc hoạt ảnh chạy liên tục. Không giả định Maps hay Spotify hoạt động offline chỉ vì trợ lý nhận được lệnh offline.

## Hiểu ý tiếng Việt mà không học tắt

- Đọc [biên bản rà soát 272 mục](intent/bridge/README.md). Giữ số ngoại lệ trong `intent/` ở 0. Khi sửa dữ liệu, chạy `python intent/bridge/train_slots.py` rồi `python intent/bridge/train_slots.py --check`. Không sửa trực tiếp trọng số, nhãn lớp kiểm âm hoặc đáp án để qua test.
- Để model suy ra ý định và trích xuất tham số. Không thêm câu mẫu, từ khóa, regex, danh sách địa danh, tên bài hát hay ngoại lệ theo từng câu để sửa ASR, chọn, chặn hoặc ép nhận lệnh. Quy tắc áp dụng cả cho mã Android, dữ liệu cấu hình và mã sinh tự động. Không dùng nhãn, tên tệp, mã ca hoặc đáp án benchmark làm đầu vào suy luận.
- Khi gặp lỗi, thêm ca hồi quy độc lập, sửa model hoặc dữ liệu huấn luyện riêng và đo lại trên cách diễn đạt, thực thể chưa dùng để phát triển. Tách theo họ mẫu trước khi sinh biến thể. Giữ đáp án Lab ở bộ chấm. Không đưa mẫu nghiệm thu vào tập học.
- Cho phép chuẩn hóa chung, kiểm tra kiểu, khoảng âm lượng, quyền, ứng dụng đã cài, hành động hỗ trợ, độ tin cậy và trạng thái phiên. Đưa lời nhắc UI vào tài nguyên Android. Giữ các chốt an toàn cũ đến khi có đối chứng thay thế, không mở rộng luật theo câu.
- Chạy `python tools/check_nlu.py` và `python -m unittest discover -s tools -p test_check_nlu.py` trước khi bàn giao. CI kiểm tra tĩnh Kotlin/Java. Chỉ xóa mục tương ứng trong `tools/nlu_legacy.txt` khi bỏ mã cũ. Không thêm ngoại lệ, cập nhật dấu vân tay để qua CI hay chuyển luật sang nơi khác. Review riêng đường dữ liệu và khả năng tổng quát hóa.

## Giao diện M2.1

Đọc [prototype BS12](prototype/README.md) và mở [bản mẫu](prototype/index.html) trước khi sửa UI. Đối chiếu bốn mục, hai chế độ màu và micro nổi ở 1280 × 720 theo [M2.1](emulator/M2.md). Giữ điều phối M2–M4, quyền Android và trạng thái nghe nền thực. Không đưa trình mô phỏng web vào APK.

## Phân công M1 và Docker

- Theo [lộ trình M1.1–M1.5](ROADMAP.md#3-phân-công-m1), phiên âm thanh phụ trách ASR, VAD, wake word và công cụ Docker chung. Phiên Intent VI phụ trách dữ liệu, model, luật và benchmark trong `intent/`. Giữ bộ chấm Lab để đối chứng. Không tự nối hai tầng hoặc thay kết quả của phiên kia.
- Dùng PowerShell 7 và [khóa Docker chung](emulator/README.md#dùng-chung-giả-lập). Mỗi script mới phải bọc cả lượt trong `Invoke-DriveExclusive` từ `tools/emulator-common.ps1`, kể cả biên dịch phục vụ lượt đo, chép tệp, chạy, đọc kết quả và dọn tệp. Với chuỗi nhiều script, bọc cả chuỗi một lần trong cùng tiến trình. Không gọi Docker/ADB riêng để chen vào khi đang chờ khóa. Phải giữ khóa khi khởi động lại, cài hoặc dừng giả lập. Không dừng tiến trình của phiên khác.
- Khi đối chiếu hiệu năng, không chạy thêm Gradle, huấn luyện nặng hay thao tác noVNC trong lượt đo. Chỉ số từ hai phiên riêng không phải số đo toàn chuỗi.

## Khi cần test mà không có BS12

Nếu thiếu box hoặc không xác minh được transport BS12, dùng Docker-Android cho các bài test phù hợp. Không cần ghép đôi lại box để chạy giả lập. Xem [hướng dẫn Docker-Android](emulator/README.md) để chuẩn bị máy mới, KVM, SDK và bộ mẫu. Chạy bằng PowerShell 7 tại thư mục gốc repo.

~~~powershell
./tools/emulator-start.ps1
./tools/emulator-install.ps1
./tools/emulator-test.ps1
~~~

Start dùng lại container đang chạy. Install build và cài APK x86_64, chạy lại sau khi sửa code. Test không tham số chỉ kiểm tra tiến trình và LabActivity ở phía trước. Khi kiểm tra giao diện, mở [noVNC](http://localhost:6080/?autoconnect=true&resize=scale). Script dùng ADB bên trong container. Để dành `tools/bench.ps1` và `-t $bsTransport` cho box thật.

Khi kiểm tra nhận diện tiếng Việt và wake word, chạy thêm các lệnh sau với bộ mẫu trên máy Windows này. Trên máy mới, đặt `$lab` theo thư mục đã chuẩn bị và chỉ chạy dòng Piper khi có bộ mẫu tương ứng.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools\drive-lab'
./tools/emulator-test.ps1 -Lab $lab
./tools/emulator-test.ps1 -Lab $lab -Clips "$lab/neural/clips"
~~~

Ghi rõ kết quả trên giả lập Android 13 API 33 x86_64, bộ mẫu, số câu đúng trên 7 và 10 kết quả so khoảng cách wake word mỗi lượt. Script chạy xong không có nghĩa nhận diện đúng tất cả. Để lại các bài phụ thuộc firmware S10A_123, hiệu năng ARM64, micro thật và tích hợp xe cho box hoặc xe đỗ.

Chỉ chạy `./tools/emulator-stop.ps1` khi muốn xóa container cùng APK và dữ liệu Android tạm. Giữ phiên đang dùng nếu người dùng cần xem lại.

## Môi trường BS12 đã xác minh

- Box DSB-0230, product S10A, firmware S10A_123 release-keys, Android 13 API 33. Serial Android 77d3be71, serial USB trên Windows SD77D3BE71. Màn hình 1280×720 ở 30 Hz.
- Trên máy Windows đã thiết lập, **ADB qua Wi-Fi** dùng cho shell và đo đạc. **Google Android Auto Desktop Head Unit (DHU 2.1) qua USB** dùng để xem và thao tác bằng chuột. Hai kết nối độc lập, có thể chạy đồng thời. Có hình DHU không chứng minh có ADB, quyền root hay USB debugging.
- Chạy các khối PowerShell trong cùng phiên. Công cụ nằm ngoài repo. Trên máy khác cần xác nhận lại đường dẫn, driver và ghép đôi ADB.

~~~powershell
$root = Join-Path $env:LOCALAPPDATA 'BS12-Tools'
$adb = Join-Path $root 'tools\platform-tools\adb.exe'
$dhu = Join-Path $root 'dhu'
Test-Path -LiteralPath $adb
Test-Path -LiteralPath (Join-Path $dhu 'desktop-head-unit.exe')
Get-Process desktop-head-unit -ErrorAction SilentlyContinue |
    Select-Object Id, Responding, MainWindowTitle
Get-PnpDevice -PresentOnly |
    Where-Object InstanceId -Match '\\SD77D3BE71$' |
    Format-Table Status, Service, FriendlyName, InstanceId
& $adb devices -l
~~~

## ADB qua Wi-Fi

### Chọn đúng box trước khi chạy lệnh

Nếu đã có dòng trạng thái **device**, ưu tiên dùng lại. Trên máy này đã thấy đồng thời một dòng IP:cổng và một dòng adb-77d3be71-…._adb-tls-connect._tcp. Cả hai có thể là cùng một box. Nếu cần đối chiếu, so ro.serialno và boot_id của từng transport bằng lệnh chỉ đọc. Không chạy tác vụ hai lần.

Khối sau chọn một kết nối theo model, trạng thái và serial. Nếu không khớp, dừng và xem mục kết nối lại. Dùng tên biến bsTransport, không dùng biến tự động PID của PowerShell.

~~~powershell
$bsTransport = $null
foreach ($line in (& $adb devices -l)) {
    if ($line -notmatch '^\S+\s+device\s+.*model:DSB_0230\b.*transport_id:(\d+)') { continue }
    $candidate = $Matches[1]
    $serial = & $adb -t $candidate shell getprop ro.serialno
    if ($LASTEXITCODE -eq 0 -and "$serial".Trim() -eq '77d3be71') {
        $bsTransport = $candidate
        break
    }
}
if (-not $bsTransport) { throw 'Không có transport BS12 đã xác minh. Kiểm tra ADB Wi-Fi.' }
& $adb -t $bsTransport shell 'getprop ro.product.model; getprop ro.build.display.id; getprop ro.build.version.sdk; cat /proc/sys/kernel/random/boot_id; id -u'
~~~

Luôn dùng **-t $bsTransport** cho lệnh nhắm vào box. Chọn lại sau reboot, mất mạng hoặc khi ADB báo không tìm thấy transport. UID 0 từng được xác minh trên máy này, không mặc định mọi phiên đều có root. Không thiết kế ứng dụng phụ thuộc root.

### Khi chưa có kết nối

1. Kiểm tra PC và BS12 cùng mạng Wi-Fi có thể liên lạc. Trên box, mở **Thiết lập → Tùy chọn cho nhà phát triển → Gỡ lỗi qua Wi-Fi** bằng DHU nếu cần. Nếu phải bật gỡ lỗi hay ghép đôi mới, chỉ làm trong phạm vi được phép. Không quét mạng hoặc đoán cổng 5555.
2. Kiểm tra dịch vụ đã phát hiện. Danh sách mDNS trống vẫn có thể đi kèm kết nối đang hoạt động trong devices -l.

~~~powershell
& $adb mdns services
& $adb devices -l
~~~

3. Nếu PC chưa được ghép đôi, chọn **Ghép nối thiết bị bằng mã ghép nối** trên box. Chạy riêng khối sau, nhập IP:cổng trong hộp ghép đôi rồi nhập mã khi ADB hỏi. Không đưa mã vào lịch sử lệnh, log hay Git. Bỏ qua bước này nếu PC đã ghép đôi.

~~~powershell
$pairEndpoint = Read-Host 'IP:cổng trong hộp ghép đôi'
& $adb pair $pairEndpoint
~~~

4. Nếu ADB chưa tự nối, trở về trang chính **Gỡ lỗi qua Wi-Fi**. Dùng **IP và cổng kết nối** ở trang này, khác cổng ghép đôi. Cổng có thể thay đổi sau reboot. Không lưu IP, mã hay transport_id cố định.

~~~powershell
$connectEndpoint = Read-Host 'IP:cổng kết nối trên trang Gỡ lỗi qua Wi-Fi'
& $adb connect $connectEndpoint
& $adb devices -l
~~~

5. Chạy lại khối chọn transport. Nếu offline hoặc unauthorized, kiểm tra trạng thái trên box và xác nhận PC được tin cậy. Không xóa khóa, ngắt toàn bộ thiết bị hay khởi động lại ADB server chỉ để xử lý một transport lỗi.

## DHU qua USB

1. Dùng cáp truyền dữ liệu. Xem kết quả kiểm tra PowerShell ở đầu tài liệu. Nếu **Android Auto - Desktop Head Unit** đang có hình cập nhật và nhận chuột, dùng lại. Không mở phiên thứ hai.
2. Nếu chưa mở, dùng lối tắt sau.

~~~powershell
Start-Process -FilePath (Join-Path $root 'BS12 USB.lnk')
~~~

Nếu không có lối tắt, dùng lệnh tương đương **thay cho** lệnh trên. Giữ serial viết thường, bản DHU này từng bỏ qua thiết bị khi dùng chữ hoa.

~~~powershell
Start-Process -FilePath (Join-Path $dhu 'desktop-head-unit.exe') -WorkingDirectory $dhu -ArgumentList '--usb=sd77d3be71 --config=config\default_720p.ini --aoa_audio_mode=0'
~~~

3. Cấu hình đã chạy là 720p30, 160 dpi, touch bật. Nếu thấy “Restart to screen calibration”, chờ box tự khởi động lại (từng mất khoảng 28 giây), kiểm tra USB và mở lại DHU nếu cửa sổ đã đóng. Chọn lại transport ADB.
4. Khi được phép thao tác UI, xác nhận hình thay đổi và bấm được bánh răng **Thiết lập**. Log “Attached!” hoặc “Verify returned: ok” chỉ xác nhận bắt tay. Không suy ra âm thanh xe và phím thật hoạt động từ hình DHU.

| USB của đúng serial SD77D3BE71 | Cách nhận diện và xử lý |
|---|---|
| 18D1:4EE1 | Trước Accessory. Thiết bị gốc dùng MTP. DHU đã dùng WinUSB để chuyển chế độ. |
| 18D1:2D00 | Android Open Accessory. Đã stream thành công với Status OK, Service WINUSB. Tên hiển thị có thể là Pixel. |

Nếu DHU không thấy box, kiểm tra cáp, serial, VID:PID và driver của đúng chế độ. Mỗi chế độ có driver riêng. Không đổi driver toàn máy. Chỉ khi có yêu cầu khôi phục truyền tệp mới đóng DHU, rút/cắm lại để về 4EE1 và chọn MTP USB Device của Microsoft nếu cần. Xác minh WUDFWpdMtp và wpdmtp.inf. Không gán MTP cho 2D00. Không chạy lại các script thử cũ bs12.ps1, round.ps1, accessory.ps1 hoặc stream.ps1 trong BS12-Tools vì có timer và tệp cờ cũ.

## Đo và bảo toàn trạng thái

- Kiki gốc có package ai.zalo.kiki.car. Mẫu tham chiếu trước đây khi chỉ có mic là 1,31% một lõi và 0 khung mới mỗi giây. Khi có gợi ý động là 24,91% và 28,37 khung/s. Đây là số lịch sử của Kiki, chưa phải số đo Signapse Drive. So riêng lúc bật và tắt wake word.
- Kiểm tra chỉ đọc sau khi chọn transport. Khi đo app mới, xác nhận applicationId thực tế trước khi thay tên gói. Không reset bộ đếm giữa các mẫu.

~~~powershell
& $adb -t $bsTransport shell 'pidof ai.zalo.kiki.car; cat /proc/uptime; getconf CLK_TCK'
& $adb -t $bsTransport shell dumpsys meminfo ai.zalo.kiki.car
& $adb -t $bsTransport shell dumpsys gfxinfo ai.zalo.kiki.car
~~~

- Trước khi thử thay thế, ghi lại trợ lý mặc định, quyền, gán phím, trạng thái nghe và cách hoàn tác. Giữ bộ Kiki gốc và dữ liệu. Mỗi lượt chỉ một trợ lý nghe nền. Không sửa firmware hoặc quyền hệ thống để vượt hạn chế của xe.
- Không commit APK gốc, thông tin ghép đôi, khóa ký, dữ liệu tài khoản, âm thanh hay transcript. Ghi rõ kết quả nào đo trên PC/DHU và kết quả nào đã xác nhận trên xe đỗ. Phím vô lăng, âm thanh xe, camera lùi và ngủ/thức phải kiểm tra trên xe thật.
