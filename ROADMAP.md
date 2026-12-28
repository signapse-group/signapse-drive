# Signapse Drive · Roadmap và kiểm thử liên tục

**Đề xuất để duyệt.** Repo hiện có đặc tả, chưa có dự án Gradle, APK hay workflow. Ưu tiên M0–M1 trong **4–7 ngày công** để quyết định có thể thay Kiki trên BS12 hay chỉ tiếp tục bản thử nội bộ. Đặt lịch thử xe đỗ ngay từ M0.

[README](README.md) xác định sáu khả năng bắt buộc. [DESIGN](DESIGN.md) mô tả kiến trúc một mô-đun Kotlin. [DELIVERY-AND-TEST](DELIVERY-AND-TEST.md) là căn cứ cho ngưỡng đo, số mẫu và hoàn tác. Tài liệu này sắp thứ tự làm việc và xác định bằng chứng cần có trước mỗi quyết định.

## 1. Các câu hỏi quyết định phạm vi

| Cần biết sớm | Cách kiểm chứng | Khi chưa đạt |
|---|---|---|
| Phím xe có gọi được app riêng? | Trên xe đỗ, đối chiếu nhấn ngắn/dài với vai trò trợ lý, tùy chọn gán app và sự kiện hợp lệ. Thử lại với app tối thiểu ở M1. | Chưa có xe thì để mở. Nếu firmware chỉ gọi Kiki và không cho gán lại, dừng kế hoạch thay hoàn toàn để duyệt lại phạm vi. |
| Model nào được phép thử và đóng gói? | [Zipformer 30M](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h) ghi CC BY-NC-ND 4.0, [VietNote 78M](https://huggingface.co/Kaisye/VietNote-Zipformer-78M-Streaming) ghi CC BY-NC-SA 4.0. Ghi riêng quyền thử, chuyển đổi và phân phối cho đúng phiên bản, cả tokenizer, VAD, KWS và giọng TTS. | Chưa rõ quyền thử thì dùng bộ giả lập cho nhánh đó. Chưa rõ quyền phân phối thì loại khỏi gói phát hành, tìm model khác hoặc xin phép. |
| Wake word tiếng Việt có khả thi? | [Danh mục Sherpa KWS](https://k2-fsa.github.io/sherpa/onnx/kws/pretrained_models/index.html) chưa cho đủ bằng chứng. Kiểm tra tokenizer và thử câu nói liền lệnh, từ gần âm, nhạc và TTS trên ARM64. | Nếu phải huấn luyện, tách dự toán dữ liệu, huấn luyện và đo lại. M2–M3 có thể tiếp tục khi ASR đạt. M4 còn thiếu KWS. |
| Box có thu được âm và thực thi đúng lệnh? | Kiểm tra ABI, route mic, quyền nền, app đích và tài khoản thử. Phân biệt tìm địa điểm với dẫn đường, mở trình phát với phát đúng bài. | Ghi riêng lỗi mic, lỗi hiểu lệnh, giới hạn app và mạng. Chưa chứng minh được hành động thật thì giữ ca đó ở trạng thái chưa đạt. |

## 2. Thứ tự giao bản

Ước tính kế thừa [kế hoạch gốc](DELIVERY-AND-TEST.md#1-lộ-trình-theo-phụ-thuộc) cho một người. Cột cuối là ngày công cộng dồn theo thứ tự bảng. Chưa tính chờ xe, cấp phép, huấn luyện, tích hợp hãng hoặc phần việc CI phát sinh. Ước tính lại sau M0 và M1.

| Mốc | Bản giao để review | Quyết định | Lũy kế |
|---|---|---|---:|
| M0 | Ma trận firmware, phím, mic, Maps, nhạc, quyền và cách trả về Kiki. Danh sách model cùng trạng thái quyền. Kế hoạch mẫu có đồng ý. | Mở thử engine khi có ABI, mẫu và model hợp lệ. Ghi rõ giới hạn nếu mới thử trên bàn. | 1–2 |
| M1 | APK đo nội bộ ARM64, CI đầu tiên, bảng so ASR trên cùng mẫu rồi mic thật, thử KWS và phím riêng. | Chọn theo đúng hành động và tham số, rồi p95, CPU và PSS. Ghi lý do nếu chỉ thử được một model. Chưa đạt thì quay lại chọn model. | 4–7 |
| M2 | Bản chạm để nói, hủy, timeout, mic nổi tĩnh, quyền và phản hồi offline. | Cài mới khi mất mạng vẫn hiểu lệnh. Không giữ mic khi KWS tắt và nghỉ. Không thực thi trùng. | 7–12 |
| M3 | Bản điều khiển Maps, trình phát và mở ứng dụng, có xử lý từ chối quyền, thiếu app, mất mạng. | Đối chiếu đích thật, bài đang phát và trả audio focus. Ghi riêng chức năng chỉ tìm được. | 10–17 |
| M4 | Tích hợp phím, KWS, gián đoạn, boot và ngủ/thức qua cùng bộ điều phối. | Phím thật, wake word, TTS và tranh chấp mic đạt ma trận. Các phím khác vẫn dùng được. | 14–24 |
| M5 | Bản ứng viên có chữ ký riêng, báo cáo hồi quy, so tải với Kiki cùng điều kiện và biên bản hoàn tác. | Chỉ đề nghị đổi mặc định khi đủ sáu nhóm, đạt ca bắt buộc trên xe và đã thử trả về Kiki. | 17–29 |

**Công việc có thể tách sớm.** Từ M0, soạn ca lệnh giả lập và bảng hành vi app đích trong khi chờ xe. Từ M1, viết kiểm thử luật lệnh trước khi nối ASR. Sau M2, M3 và M4 có thể làm song song nếu có thêm người và đường phím/KWS đã khả thi. Cả hai cùng dùng một bộ điều phối. M5 cần cả hai nhánh.

## 3. Đề xuất CI trên GitHub Actions

Tách quyết định **được merge** khỏi **được thử thay thế**. Dùng runner do GitHub quản lý cho PR. BS12 do người thử kiểm soát cục bộ, không kết nối ADB với job PR. Chưa cần máy chạy CI riêng trong M0.

| Khi chạy | Kiểm tra | Điều kiện xử lý |
|---|---|---|
| PR tài liệu, từ M0 | Kiểm liên kết và tiêu đề nội bộ, khoảng trắng, tệp cấm theo danh sách đường dẫn và phần mở rộng. | Chặn khi liên kết hỏng, có APK, khóa, bản thu, transcript thật hoặc model ngoài danh sách. |
| Mọi PR có mã, từ M1 | Kiểm Gradle Wrapper, Android Lint, unit test JVM, build debug ARM64, kiểm manifest hợp nhất và thư viện native trong APK. | Chặn lỗi build, lint mức error, test lỗi hoặc thiếu bộ test bắt buộc, sai ABI, quyền ngoài danh sách. Không cần model thật để chạy logic. |
| Từ M2, PR thay UI, quyền, lifecycle hoặc cấu hình build | Chạy nhóm Android nhanh trên emulator API 33. Mỗi đêm chạy toàn bộ nhóm Android trên main. | Nhóm nhanh phải đạt trước merge. Lỗi chạy đêm chặn tạo ứng viên cho tới khi xác minh lại trên commit sửa. |
| M1 trở đi, khi đổi runtime, model, audio hoặc trước mỗi mốc | Người thử chạy trên BS12 sau khi được phép cài. Kiểm SHA-256 của gói và model, nạp JNI, chạy mẫu chuẩn offline, rồi đo mic thật. | Chặn qua mốc liên quan nếu nạp lỗi, sai kết quả hoặc vượt ngưỡng đã duyệt. Thiếu thiết bị ghi chưa thử. |
| M5, từng ứng viên | Kiểm lại chữ ký, quyền, model, nguồn gốc và checksum. Chạy ma trận dài trên box và ca bắt buộc trên xe đỗ với đúng bản ứng viên. | Chặn đề nghị thay thế khi thiếu bằng chứng, có lỗi nghiêm trọng hoặc chưa hoàn tác thành công. Không tự cài hay đổi trợ lý. |

**Thiết lập khi có Gradle.** Khóa phiên bản JDK, AGP, Kotlin, SDK và Sherpa tương thích tại M1. Dự kiến chạy `./gradlew lintDebug testDebugUnitTest assembleDebug`, xác nhận tên task theo variant thực tế. Nếu thư viện chỉ có ARM64, tạo variant dùng engine giả cho emulator x86_64, tách việc nạp JNI khỏi khởi tạo UI. Bản ARM64 phải build với adapter thật. Kiểm tra thiếu model hoặc sai checksum phải báo lỗi và không nhận lệnh.

**Quyền và dữ liệu.** Theo [hướng dẫn GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use), giới hạn token PR ở `contents: read`, ghim action theo SHA đầy đủ, không cấp khóa ký, tài khoản, ADB hay kho mẫu riêng. Chỉ đưa kết quả đã lọc lên CI, gồm mã ca, số lượng, thời gian và lỗi đã chuẩn hóa. Không upload logcat, ảnh màn hình thật, WAV, transcript, địa chỉ, thông tin ghép đôi hoặc cache chứa model. Ký riêng trên môi trường tin cậy. Đề xuất giữ báo cáo PR 14 ngày và lưu biên bản nghiệm thu cùng phiên bản phát hành.

## 4. Bộ kiểm thử ưu tiên

| ID | Nơi chạy | Tình huống và kết quả bắt buộc |
|---|---|---|
| CMD | JVM | Dữ liệu giả có dấu, số nhà, tên bài gần âm, địa chỉ trống, phủ định, hai lệnh mâu thuẫn. So cả loại hành động và tham số. Không gửi lệnh khi cần hỏi lại. |
| SESSION | JVM | Trộn chạm, key repeat, KWS quanh biên chống trùng, hủy rồi mở phiên mới, ASR cũ trả muộn, timeout và mất quyền. Mỗi phiên gửi tối đa một hành động, phiên hủy trước khi gửi có 0 hành động, giải phóng mic và focus đúng chủ. |
| ACTION | JVM và emulator | App vắng, intent bị chặn, hai phiên nhạc, thay đổi trạng thái do người dùng. Chỉ gọi đích cho phép, mã hóa đúng tham số, không tự phát lại sau lệnh dừng. |
| UI | Emulator API 33 và BS12 | Từ chối mic, overlay, thông báo riêng rẽ. Thử kéo sát mép, mở lại, hủy, chuyển app. Khi thiếu overlay vẫn dùng được nút trong app. Xác minh lớp mic đứng yên bằng số khung trên box. |
| VOICE | BS12 ARM64 | Phát lại cùng tập khi yên và ồn, rồi nói thật. Đo từ cuối tiếng đã đánh dấu tới gửi lệnh, tách thời gian app ngoài. Chạy offline từ lần mở đầu, kiểm tra không truyền âm hoặc nội dung nhận dạng. |
| CAR | Xe đỗ | Nhấn phím thật, nói liền từ khóa, Maps đang dẫn đường, nhạc và cuộc gọi, camera lùi, ngủ/thức và quay lại Kiki. Dừng ngay khi cản camera, tranh mic, mất tiếng hoặc tự thực thi sai. |

Dùng [unit test JVM](https://developer.android.com/training/testing/local-tests) với Kotest cho bảng lệnh và chuỗi sự kiện sinh tự động, lưu seed khi lỗi. Dùng [runTest và thời gian ảo](https://developer.android.com/kotlin/coroutines/test) cho timeout, đồng hồ và recorder giả. Bổ sung thử đồng thời thật trên box. Theo dõi Kover cho luật lệnh và điều phối, mục tiêu đề xuất 80% dòng từ M2. Các ca bắt buộc vẫn phải qua dù coverage cao. Dùng [thiết bị do Gradle quản lý](https://developer.android.com/studio/test/managed-devices) cho ca Android có thể lặp lại.

## 5. Cách đọc báo cáo nghiệm thu

- **Tách dữ liệu.** Theo [ma trận gốc](DELIVERY-AND-TEST.md#4-tập-tiếng-việt-và-ma-trận-kiểm-thử), 6 người × 30 câu × 2 điều kiện = 360 lượt. Với đúng 2 người dành riêng cho nghiệm thu, mỗi điều kiện có 50 câu hành động và 10 câu âm tính trên tập cuối. Nếu áp ngưỡng hiện tại, cần đúng ít nhất 48/50 khi yên, 45/50 khi ồn và 0 hành động ngoài ý muốn trên cả 20 câu âm tính. Timeout trên câu hợp lệ tính trượt. Không chỉnh model theo tập cuối.
- **Tách ba kết quả.** Ghi riêng nhận đúng lệnh, gửi đúng yêu cầu và app đích hoàn thành. Khi mất mạng, có thể đạt nhận lệnh và báo đúng giới hạn nhưng chưa chứng minh dẫn đường hoặc phát nhạc. Không gộp ba kết quả thành một tỷ lệ.
- **Giữ đúng điều kiện đo.** Dùng [quy trình đo](DELIVERY-AND-TEST.md#2-mốc-so-sánh-và-cách-đo) và [ngưỡng đề xuất](DELIVERY-AND-TEST.md#3-ngưỡng-đề-nghị-review). Tách nóng/lạnh, KWS bật/tắt, PC/DHU và xe. Dành riêng lượt thử 50 phiên, tải 2 giờ, 8 giờ âm tính KWS, 3 boot, 10 ngủ/thức và 30 lần nhấn phím thật. Số đo Kiki chỉ là tham chiếu.
- **Truy vết.** Mỗi dòng báo cáo ghi commit, SHA-256 APK và model, firmware, cấu hình, phiên bản tập thử, môi trường, ID ca, số lượt, kỳ vọng, thực tế, trạng thái và lỗi liên quan. Dùng Đạt / Trượt / Chưa thử / Bị chặn. Khi đổi bản, đánh dấu lại các ca bị ảnh hưởng. Lỗi chập chờn giữ kết quả lần đầu và điều kiện tái hiện.

**Đầu ra cần review sau M1** gồm ma trận khả thi với bằng chứng PC và xe tách riêng, bảng so model và quyền sử dụng, kết quả CI đầu tiên, chi phí còn lại và đề nghị tiếp tục M2, đổi model hoặc thu hẹp phạm vi. Mọi thử nghiệm thiết bị tuân theo [quy trình cài thử và hoàn tác](DELIVERY-AND-TEST.md#5-cài-thử-và-hoàn-tác-sau-phê-duyệt).
