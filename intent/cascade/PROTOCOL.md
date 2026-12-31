# Đo Cascade và Hybrid v3

## Phạm vi

Chỉ đo tầng hiểu lệnh trên văn bản. Không chạy micro, wake word, ASR, tác vụ xe hoặc phát nhạc. Không ghi thông tin tài khoản hay lời nói người dùng. Cả hai dùng cùng [trọng số v3](../v3/manifest.csv), danh sách ứng dụng giả lập, cách chuẩn hóa và [bộ lọc v2](../v2/IntentVi.kt). [Hybrid](../v3/Fusion.kt) tách hàm nhận gợi ý có sẵn và hàm kiểm tra cuối để hai kiến trúc dùng chung. Bộ kiểm toán so từng nhãn, quyết định, lý do và tham số của Hybrid với [bản đo v3](../v3/android.csv).

[Cascade](Cascade.kt) xử lý một lệnh tại một thời điểm.

1. Khớp trọn câu với lệnh trực tiếp, tên app đã biết hoặc cú pháp đặt mức. Qua kiểm tra cuối, kể cả giới hạn tham số.
2. Với các câu khác, chạy fastText. Nếu chênh lệch hai xác suất cao nhất từ 0,90 và không có gợi ý mâu thuẫn, bỏ qua SVM. Ngưỡng 0,90 là giả thuyết chọn trước phép đo, không phải xác suất lệnh đúng.
3. Khi còn nghi ngờ, nạp SVM nếu cần, dùng lại kết quả fastText và gọi cùng hàm phối hợp của Hybrid. SVM vẫn ở trong bộ nhớ sau lần gọi đầu. Mọi nhánh chỉ trả ứng viên, không thực thi.

## Cách đo

Mỗi cặp gồm hai tiến trình app_process mới, đảo thứ tự sau mỗi cặp. Hai tiến trình trong một cặp nhận cùng hoán vị 512 câu. Vòng chấm đúng sai kiểm tra cả 845 câu, sau đó làm nóng 6 vòng và đo 12 vòng × 512. So sánh trung vị của 6 lượt cho mỗi kiến trúc, không lấy chung các mẫu của các tiến trình. Không loại lượt chậm. Mỗi lượt phải lặp lại đúng đầu ra của lượt đầu.

- Nhãn trên 512 câu của test, fresh, holdout và confirm. Đo trước bộ lọc. 464 câu là lệnh hợp lệ và 48 câu phải chặn. Cộng thêm 237 ca stress, risk và safety để chấm 285 câu âm tính. Báo dev riêng. Đây là dữ liệu tổng hợp đã dùng từ v3, không phải kiểm chứng giọng thật độc lập.
- Chỉ 46 câu có đáp án tham số. Đếm đúng khi quyết định giữ đúng nhãn lẫn giá trị. Các câu còn lại chỉ chấm nhãn. Kiểm tra từ chối và tỷ lệ giữ riêng để không nâng điểm bằng cách bỏ lệnh.
- Độ trễ dùng System.nanoTime. Chi phí CPU là thời gian trung bình trên mỗi câu theo Debug.threadCpuTimeNanos và Process.getElapsedCpuTime. Chỉ số tiến trình gồm cả các luồng JIT và GC trong vòng đo. Đây không phải phần trăm CPU khi lái xe.
- Debug.getPss đo toàn bộ tiến trình trước khởi tạo, sau nạp, sau làm nóng, ngay sau đo và sau yêu cầu GC. Các mốc trừ ngay sau đo đều yêu cầu GC và đợi 100 ms, không đảm bảo thu hồi hết. Delta tính trong từng tiến trình trước khi lấy trung vị. VmHWM là đỉnh RSS, không phải PSS hay RAM riêng model.
- Thời gian khởi tạo không gồm tạo tiến trình hay đọc CSV. Đo riêng câu đầu “mở nhạc” và lần Cascade cần SVM đầu tiên. Chi phí gọi lần đầu có cả khởi tạo lớp và JIT. Thời gian đo chịu ảnh hưởng của tải máy chủ và lập lịch giả lập.

## Chạy lại

Từ gốc repo trên PowerShell 7 với JDK 17, Kotlin trong Gradle wrapper 8.11.1 đã tải, Android SDK 35, Python và [Docker-Android](../../emulator/README.md) đang hoạt động.

~~~powershell
./tools/emulator-start.ps1
./intent/cascade/run.ps1
py intent/cascade/audit.py
~~~

Script dùng ADB bên trong container, biên dịch Kotlin thành DEX và chỉ đẩy mã đo, trọng số và câu tổng hợp vào thư mục tạm. Không thay APK. Không dùng script này để nhắm tới thiết bị thật.
