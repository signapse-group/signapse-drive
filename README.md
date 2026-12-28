# Signapse Drive

**Bản đo nội bộ M1 · Chưa đủ điều kiện thay Kiki.** Signapse Drive là trợ lý giọng nói tiếng Việt của Signapse dành cho Android Box trên ô tô. BS12 là thiết bị mục tiêu đầu tiên. Câu đánh thức và khóa ký phát hành sẽ được chọn sau khi kiểm thử.

- [Kết quả M0–M1 trên BS12, cách build và chạy lại](LAB.md)
- [Chạy Signapse Drive Lab trên Android 13 bằng Docker khi không có BS12](emulator/README.md)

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
