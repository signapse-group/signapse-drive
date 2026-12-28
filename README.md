# Signapse Drive

**Bản đo nội bộ M1 · Chưa đủ điều kiện thay Kiki.** Signapse Drive là trợ lý giọng nói tiếng Việt của Signapse dành cho Android Box trên ô tô. BS12 là thiết bị mục tiêu đầu tiên. Câu đánh thức và khóa ký phát hành sẽ được chọn sau khi kiểm thử.

## Tiến độ ngày 29/12/2026

| Mốc | Đã kiểm chứng | Còn mở |
|---|---|---|
| M0 · Khả thi trên BS12 | Xác nhận ARM64, Android 13, tín hiệu mic 16 kHz và ứng dụng nhận intent Maps, Spotify. | Thử phím vô lăng, mic cabin, quyền sau khởi động lại và hành động thực tế trên xe đỗ. |
| M1 · Đang thử engine | Đã chạy APK Kotlin/Sherpa-ONNX trên BS12, so sánh 3 model, đo 72 câu đọc thật và thử lệnh tổng hợp. GitHub Actions chạy build, lint và 9 kiểm thử JVM. | Chưa chốt ASR hoặc câu đánh thức. Cần giảm thời gian nạp và bộ nhớ, kiểm tra lệnh ngắn, phủ định và tên riêng bằng giọng thật trong cabin. |
| M2–M5 · Chưa triển khai | Bản lab chỉ đo, không gửi lệnh, không nghe nền và không thay trợ lý mặc định. | Chờ kết quả M1 trước khi triển khai bản bấm để nói. |

**Cấu hình thử tiếp theo** là Zipformer VI INT8, 2 luồng, giải mã greedy và đệm 200 ms trước câu dài tối đa 2 giây. Với giọng tổng hợp Piper, số lệnh đúng tăng từ 2/5 lên 4/5. Chưa xác minh lợi ích này trên lệnh người thật.

Trên 48 câu đọc FLEURS dành cho kiểm thử, greedy đạt tỷ lệ lỗi từ 8,17%, p95 giải mã 1,39 giây. Beam search giảm tỷ lệ lỗi xuống 7,98% nhưng tăng thời gian CPU 26%. Nạp model mất khoảng 5,8–6 giây và PSS quan sát được vượt 300 MiB ở câu dài.

[Cách build và kết quả vòng đầu](LAB.md) · [Chạy Lab trên Docker Android 13 khi không có BS12](emulator/README.md) · [Phân tích Zipformer VI](M1-VI.md) · [186 lượt đo](BS12-VI.csv) · [CI trên main](https://github.com/signapse-group/signapse-drive/actions/workflows/android.yml?query=branch%3Amain)

## Mục tiêu sản phẩm

**Mục tiêu** — Trên BS12, người lái chạm micro nổi, bấm phím vô lăng hoặc đọc câu đánh thức để ra lệnh bằng tiếng Việt. Nhận giọng nói và xác định lệnh ngay trên box. Khi nghỉ, mic đứng yên, không quảng cáo, không gửi thống kê. Mỗi lần gọi chỉ thực thi tối đa một hành động, kể cả khi hai nguồn kích hoạt đến cùng lúc.

- [Kiến trúc, lựa chọn model và luồng sử dụng](DESIGN.md)
- [Roadmap M0–M5, thứ tự ưu tiên và đề xuất CI](ROADMAP.md)
- [Các giai đoạn, phụ thuộc và tiêu chí nghiệm thu](DELIVERY-AND-TEST.md)

## Phạm vi thay thế

| Khả năng | Cam kết cho bản thay thế đầu tiên | Giới hạn cần xác minh |
|---|---|---|
| Nhận lệnh tiếng Việt | ASR, phát hiện khoảng nói, phân tích lệnh và báo lỗi chạy khi tắt mạng | Tên riêng, giọng địa phương và tiếng ồn cần mẫu thực tế |
| Micro nổi | Bấm để nói, bấm lại để hủy, kéo và nhớ vị trí, ẩn/hiện theo lựa chọn | Quyền vẽ đè, khả năng khởi động lại sau sleep/boot |
| Câu đánh thức | Chạy cục bộ, có công tắc và chỉ báo nghe. Dùng chung bộ xử lý với phím và mic | Cần model tiếng Việt hợp lệ, đo báo nhầm khi mở nhạc |
| Vô lăng | Kích hoạt trợ lý từ phím xe, không chiếm phím âm lượng hay chuyển bài | Chưa biết firmware gửi sự kiện chuẩn hay gọi đích danh Kiki |
| Bản đồ | Mở Maps, tìm địa điểm, dẫn đường theo câu lệnh, hỗ trợ địa điểm đã lưu | Dữ liệu địa điểm và định tuyến offline phụ thuộc ứng dụng bản đồ |
| Nhạc | Mở trình phát, phát/tạm dừng, bài trước/sau, tìm bài, nghệ sĩ hoặc thể loại | Tìm, tự phát và streaming phụ thuộc từng app, tài khoản và mạng |

**Điều kiện để thay Kiki** — Tất cả sáu dòng phải đạt các ca bắt buộc trên thiết bị thật. Bản chỉ có nút bấm là mốc thử nội bộ. Nếu phím bị firmware khóa theo package, hoặc tìm nhạc chỉ mở được app, phải ghi rõ phần thiếu và giữ Kiki làm lựa chọn dự phòng. Thời tiết, hỏi đáp mở, gọi điện và điều khiển phần cứng xe ngoài phím trợ lý chưa nằm trong phạm vi đề xuất.

## Trình tự đề nghị duyệt

1. Xác minh phím thật, đường thu mic, quyền nền sau reboot, khả năng Maps và trình phát. Chuẩn bị bộ câu thử và xác minh giấy phép model.
2. So model ASR và thử câu đánh thức trên chính BS12. Chọn theo tỷ lệ thực hiện đúng lệnh, độ trễ và tải nền. Đánh giá trước khi đầu tư giao diện đầy đủ.
3. Làm bản bấm để nói, sau đó tích hợp phím và wake word. Đo riêng từng nguồn kích hoạt và thử chung trên xe đỗ.
4. Cài song song bằng package riêng sau khi được duyệt thử trên thiết bị. Mỗi lượt đo chỉ có một trợ lý nghe nền. Có thể chuyển lại Kiki mà không gỡ bản gốc.

**Bản lab hiện tại** dùng Kotlin native, Sherpa-ONNX CPU ARM64 và bộ chấm lệnh cục bộ. Lab chỉ đo, chưa mở ứng dụng đích hay nghe nền.

Số liệu tham chiếu lấy từ các phép đo BS12 ngày 28/12/2026 và phân tích Kiki 26.12.01.03. Xem [điều kiện đo và giới hạn so sánh](DELIVERY-AND-TEST.md#2-mốc-so-sánh-và-cách-đo).
