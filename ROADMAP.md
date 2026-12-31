# Signapse Drive · Roadmap và kiểm thử liên tục

**Bản thử M4 trên Docker.** M2.1 đồng bộ giao diện với [prototype BS12](prototype/README.md). Xem [tiến độ và giới hạn trên thiết bị thật](README.md).

Đã có phép đo [M1.1](emulator/M1.md), [M1.2](intent/cascade/README.md) và [M1.3](emulator/M1-stream.md). M1.4 dùng giao diện hai phiên đã thống nhất. M1.5 đo trong một tiến trình trên Docker, còn chờ đối chiếu trên ARM64 và xe đỗ. Xem [đánh giá M1](emulator/M1-review.md) và [bộ so hồi quy theo mã ca](emulator/README.md#kiểm-tra-hồi-quy-theo-từng-ca).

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
| M2.1 | [Giao diện Android theo prototype](emulator/M2.md) | Đối chiếu hai chế độ màu, bốn mục, quyền, mic nổi và hồi quy M2–M4. | Trong M2 |
| M3 | Bản điều khiển Maps, trình phát và mở ứng dụng, có xử lý từ chối quyền, thiếu app, mất mạng. | Đối chiếu đích thật, bài đang phát và trả audio focus. Ghi riêng chức năng chỉ tìm được. | 10–17 |
| M4 | Tích hợp phím, KWS, gián đoạn, boot và ngủ/thức qua cùng bộ điều phối. | Phím thật, wake word, TTS và tranh chấp mic đạt ma trận. Các phím khác vẫn dùng được. | 14–24 |
| M5 | Bản ứng viên có chữ ký riêng, báo cáo hồi quy, so tải với Kiki cùng điều kiện và biên bản hoàn tác. | Chỉ đề nghị đổi mặc định khi đủ sáu nhóm, đạt ca bắt buộc trên xe và đã thử trả về Kiki. | 17–29 |

**Công việc có thể tách sớm.** Từ M0, soạn ca lệnh giả lập và bảng hành vi app đích trong khi chờ xe. Từ M1, viết kiểm thử luật lệnh trước khi nối ASR. Sau M2, M3 và M4 có thể làm song song nếu có thêm người và đường phím/KWS đã khả thi. Cả hai cùng dùng một bộ điều phối. M5 cần cả hai nhánh.

### Ba ưu tiên từ Freefall

Các việc dưới đây nằm trong kế hoạch M1.5–M3. Giữ nguyên kiến trúc nhận lệnh tiếng Việt offline và các ngưỡng nghiệm thu trên xe.

1. **M1.5 · Phát hiện hồi quy an toàn và hỏi lại quá mức.** Theo cách [Freefall kiểm tra xác nhận](https://github.com/walidboulanouar/freefall/blob/main/scripts/confirm_recall.py), chốt một bản chuẩn từ [báo cáo tích hợp](emulator/M1-integration.md), ghi rõ phiên bản mẫu và cấu hình. So từng mã ca trên cùng tập, tách nhóm lệnh và điều kiện nhiễu. Chặn khi có hành động sai, sai tham số, thực thi trên câu âm tính hoặc bỏ qua xác nhận bắt buộc. Cảnh báo khi tỷ lệ đúng giảm hoặc tỷ lệ hỏi thừa tăng. Tính tỷ lệ hỏi thừa trên các ca có đáp án cho phép thực thi ngay, báo riêng số lần hỏi trên câu âm tính. Giữ kết quả lần đầu và lần phát lại sau sửa.
2. **M3 · Xác minh kết quả tại ứng dụng đích.** Theo [cách Freefall chấm trạng thái cuối](https://github.com/walidboulanouar/freefall/blob/main/scripts/e2e/outcome.py), ghi riêng quyết định, yêu cầu đã gửi và kết quả quan sát được. Kiểm tra lại đúng phiên nhạc trước khi gửi. Đối chiếu trạng thái phát, mã bài trước/sau khi chuyển bài hoặc đúng điểm đến và chế độ dẫn đường. Khi thiếu quyền quan sát hay quá hạn, chỉ phản hồi điều đã biết. Ca chỉ mở ứng dụng hoặc tìm kiếm chưa đạt yêu cầu phát bài hay dẫn đường.
3. **M3 · Kiểm thử toàn chuỗi với hai ứng dụng mô phỏng.** Dựa trên [bộ kiểm thử Freefall](https://github.com/walidboulanouar/freefall#how-we-test), tạo Mock Music Player có MediaSession và Mock Maps nhận Intent, chỉ dùng trong kiểm thử. Trên Docker-Android API 33 x86_64, phát WAV qua ASR và Intent VI đến ứng dụng mô phỏng. Bộ chấm độc lập đọc số yêu cầu, tham số và trạng thái cuối theo tiêu chí ở ưu tiên 2. Chạy cả lượt trong [khóa Docker chung](emulator/README.md#dùng-chung-giả-lập). Báo cáo riêng với kết quả Maps và trình phát thật trên BS12.

**Việc bổ trợ ở M2.** Kiểm tra [kết quả đến muộn sau khi hủy](https://github.com/walidboulanouar/freefall/blob/main/tests/test_voice_partial_cancel.py) và bỏ tín hiệu xác nhận có trước lúc hỏi. Thử chuẩn bị song song khi ASR đang chạy và so luật trực tiếp cho lệnh đơn giản với Hybrid. Chỉ giữ tối ưu nếu giảm độ trễ trên ARM64 và qua kiểm tra hồi quy M1.5. Chỉ thực thi sau kết quả ASR cuối cùng và đầy đủ kiểm tra an toàn.

### Ba ưu tiên P0 từ Open Skydive

Ba việc này bổ sung cho kiểm tra hồi quy của Freefall. M1.5 dùng sự kiện giả và quyết định mô phỏng. M2 kiểm tra thêm đường thu thật trên BS12. Xem [đặc tả phiên nghe](DESIGN.md#điều-kiện-nhận-và-chốt-lệnh) và [ma trận nghiệm thu](DELIVERY-AND-TEST.md#kiểm-thử-phiên-nghe-p0).

| ID | Mốc và đầu ra | Điều kiện hoàn thành |
|---|---|---|
| P0-MIC | M2 · Phiên âm thanh xác định [khi nào mic sẵn sàng](https://github.com/Valen-Team/open-skydive/blob/main/desktop/voice-readiness.mjs). | Chỉ báo nghe khi đường thu có PCM hợp lệ và bộ nhận dạng sẵn sàng. Phát hiện mic bị tắt, mất luồng và đổi thiết bị. Đo lại p95 khi ấm trên BS12. |
| P0-REPLAY | M1.5–M2 · Viết bộ [phát lại sự kiện theo thời gian](https://github.com/Valen-Team/open-skydive/blob/main/tests/fixtures/voice/scenarios.json) trên JVM trước, dùng chung cho hai mục còn lại. | Từ M1.5, CI chạy ca giả với đồng hồ ảo, tái hiện được cả hai thứ tự khi hủy và trả kết quả sát nhau. M2 bổ sung vòng đời recorder và mất quyền. |
| P0-FINAL | M1.5–M2 · Kiểm tra [kết quả ASR cuối](https://github.com/Valen-Team/open-skydive/blob/main/tests/speech-drain.test.mjs) trước khi chuyển lệnh. | Chặn câu dở, đuôi chưa giải mã, kết quả trùng hoặc muộn. Kiểm tra lại phiên ngay trước khi gửi. Hai phiên hợp lệ vẫn được nói cùng một lệnh. |

**Sau P0.** P1 gồm thử A/B phân tích nhiễu với Silero VAD ở M1.5, nhận biết [lời tự sửa](https://github.com/Valen-Team/open-skydive/blob/main/desktop/voice-flow.mjs) ở M2, thử chống vọng TTS và ngắt phản hồi bằng chạm hoặc phím ở M2–M4. P2 ở M2–M3 thử [dự đoán sớm](https://github.com/Valen-Team/open-skydive/blob/main/tests/speech-lookahead.test.mjs) trong phần chuẩn bị song song đã nêu ở trên. Các thử nghiệm này chưa phải điều kiện qua P0.

## 3. Phân công M1

M1 là mốc thử nghiệm. M1.1, M1.2 và M1.3 có thể phát triển độc lập. Hai phiên dùng [khóa Docker chung](emulator/README.md#dùng-chung-giả-lập) khi đo. M1.4 và M1.5 cần kết quả của cả hai bên. Các mốc con không cộng thêm ngày vào ước tính cũ khi chưa đánh giá lại.

| Mốc | Phụ trách | Đầu ra và cách kiểm tra |
|---|---|---|
| M1.1 · ASR và VAD | Phiên âm thanh, `app/` và `tools/` | PCM → đoạn nói → văn bản tiếng Việt. So WER, mất âm đầu và cuối, câu ngắn, phủ định, tên riêng, thời gian chờ im, nạp và giải mã, CPU và PSS. Giữ bản gốc của mỗi phép so. |
| M1.2 · Intent VI | Phiên Intent VI, `intent/` | Văn bản → ý định, tham số và quyết định giữ, hỏi lại hoặc từ chối. Đối chiếu Hybrid v3 và Cascade trên cùng tập, tách số đúng, sai và hoãn. Kiểm tra cả tham số. |
| M1.3 · Wake word | Phiên âm thanh | Đo phát hiện từ khóa riêng với ASR, câu nói liền, từ gần âm, nhạc, tiếng nền và tự kích hoạt. Báo số ca dương, số báo nhầm trên thời lượng âm tính, CPU và PSS khi nghe. Quyết định chọn model hay cần huấn luyện. |
| M1.4 · Nối hai tầng | Hai phiên thống nhất giao diện trước khi nối Lab | Phát WAV qua VAD, ASR và Intent VI, chấm cả hành động lẫn tham số. Thử hủy, phủ định, ngoài phạm vi và kết quả không chắc chắn. Chỉ mô phỏng, không gửi lệnh ra ngoài. |
| M1.5 · Đo toàn chuỗi | Hai phiên, mỗi lượt có một bên chạy | So cấu hình trên cùng mẫu, đo chung độ trễ, CPU và PSS khi cả hai tầng cùng nạp. Tách sàng lọc Docker khỏi xác nhận trên BS12 ARM64 và xe đỗ. Kiểm giấy phép, kết luận theo [tiêu chí nghiệm thu](DELIVERY-AND-TEST.md#3-ngưỡng-đề-nghị-review). |

Trong M1.1, `Score.kt` chỉ là đáp án đối chứng cho một số câu. Giữ logic phân loại sản phẩm ở M1.2. Khi sang M1.4, chỉ truyền văn bản trong RAM kèm mã phiên, nguồn kích hoạt và trạng thái nhận dạng. Phiên hủy, hết hạn, không có tiếng nói hoặc bị từ chối không được thực thi. Nếu bất kỳ tầng nào yêu cầu xác nhận, không cho tầng sau tự nâng thành hành động. Không ghi âm hoặc văn bản vào báo cáo.

Không lấy tỷ lệ nhãn đúng trên văn bản thay cho tỷ lệ lệnh đúng từ giọng nói. Không cộng số đo p95 hoặc PSS của hai tiến trình độc lập để dự đoán số đo của bản tích hợp. Vẫn kiểm tra phím thật ngay khi có xe theo M0.

## 4. Đề xuất CI trên GitHub Actions

Tách quyết định **được merge** khỏi **được thử thay thế**. Dùng runner do GitHub quản lý cho PR. BS12 do người thử kiểm soát cục bộ, không kết nối ADB với job PR. Chưa cần máy chạy CI riêng trong M0.

| Khi chạy | Kiểm tra | Điều kiện xử lý |
|---|---|---|
| PR tài liệu, từ M0 | Kiểm liên kết và tiêu đề nội bộ, khoảng trắng, tệp cấm theo danh sách đường dẫn và phần mở rộng. | Chặn khi liên kết hỏng, có APK, khóa, bản thu, transcript thật hoặc model ngoài danh sách. |
| Mọi PR có mã, từ M1 | Kiểm Gradle Wrapper, Android Lint, unit test JVM, build debug ARM64, kiểm manifest hợp nhất và thư viện native trong APK. | Chặn lỗi build, lint mức error, test lỗi hoặc thiếu bộ test bắt buộc, sai ABI, quyền ngoài danh sách. Không cần model thật để chạy logic. |
| Từ M1.5, PR đổi nhận dạng, luật hoặc ngưỡng | Chạy bộ so hồi quy với dữ liệu giả trên CI. Phát lại WAV cục bộ và đối chiếu bản chuẩn trước khi chọn cấu hình. | Áp dụng điều kiện chặn và cảnh báo ở ưu tiên 1. Ghi chưa so được nếu thiếu bản chuẩn tương ứng. |
| Từ M2, PR thay UI, quyền, lifecycle hoặc cấu hình build | Chạy nhóm Android nhanh trên emulator API 33. Mỗi đêm chạy toàn bộ nhóm Android trên main. | Nhóm nhanh phải đạt trước merge. Lỗi chạy đêm chặn tạo ứng viên cho tới khi xác minh lại trên commit sửa. |
| M1 trở đi, khi đổi runtime, model, audio hoặc trước mỗi mốc | Người thử chạy trên BS12 sau khi được phép cài. Kiểm SHA-256 của gói và model, nạp JNI, chạy mẫu chuẩn offline, rồi đo mic thật. | Chặn qua mốc liên quan nếu nạp lỗi, sai kết quả hoặc vượt ngưỡng đã duyệt. Thiếu thiết bị ghi chưa thử. |
| M5, từng ứng viên | Kiểm lại chữ ký, quyền, model, nguồn gốc và checksum. Chạy ma trận dài trên box và ca bắt buộc trên xe đỗ với đúng bản ứng viên. | Chặn đề nghị thay thế khi thiếu bằng chứng, có lỗi nghiêm trọng hoặc chưa hoàn tác thành công. Không tự cài hay đổi trợ lý. |

**Thiết lập khi có Gradle.** Khóa phiên bản JDK, AGP, Kotlin, SDK và Sherpa tương thích tại M1. Dự kiến chạy `./gradlew lintDebug testDebugUnitTest assembleDebug`, xác nhận tên task theo variant thực tế. Nếu thư viện chỉ có ARM64, tạo variant dùng engine giả cho emulator x86_64, tách việc nạp JNI khỏi khởi tạo UI. Bản ARM64 phải build với adapter thật. Kiểm tra thiếu model hoặc sai checksum phải báo lỗi và không nhận lệnh.

**Quyền và dữ liệu.** Theo [hướng dẫn GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use), giới hạn token PR ở `contents: read`, ghim action theo SHA đầy đủ, không cấp khóa ký, tài khoản, ADB hay kho mẫu riêng. Chỉ đưa kết quả đã lọc lên CI, gồm mã ca, số lượng, thời gian và lỗi đã chuẩn hóa. Không upload logcat, ảnh màn hình thật, WAV, transcript, địa chỉ, thông tin ghép đôi hoặc cache chứa model. Ký riêng trên môi trường tin cậy. Đề xuất giữ báo cáo PR 14 ngày và lưu biên bản nghiệm thu cùng phiên bản phát hành.

## 5. Bộ kiểm thử ưu tiên

| ID | Nơi chạy | Tình huống và kết quả bắt buộc |
|---|---|---|
| CMD | JVM | Dữ liệu giả có dấu, số nhà, tên bài gần âm, địa chỉ trống, phủ định, hai lệnh mâu thuẫn. So cả loại hành động và tham số. Không gửi lệnh khi cần hỏi lại. |
| SESSION | JVM | Trộn chạm, key repeat, KWS quanh biên chống trùng, hủy rồi mở phiên mới, ASR cũ trả muộn, timeout và mất quyền. Mỗi phiên gửi tối đa một hành động, phiên hủy trước khi gửi có 0 hành động, giải phóng mic và focus đúng chủ. |
| ACTION | JVM và emulator | App vắng, intent bị chặn, hai phiên nhạc, thay đổi trạng thái do người dùng. Chỉ gọi đích cho phép, mã hóa đúng tham số, không tự phát lại sau lệnh dừng. |
| E2E | Docker-Android từ M3 | Thử phát, dừng, chuyển bài và dẫn đường. Mỗi ca thành công phải có đúng một yêu cầu đúng đích, đúng tham số và đúng trạng thái cuối. Hủy trước khi gửi hoặc cần hỏi lại phải có 0 yêu cầu. Giả lập mất mạng, từ chối và nhận lệnh nhưng không đổi trạng thái để bắt lỗi báo thành công giả. |
| UI | Emulator API 33 và BS12 | Từ chối mic, overlay, thông báo riêng rẽ. Thử kéo sát mép, mở lại, hủy, chuyển app. Khi thiếu overlay vẫn dùng được nút trong app. Xác minh lớp mic đứng yên bằng số khung trên box. |
| VOICE | BS12 ARM64 | Phát lại cùng tập khi yên và ồn, rồi nói thật. Đo từ cuối tiếng đã đánh dấu tới gửi lệnh, tách thời gian app ngoài. Chạy offline từ lần mở đầu, kiểm tra không truyền âm hoặc nội dung nhận dạng. |
| CAR | Xe đỗ | Nhấn phím thật, nói liền từ khóa, Maps đang dẫn đường, nhạc và cuộc gọi, camera lùi, ngủ/thức và quay lại Kiki. Dừng ngay khi cản camera, tranh mic, mất tiếng hoặc tự thực thi sai. |

Dùng [unit test JVM](https://developer.android.com/training/testing/local-tests) với Kotest cho bảng lệnh và chuỗi sự kiện sinh tự động, lưu seed khi lỗi. Dùng [runTest và thời gian ảo](https://developer.android.com/kotlin/coroutines/test) cho timeout, đồng hồ và recorder giả. Bổ sung thử đồng thời thật trên box. Theo dõi Kover cho luật lệnh và điều phối, mục tiêu đề xuất 80% dòng từ M2. Các ca bắt buộc vẫn phải qua dù coverage cao. Dùng [thiết bị do Gradle quản lý](https://developer.android.com/studio/test/managed-devices) cho ca Android có thể lặp lại.

## 6. Cách đọc báo cáo nghiệm thu

- **Tách dữ liệu.** Theo [ma trận gốc](DELIVERY-AND-TEST.md#4-tập-tiếng-việt-và-ma-trận-kiểm-thử), 6 người × 30 câu × 2 điều kiện = 360 lượt. Với đúng 2 người dành riêng cho nghiệm thu, mỗi điều kiện có 50 câu hành động và 10 câu âm tính trên tập cuối. Nếu áp ngưỡng hiện tại, cần đúng ít nhất 48/50 khi yên, 45/50 khi ồn và 0 hành động ngoài ý muốn trên cả 20 câu âm tính. Timeout trên câu hợp lệ tính trượt. Không chỉnh model theo tập cuối.
- **Tách ba kết quả.** Ghi riêng nhận đúng lệnh, gửi đúng yêu cầu và app đích hoàn thành. Khi mất mạng, có thể đạt nhận lệnh và báo đúng giới hạn nhưng chưa chứng minh dẫn đường hoặc phát nhạc. Không gộp ba kết quả thành một tỷ lệ.
- **Giữ đúng điều kiện đo.** Dùng [quy trình đo](DELIVERY-AND-TEST.md#2-mốc-so-sánh-và-cách-đo) và [ngưỡng đề xuất](DELIVERY-AND-TEST.md#3-ngưỡng-đề-nghị-review). Tách nóng/lạnh, KWS bật/tắt, PC/DHU và xe. Dành riêng lượt thử 50 phiên, tải 2 giờ, 8 giờ âm tính KWS, 3 boot, 10 ngủ/thức và 30 lần nhấn phím thật. Số đo Kiki chỉ là tham chiếu.
- **Truy vết.** Mỗi dòng báo cáo ghi commit, SHA-256 APK và model, firmware, cấu hình, phiên bản tập thử, môi trường, ID ca, số lượt, kỳ vọng, thực tế, trạng thái và lỗi liên quan. Dùng Đạt / Trượt / Chưa thử / Bị chặn. Khi đổi bản, đánh dấu lại các ca bị ảnh hưởng. Lỗi chập chờn giữ kết quả lần đầu và điều kiện tái hiện.

**Đầu ra cần review sau M1** gồm ma trận khả thi với bằng chứng PC và xe tách riêng, bảng so model và quyền sử dụng, kết quả CI đầu tiên, chi phí còn lại và đề nghị tiếp tục M2, đổi model hoặc thu hẹp phạm vi. Mọi thử nghiệm thiết bị tuân theo [quy trình cài thử và hoàn tác](DELIVERY-AND-TEST.md#5-cài-thử-và-hoàn-tác-sau-phê-duyệt).
