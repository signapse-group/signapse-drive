# Signapse Drive BS12 · thử nội bộ khi xe đỗ

Ứng dụng **Signapse Drive BS12** có mã gói `com.signapse.drive.bs12test`, phiên bản 0.4-m4. Bản ARM64 ký debug ngày 31/12/2026 có SHA-256 `0F6510F52C4DB54663C7B0E858855CF9B5BFB1CBE14D781434311C41B2FA658C`, 100.388.996 byte. Tệp cục bộ nằm ở `build/bs12/Signapse-Drive-BS12-R-0F6510F52C.apk`. Giữ APK và model ngoài Git. Chỉ thử nội bộ, chưa phê duyệt phân phối thương mại.

## Lần thử đầu

1. Đỗ xe, giữ trợ lý mặc định và phím hiện tại. Ghi lại trạng thái nghe của Kiki. Cài song song APK ARM64 trên đúng BS12 đã xác minh theo [AGENTS](../AGENTS.md). Nếu đã có gói thử thì kiểm tra chữ ký và phiên bản trước khi thay. Không gỡ Lab hoặc Kiki.
2. Mở **Signapse Drive BS12**, đợi ứng dụng kiểm tra và chép 12 tệp R vào vùng dữ liệu riêng. Chọn **Xem quyền → Quyền micro**, cho phép khi dùng ứng dụng. Để **Câu đánh thức** tắt. Trở về **Trợ lý**.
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

## Đối chiếu Docker

Android 13 API 33 x86_64, 1280 × 720, firmware giả lập TE1A.240213.009. APK kiểm tra `5779E6D5CEC4901D38FB8C7F53555A36AA202893CDD2A12E1AC6682987F015D7`. Đã xác minh chữ ký hai APK, băm 12 tài sản giống nhau và băm từng tệp sau cài mới. Bản ARM64 không có instrumentation hay LabActivity. Không yêu cầu quyền INTERNET. Cả hai dùng R và có giao diện riêng cho lần nạp đầu. Không dùng V8, không kèm WAV.

* 84/84 kiểm thử JVM đạt. Lint 0 lỗi, 22 cảnh báo. Đã xem bốn màn hình, ngày/đêm và hộp thoại xin quyền. Kiểm tra xong, quyền mic và thông báo trên giả lập đều chưa được cấp, dịch vụ nghe nền tắt.
* [Mô phỏng bằng WAV](BS12-trial-smoke.csv) gồm 5 câu dương và 2 âm mỗi giọng. Piper đúng 6/7, từ chối lệnh dừng. eSpeak đúng 2/7, chỉ hai câu âm. Mỗi dòng lưu đủ 10 khoảng cách tiền tố theo thứ tự 8, 9, 10, 0–6. Infinity ở mẫu Piper quá ngắn. Đây là khoảng cách DTW, không phải tỷ lệ đánh thức. Lần đầu công cụ kiểm tra yêu cầu mọi giá trị hữu hạn nên dừng ở Piper. Đã sửa công cụ để chỉ chấp nhận vô cực khi thiếu khung.
* [M3 và M4](BS12-trial-integration.txt) dùng đích mô phỏng. Đã kiểm tra chặn gửi trùng, hủy, thiếu quyền, từ chối, đích ngoại tuyến, phím giả, TTS, dừng, cuộc gọi, mất mic và màn hình tắt. Phím giả và câu nói liền mở đúng một lần. Ngắt 700 hoặc 1.200 ms bị từ chối. Lần thử đầu M3 thiếu tên lớp đầy đủ trong manifest kiểm thử, đã sửa và chạy lại cả chuỗi. Chưa xác minh tín hiệu mic, audio focus, nhiệt, hiệu năng ARM64 hoặc firmware xe.

## Tái lập

PowerShell 7 ở gốc repo, JDK 21, SDK 35, Sherpa AAR và bộ mẫu đã chuẩn bị theo [hướng dẫn Docker](README.md). Cần hai ứng dụng mô phỏng [M3](M3.md) khi dùng `-Integration`. Dùng môi trường thử riêng không có gói trial khác. Script dừng nếu mã băm gói đã cài khác bản build.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
./tools/bs12-trial.ps1 -Lab $lab -Build -DockerTest -Integration -KeepInstalled
~~~

Chỉ dùng `-Build` để xuất APK và tệp SHA-256, không cài. Hai biến thể thử chỉ tồn tại khi truyền `-PtrialLab`. Không đổi khóa, tài khoản, trợ lý hoặc quyền của box. Không lưu âm thanh, câu nói cá nhân, địa chỉ hoặc thông tin ghép đôi vào báo cáo.
