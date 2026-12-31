# Signapse Drive BS12 · thử nội bộ khi xe đỗ

| Bản thử | Package | Nhận lệnh |
|---|---|---|
| Chính | com.signapse.drive.bs12test | TinyASR VI tinh chỉnh, API file beam 4, một luồng |
| Đối chứng | com.signapse.drive.r4control | R4 Extended, joiner gốc như APK R cũ, beam 16, một luồng |

Trên giả lập, bản chính dùng com.signapse.drive.tinytest để giữ nguyên ứng dụng thử cũ. Hai APK dùng chung mã Replay, kiểm âm, Intent VI, kiểm tra phiên và luồng xác minh sau từ gọi. Không chạy hai bộ thu đồng thời. Bản chính chỉ chứa trọng số ASR TinyASR. Nếu thiếu model hoặc lỗi JNI thì báo lỗi, không đổi sang R4. Sherpa vẫn phục vụ VAD và đường nghe nền. Các biến thể Lab không đóng gói model vẫn giữ cấu hình đối chứng cũ. Bản R4 đối chứng khác joiner V6 của thí nghiệm V8.

**Chỉ thử nội bộ.** Trên [V8 PC](M1-v8-tinyasr-fit.md), TinyASR tinh chỉnh đã chép 274/3.655 mẫu âm tính thành lệnh nhạc. Chưa xác nhận mức thực thi nhầm trên xe. Không thay trợ lý mặc định. Khi cài cập nhật gói thử cũ, các tệp R4 có sẵn trong dữ liệu riêng có thể còn trên đĩa nhưng không được nạp bởi bản chính.

## Chuẩn bị TinyASR

Dùng PowerShell 7, Rust GNU x64 có các target aarch64-linux-android và x86_64-linux-android, Android NDK r27d cho Windows. Đặt NDK ở thư mục tiny-v8/android/android-ndk-r27d trong Lab hoặc truyền -Ndk. Máy Lab này có Rust cục bộ ngoài Git, cần đặt biến trong cùng phiên nếu rustup không có trong PATH.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$env:RUSTUP_HOME="$lab/tiny-v8/rustup"
$env:CARGO_HOME="$lab/tiny-v8/cargo"
$env:Path="$env:CARGO_HOME/bin;$env:Path"
~~~

Nguồn [TinyASR Apache-2.0](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84) nằm trong tiny-v8/native của Lab. Lấy src, include/tinyasr.h, LICENSE và Cargo.toml của commit trên. Bản Lab có crate-type gồm rlib và cdylib thay cho rlib và staticlib để chạy benchmark PC. Công cụ Android chỉ định staticlib riêng. Kiểm từng tệp theo gradle/tinyasr.sha256. Dùng trọng số riêng tiny-v8/fit1/vi-tdt.tzf.gz đã chọn, không thay bằng model nguyên bản. Xem SHA-256 bản nén trong biên bản V8. Script giải nén ngoài Git và Gradle kiểm lại SHA-256 của model trước khi đóng gói. Không cần Rust hay NDK để build bản đối chứng.

## Lần thử đầu

1. Đỗ xe, giữ trợ lý mặc định và phím hiện tại. Ghi lại trạng thái nghe của Kiki. Cài song song APK ARM64 trên đúng BS12 đã xác minh theo [AGENTS](../AGENTS.md). Nếu đã có gói thử thì kiểm tra chữ ký và phiên bản trước khi thay. Không gỡ Lab hoặc Kiki.
2. Mở **Signapse Drive BS12**, đợi ứng dụng kiểm tra và chép 9 tệp của bản TinyASR hoặc 12 tệp của bản R4 vào vùng dữ liệu riêng. Chọn **Xem quyền → Quyền micro**, cho phép khi dùng ứng dụng. Để **Câu đánh thức** tắt. Trở về **Trợ lý**.
3. Chạm **Thử lệnh**. Chờ **Đang nghe…** rồi nói một câu. Chạm lại để hủy. Thử từng câu trong bảng. Kiểm tra màn hình và âm thanh thực tế sau mỗi lượt. Maps và Spotify có thể cần mạng hoặc tài khoản dù nhận dạng giọng nói chạy trên thiết bị.
4. Nếu cần, bật **Micro nổi** và cấp quyền hiển thị trên ứng dụng khác. Chọn **Thử chạy nền**, kéo mic, chạm mic khi Maps đang mở và kiểm tra hủy. Mic nổi không đồng nghĩa với nghe nền liên tục.
5. Để thử điều khiển phiên nhạc, mở Spotify và phát một bài trước. Chọn **Ứng dụng mặc định → Quyền nhạc**. Đây là quyền truy cập thông báo tùy chọn của Android. Chỉ cấp cho đúng ứng dụng khi đồng ý. Bản thử ưu tiên Maps và Spotify, các lựa chọn hiển thị khác chưa bảo đảm điều phối. Video và tự khởi động cùng box chưa hỗ trợ.

| Thử | Cần quan sát |
|---|---|
| Mở bản đồ | Đúng Google Maps, chỉ mở một lần |
| Chỉ đường đến Hà Nội | Đúng điểm đến. Phải xác minh trên Maps ngay cả khi Drive đã gửi yêu cầu |
| Bài tiếp theo | Đổi đúng một bài, phát tiếp. Khi thiếu quyền hoặc thiếu phiên nhạc thì không gửi nhầm |
| Mở nhạc | Kiểm tra trạng thái phát thực tế |
| Dừng nhạc | Có thể bị từ chối. Giữ sẵn nút dừng của trình phát |
| Im lặng, hủy, gọi điện hoặc mất mic | Không thực thi lệnh muộn |

Chỉ thử **Trợ lý ơi, mở bản đồ** sau khi xác nhận không có trợ lý khác nghe nền, đã cấp quyền micro và thông báo. Nói liền câu. Nếu hai trợ lý có thể cùng nghe thì bỏ qua bước này. Không thay ánh xạ phím hoặc trợ lý mặc định để ép thử. Với phím thật, kiểm tra riêng thao tác ngắn, dài, phím nhạc và trạng thái sau ngủ/thức. Dừng thử nếu có lệnh tự chạy, sai điểm đến hoặc mic không dừng.

**Kết thúc** — Tắt câu đánh thức hoặc chọn **Dừng ngay** trên thông báo, tắt mic nổi và trợ lý. Nếu đã cấp quyền đặc biệt thì thu hồi trong cài đặt Android. Có thể gỡ riêng Signapse Drive BS12. Kiểm tra lại trạng thái trợ lý, phím và trình phát như trước. Không cần đổi model trong Lab.

## So sánh sau khi chuyển sang TinyASR

[Quyết định từng mẫu và 10 khoảng cách DTW mỗi lượt](BS12-engine-smoke.csv). Android 13 API 33 x86_64 trên Docker, cùng 5 câu dương và 2 câu âm. Khoảng cách theo thứ tự 8, 9, 10, 0–6. Infinity do mẫu thiếu khung. Không dùng khoảng cách này làm tỷ lệ nhận wake word.

| Engine | eSpeak | Piper | Chấp nhận sai |
|---|---:|---:|---|
| TinyASR VI tinh chỉnh | 1/7 | 6/7 | 0/14 |
| R4 đối chứng | 1/7 | 6/7 | 1/14, sai tham số OPEN_APP trên mẫu eSpeak 0 |

R4 trượt kiểm tra an toàn. Mẫu sai chỉ được mô phỏng, không gửi lệnh. Cả hai từ chối lệnh dừng nhạc Piper. Với eSpeak, cả hai chỉ chấm đúng câu âm thứ hai. Không suy rộng kết quả từ 14 mẫu tổng hợp sang cabin.

Đã chạy lại [M3 và M4](BS12-tiny-integration.txt) trên APK giả lập cuối 31BA68AA77. Phím giả, câu nói liền, ngắt 700 ms và 1.200 ms đều mở bản đồ đúng một lần. Hủy, mất mic, cuộc gọi, TTS và ngủ đều dừng. APK ARM64 có SHA-256 `2A1C7B94E8230A50824E99DA569ED387C242FE203BF3807E13D840DBBC2614CB`. Chưa cài lên BS12.

## Đối chiếu Docker lịch sử của R trước khi đổi engine

Android 13 API 33 x86_64, 1280 × 720, firmware giả lập TE1A.240213.009. APK kiểm tra `5779E6D5CEC4901D38FB8C7F53555A36AA202893CDD2A12E1AC6682987F015D7`. Đã xác minh chữ ký hai APK, băm 12 tài sản giống nhau và băm từng tệp sau cài mới. Bản ARM64 không có instrumentation hay LabActivity. Không yêu cầu quyền INTERNET. Cả hai dùng R và có giao diện riêng cho lần nạp đầu. Không dùng V8, không kèm WAV.

* 84/84 kiểm thử JVM đạt. Lint 0 lỗi, 22 cảnh báo. Đã xem bốn màn hình, ngày/đêm và hộp thoại xin quyền. Kiểm tra xong, quyền mic và thông báo trên giả lập đều chưa được cấp, dịch vụ nghe nền tắt.
* [Mô phỏng bằng WAV](BS12-trial-smoke.csv) gồm 5 câu dương và 2 âm mỗi giọng. Piper đúng 6/7, từ chối lệnh dừng. eSpeak đúng 2/7, chỉ hai câu âm. Mỗi dòng lưu đủ 10 khoảng cách tiền tố theo thứ tự 8, 9, 10, 0–6. Infinity ở mẫu Piper quá ngắn. Đây là khoảng cách DTW, không phải tỷ lệ đánh thức. Lần đầu công cụ kiểm tra yêu cầu mọi giá trị hữu hạn nên dừng ở Piper. Đã sửa công cụ để chỉ chấp nhận vô cực khi thiếu khung.
* [M3 và M4](BS12-trial-integration.txt) dùng đích mô phỏng. Đã kiểm tra chặn gửi trùng, hủy, thiếu quyền, từ chối, đích ngoại tuyến, phím giả, TTS, dừng, cuộc gọi, mất mic và màn hình tắt. Phím giả và câu nói liền mở đúng một lần. Ngắt 700 hoặc 1.200 ms bị từ chối. Lần thử đầu M3 thiếu tên lớp đầy đủ trong manifest kiểm thử, đã sửa và chạy lại cả chuỗi. Chưa xác minh tín hiệu mic, audio focus, nhiệt, hiệu năng ARM64 hoặc firmware xe.

## Tái lập

PowerShell 7 ở gốc repo, JDK 21, SDK 35, Sherpa AAR và bộ mẫu đã chuẩn bị theo [hướng dẫn Docker](README.md). Cần hai ứng dụng mô phỏng [M3](M3.md) khi dùng `-Integration`. Dùng môi trường thử riêng không có gói trial khác. Script dừng nếu mã băm gói đã cài khác bản build.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
./tools/tinyasr-android.ps1 -Lab $lab
./tools/bs12-trial.ps1 -Lab $lab -Build -DockerTest
./tools/bs12-trial.ps1 -Lab $lab -Build -DockerTest -R4Control
~~~

Bản chính xuất APK trong app/build, bản đối chứng trong build/r4-control. Bản sao ARM64 kèm SHA-256 và hai báo cáo smoke-TinyASR.csv, smoke-R4.csv nằm trong build/bs12. Dùng -DockerTest riêng cho từng bản đã build để đo lại. Dùng -Integration cho bản chính với đích giả M3 và M4. Không cấp cho cả hai ứng dụng quyền nghe nền cùng lúc.

Chỉ dùng `-Build` để xuất APK và tệp SHA-256, không cài. Hai biến thể thử chỉ tồn tại khi truyền `-PtrialLab`. Không đổi khóa, tài khoản, trợ lý hoặc quyền của box. Không lưu âm thanh, câu nói cá nhân, địa chỉ hoặc thông tin ghép đôi vào báo cáo.
