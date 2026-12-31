# Signapse Drive

**Engine chính của bản thử BS12 là TinyASR VI đã tinh chỉnh.** [Cách build và đối chứng R4](emulator/BS12-trial.md). Giữ R4 riêng cho Lab và so sánh. Xem [kết quả PC](emulator/M1-v8-tinyasr-fit.md) và lưu ý về chép nhầm lệnh nhạc trước khi thử.

[Rà soát tầng hiểu ý và kết quả hồi quy](intent/bridge/README.md) ghi lại thay đổi sau V8. APK mới kèm trọng số tách tham số. Số liệu Lab trước đây áp dụng cho bản đã đo.

**Bản thử nội bộ M4 · Chưa đủ điều kiện thay Kiki.** Signapse Drive là trợ lý giọng nói tiếng Việt của Signapse dành cho Android Box trên ô tô. BS12 là thiết bị mục tiêu đầu tiên. Câu đánh thức và khóa ký phát hành sẽ được chọn sau khi kiểm thử.

## Dùng thử trên BS12 · 31/12/2026

[Bản thử nội bộ và checklist xe đỗ](emulator/BS12-trial.md) dùng gói riêng `com.signapse.drive.bs12test`. APK ARM64 chính chứa sẵn TinyASR VI, không cần chép model qua ADB. Giữ chạm để nói và để câu đánh thức tắt. Đã kiểm tra bản x86_64 trên Docker, chưa nghiệm thu micro hoặc tác vụ thực trên BS12. [Đối chứng V8 và đánh giá ASR](emulator/M1-joint.md) tiếp tục độc lập với bản thử.

## Tiến độ ngày 30/12/2026

**[Đánh giá M1 và quyết định chuyển mốc](emulator/M1-review.md).** Đã hoàn tất vòng Docker và bài tải 2 giờ. Đã chốt R làm nền Lab cho M2. Xem [cách thử M2](emulator/M2.md) và [điều khiển ứng dụng M3](emulator/M3.md). Các kết quả trên [giọng thật VN-SLU](emulator/M1-vnslu.md) cho thấy phải kiểm tra từ gọi trên nhiều người nói, kể cả khi bản thử nhận tốt một giọng tổng hợp.

[M1.1–M1.5](ROADMAP.md#3-phân-công-m1) đã nối đường phát lại WAV qua VAD, ASR và Intent VI trong cùng tiến trình Lab. Phiên âm thanh phụ trách ASR, VAD, wake word và công cụ Docker. Phiên Intent VI giữ dữ liệu, luật và model trong `intent/`. Các lượt đo dùng [khóa chung](emulator/README.md#dùng-chung-giả-lập). Lab chỉ mô phỏng quyết định, không gọi ứng dụng đích.

Xem [ba cấu hình VAD](emulator/M1.md), [đối chiếu Hybrid v3 và Cascade trên văn bản](intent/cascade/README.md), [thử đánh thức liên tục](emulator/M1-stream.md) và [đo toàn chuỗi](emulator/M1-integration.md). Các phép thử âm thanh dùng Android 13 API 33 x86_64 trên Docker. Còn thiếu dữ liệu cabin có đồng ý, xác minh trên ARM64 và phím thật trên xe.

| Mốc | Đã kiểm chứng | Còn mở |
|---|---|---|
| M0 · Khả thi trên BS12 | Xác nhận ARM64, Android 13, tín hiệu mic 16 kHz và ứng dụng nhận intent Maps, Spotify. | Thử phím vô lăng, mic cabin, quyền sau khởi động lại và hành động thực tế trên xe đỗ. |
| M1 · Lab | Vòng đầu trên BS12 thử 3 model và 72 câu đọc thật. Vòng Docker thử thêm Cabin R4, R1, VAD, xác minh từ gọi và nối Hybrid v3. Bản mới đã qua build, lint và 53 kiểm thử JVM cục bộ. | Đã chọn R để thử chạm nói. Chưa chốt câu đánh thức. Tỷ lệ đúng lệnh và khả năng chuyển giọng chưa đạt. |
| M2 · Chạm để nói | Giao diện, mic nổi và mô phỏng lệnh trên Docker với model ngoài APK. | Chưa thử mic cabin. Nghe nền thuộc M4. |
| M2.1 · [Giao diện BS12](prototype/README.md) | [Bốn mục cài đặt Android](emulator/M2.md), ngày/đêm và micro nổi theo [prototype](prototype/index.html). | Đối chiếu trên box và xe đỗ. |
| M3 · Điều khiển ứng dụng | [Bộ điều phối và đích thử trên Docker](emulator/M3.md). | Xác nhận Maps, trình phát, audio focus và quyền trên thiết bị thật. |
| M4 · Phím và nghe nền | [Dịch vụ, sự kiện giả và WAV trên Docker](emulator/M4.md). Mặc định tắt. | Chưa đạt KWS, chưa xác nhận phím và đường thu thật. |

**Trên BS12** đang thử Zipformer VI INT8, 2 luồng, giải mã greedy và đệm 200 ms trước câu dài tối đa 2 giây. Với giọng tổng hợp Piper, số lệnh đúng tăng từ 2/5 lên 4/5. Chưa xác minh lợi ích này trên lệnh người thật.

**Toàn chuỗi trên Docker.** [Bản L](emulator/M1-integration.md#bản-thu-khác-và-nhạc-nền) đúng 50/96 lệnh nhạc ở bản gốc và 45/96 khi thêm nhiễu 10 dB trên bản thu thứ hai của 48 người. Có 0 hành động sai trên 192 lệnh và 384 lượt âm tính trong phép thử này. [Lần kiểm tra tách người trước đó](emulator/M1-integration.md#lỗi-khi-thử-48-người-tách-riêng) từng có một hành động sai trên lệnh hợp lệ. Đã giữ cả kết quả trước và sau sửa.

**Vòng đầu trên BS12.** Trên 48 câu đọc FLEURS dành cho kiểm thử, greedy đạt tỷ lệ lỗi từ 8,17%, p95 giải mã 1,39 giây. Beam search giảm tỷ lệ lỗi xuống 7,98% nhưng tăng thời gian CPU 26%. Nạp model mất khoảng 5,8–6 giây và PSS quan sát được vượt 300 MiB ở câu dài.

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
