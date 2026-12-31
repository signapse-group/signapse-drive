# Signapse Drive · Thiết kế Kotlin và Sherpa-ONNX

[Phạm vi](README.md) · [Lộ trình và kiểm thử](DELIVERY-AND-TEST.md)

## 1. Ranh giới kiến trúc

Thiết bị đích là DSB-0230, S10A_123, Android 13 API 33, 1280×720 ở 30 Hz. Bộ cài Kiki có split arm64. Xác nhận ABI, CPU, RAM khả dụng và thiết bị thu thực tế trước khi chốt cấu hình. Chọn một tiến trình, một mô-đun ứng dụng Kotlin, phân tách theo trách nhiệm. Dùng API Android chuẩn, AndroidX, coroutine và bản Android của Sherpa-ONNX. Chốt phiên bản tương thích và checksum khi bắt đầu triển khai. Không nhúng lại mã, model, khóa, tài khoản hay tài nguyên của Kiki.

| Thành phần dự kiến | Đầu vào → đầu ra | Trách nhiệm và giới hạn |
|---|---|---|
| Giao diện và thiết lập | Lựa chọn người dùng → cấu hình cục bộ | Chọn app, bật wake word, cấp quyền theo nhu cầu, xem trạng thái và tắt ngay. Không WebView hoặc banner. |
| Nguồn kích hoạt | Chạm, phím, phiên trợ lý hệ thống, wake word → yêu cầu bắt đầu/hủy | Gắn nguồn và thời điểm monotonic. Loại key repeat, hợp nhất tín hiệu kép, không lưu nội dung hội thoại. |
| Điều phối phiên | Yêu cầu → một phiên có ID, timeout và kết quả | Chỉ một phiên sở hữu mic. Bỏ kết quả đến muộn của phiên đã hủy, bảo đảm chỉ gửi một lệnh. |
| Âm thanh | AudioRecord → khung PCM, VAD, KWS | Sở hữu recorder, bộ đệm vòng, phát hiện bị tắt tiếng, thay đổi route và mất quyền. KWS phát hiện câu đánh thức, VAD phát hiện đoạn có tiếng nói. |
| Nhận dạng | Đoạn nói → văn bản tiếng Việt | Tách model và bộ giải mã khỏi session. Trả thời gian, trạng thái lỗi và độ tin cậy nếu model hỗ trợ. |
| Hiểu lệnh | Văn bản → hành động, tham số, yêu cầu làm rõ | Luật cục bộ, không gửi transcript ra dịch vụ AI. Chỉ chấp nhận danh sách hành động cho phép. |
| Tích hợp | Lệnh → Maps, trình phát hoặc app được chọn | Kiểm tra app đích, khả năng xử lý, phân biệt mở, tìm kiếm và đã phát. |
| Phản hồi và đo | Trạng thái → icon tĩnh, âm báo hoặc TTS offline, số đo tổng hợp | Chỉ lưu chỉ số cục bộ khi bật chẩn đoán, tắt mặc định. Không ghi PCM, transcript, địa chỉ hay nội dung thông báo vào log. |

## 2. Phiên nghe và ưu tiên độ trễ

**Nghỉ → kích hoạt → thu câu → giải mã → hiểu lệnh → thực thi → phản hồi → nghỉ.** Có thể chuyển sang hủy hoặc tạm ngưng từ bất kỳ bước nào. Khi lỗi phải trả audio focus, dọn stream của phiên, bỏ bộ đệm và khôi phục đúng trạng thái trước đó.

- **Nghỉ, wake word tắt.** Đóng AudioRecord, không chạy ASR, không polling, không giữ khóa CPU dài hạn. Nếu còn mic nổi thì chỉ duy trì cửa sổ và thành phần cần thiết theo vòng đời hợp lệ. Không mở mic để giữ tiến trình sống.
- **Nghỉ, wake word bật.** Một recorder, một bộ dò từ khóa nhỏ. Không chạy ASR liên tục. Thử PCM mono 16 kHz, 16 bit, khung 20 ms và đệm vòng 300–500 ms trong RAM. Nếu route chỉ hỗ trợ tần số khác, thu native và resample một lần. Đo chi phí. Không lọc mất âm đầu bằng VAD quá mạnh.
- **Kích hoạt.** Phím và chạm bỏ qua KWS. Khi KWS nhận từ khóa, tiếp tục cùng luồng audio để giữ phần lệnh nói liền sau từ khóa. Loại phần đánh thức dựa theo ranh giới phát hiện. Bỏ key-down lặp, thử cửa sổ chống trùng 300 ms theo nguồn. Chạm lần hai sau cửa sổ này hủy phiên. Khi đang đợi xử lý, không xếp hàng lệnh cũ.
- **Thu câu.** Thử ngưỡng chờ nói 4 s, im cuối câu 450/650/850 ms và giới hạn câu 12 s. Chọn ngưỡng qua ca địa danh dài và câu ngắt quãng. Khi không đủ tiếng nói, thông báo ngắn rồi dừng. Không đoán lệnh từ tiếng ồn.
- **Thực thi.** Tách tác vụ đọc mic, suy luận và cập nhật UI. Luồng thu chỉ ghi buffer giới hạn, không cấp phát mỗi khung hoặc chờ I/O. Một hàng đợi suy luận có giới hạn, không chạy song song nhiều decoder. Quá tải gây mất mẫu thì hủy có thông báo. Không tự lặp tác vụ đã gửi.
- **Phản hồi.** Chỉ xin audio focus ngắn khi cần nghe rõ hoặc phát phản hồi. Giảm âm lượng bằng cơ chế focus được hỗ trợ, tránh thay đổi âm lượng hệ thống. Tạm ngưng nhận wake word trong TTS của ứng dụng. Khi kết thúc chỉ tiếp tục bài nhạc do chính phiên vừa tạm dừng nếu người dùng chưa thay đổi trạng thái. Không tự phát lại sau lệnh “dừng nhạc”.
- **Gián đoạn.** Ưu tiên cuộc gọi, chỉ đường, camera lùi và ứng dụng đang dùng mic. Khi recorder nhận toàn mẫu 0, kiểm tra trạng thái silenced/route trước khi kết luận không có tiếng. Không tranh mic hoặc khởi động lại vô hạn. Kiểm tra lại khi có sự kiện route/focus/quyền.

### Điều kiện nhận và chốt lệnh

Đặc tả cho [ba ưu tiên P0 từ Open Skydive](ROADMAP.md#ba-ưu-tiên-p0-từ-open-skydive). Áp dụng cho phiên nhận lệnh sau kích hoạt. Khi nghỉ vẫn giữ chính sách KWS ở trên.

**P0-MIC · Sẵn sàng nhận âm.** Sau kích hoạt, hiển thị trạng thái chuẩn bị. Chỉ chuyển sang đang nghe và phát âm báo sẵn sàng tối đa một lần khi bộ nhận dạng của phiên đã sẵn sàng, recorder đúng nguồn đang thu, không bị tắt tiếng và khung PCM hợp lệ đã tới. Không đợi VAD phát hiện lời nói. Giữ phần âm đầu trong đệm giới hạn khi chuẩn bị. Tính thời gian chờ người dùng nói từ lúc sẵn sàng.

Theo dõi riêng hạn khởi động và khoảng ngừng nhận khung bằng đồng hồ đơn điệu. Hiệu chỉnh hai hạn trên BS12. PCM toàn số 0 kéo dài cần kiểm tra nguồn và trạng thái bị tắt tiếng. Một khung im lặng chưa đủ kết luận mic lỗi. Khi quá hạn, mất quyền, đổi nguồn giữa câu hoặc tràn đệm, bỏ trạng thái sẵn sàng, hủy phần câu dở và nhả tài nguyên của phiên. Lần thu mới phải kiểm tra lại từ đầu. Phân biệt lỗi đường thu với trường hợp mic hoạt động nhưng người dùng không nói.

**P0-FINAL · Chốt một lệnh.** Gắn kết quả với mã phiên, nguồn và số thứ tự đoạn nói. Chỉ xét kết quả cuối sau khi VAD kết thúc câu và bộ giải mã đã xử lý hết âm thanh của lượt đó. Nếu phát hiện tiếng nói tiếp khi còn chờ, bỏ ứng viên cũ. Giữ quy tắc Lab đánh dấu `INCOMPLETE` khi có nhiều đoạn hoặc còn đuôi lời nói chưa giải mã. Không ghép tùy ý, không thực thi riêng phần đầu hay phần cuối. Thiếu tham số thì hỏi lại hoặc từ chối.

Trước khi gửi, kiểm tra phiên còn hiệu lực và đánh dấu quyền gửi đã dùng trong cùng thao tác đồng bộ. Hủy hoặc hết hạn trước điểm này phải chặn gửi, kể cả khi Intent VI đã trả kết quả. Bỏ qua kết quả lặp và mọi callback của phiên cũ. Không dùng nội dung câu làm khóa chống trùng giữa các phiên. Hủy sau khi gửi không được báo đã hoàn tác.

**P0-REPLAY · Giao diện kiểm thử.** Cho phép thay đồng hồ, recorder, bộ giải mã và nơi nhận lệnh bằng đối tượng giả. Chạy cùng logic điều phối với bản ứng dụng. Mỗi ca gồm mã ca, chuỗi sự kiện theo mili giây từ đầu ca, mã phiên, nguồn, đoạn nói và kỳ vọng về chuyển trạng thái, số lần gửi, kết quả và tài nguyên còn giữ. Với sự kiện cùng thời điểm, dùng thứ tự khai báo. Chỉ đưa mã ca và kết quả đã lọc vào báo cáo.

**Thử nghiệm sau P0.** Khi nghe “à nhầm” mà chưa có đích thay thế rõ ràng, hỏi lại. “Thôi bỏ đi” hủy lệnh đang chờ. Không tự sửa tên riêng. Khi chạm hoặc nhấn phím để ngắt TTS, dừng phát và loại âm vọng trước khi nhận câu mới. So phân tích nhiễu bật/tắt trên cùng mẫu, theo dõi mất âm đầu/cuối và đúng lệnh. Dự đoán sớm chỉ chuẩn bị nội bộ, phải bỏ khi người dùng nói tiếp hoặc kết quả cuối khác. Đo thêm p95, CPU và PSS trên ARM64 trước khi chọn.

## 3. Quyết định model

**Bản thử BS12 từ 31/12/2026.** [TinyChain](app/src/main/java/com/signapse/drive/lab/TinyChain.kt) dùng TinyASR VI qua JNI. VoiceCache sở hữu một model, mỗi lần giải mã có trạng thái riêng. Dùng lại Replay, Silero, Intent VI, kiểm âm và FinalGate. Tách [bản đối chứng R4](emulator/BS12-trial.md) bằng cấu hình build và package riêng. Cả hai dùng cùng dữ liệu ý định. Lỗi nạp hoặc giải mã không chuyển sang engine khác.

**Các model thực sự dùng trong M1.** Bản VI 2025-04-20 dùng [Zipformer của zzasdf](https://huggingface.co/zzasdf/viet_iter3_pseudo_label). Đối chiếu thêm [Cabin R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4) và [Cabin R1 streaming](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-streaming-r1), khối 320 hoặc 640 ms. Các trang model ghi Apache-2.0. Ghim tệp suy luận và token trong [bản VI](app/src/main/assets/models.sha256), [R4](app/src/main/assets/r4.sha256) và [R1](app/src/main/assets/r1.sha256). Các tệp model ở ngoài APK. Chưa duyệt quyền phân phối. ASR A và B trong bảng là hai đề xuất ban đầu có điều khoản phi thương mại, chưa dùng để đo.

**Giao diện Lab.** Lõi chỉ truyền kết quả cuối trong RAM cùng mã phiên, nguồn và trạng thái. [IntentBridge](intent/bridge/IntentBridge.kt) dùng Hybrid v3 và trả quyết định sau bước lọc. [Evidence](intent/bridge/Evidence.kt) yêu cầu khớp toàn câu và tham số. ASR kiểm tra lại ứng viên trước khi chấp nhận. Lệnh hủy, hết hạn, bị từ chối, kết quả cũ hoặc còn mơ hồ không được nâng thành hành động. Mỗi phiên chấp nhận tối đa một lần. Đáp án trong bộ thử chỉ dùng để chấm sau suy luận. [Bộ chấm cũ](app/src/main/java/com/signapse/drive/lab/Score.kt) được giữ cho thử nghiệm đối chứng.

| Phần | Lựa chọn thử nghiệm | Cách quyết định |
|---|---|---|
| Runtime | [Sherpa-ONNX Android](https://k2-fsa.github.io/sherpa/onnx/android/index.html), [mã nguồn Apache-2.0](https://github.com/k2-fsa/sherpa-onnx) | ARM64 CPU, bắt đầu 1 luồng, so với 2. Không bật GPU/NNAPI mặc định vì Maps và đường truyền hình cũng cần tài nguyên đồ họa. Kiểm tra xung đột thư viện native và khả năng chạy khi cắt mạng ngay lần đầu. |
| ASR A | [Zipformer vi 30M INT8 offline](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/index.html), [model gốc hynt](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h) | Mốc thử nhẹ, giải mã sau khi kết thúc đoạn. Đo thời gian từ cuối câu đến hành động. Model gốc ghi CC BY-NC-ND 4.0. Xác minh quyền dùng bản chuyển đổi INT8 và quyền phân phối trước khi chọn. |
| ASR B | [VietNote Zipformer 78M Streaming](https://huggingface.co/Kaisye/VietNote-Zipformer-78M-Streaming) | Thử khi A chậm cuối câu hoặc sai tên tiếng Anh. Có thể xử lý khi đang nói, chỉ thực thi kết quả cuối. Kiểm tra cả bộ token và hỗ trợ runtime. Model ghi CC BY-NC-SA 4.0. |
| VAD | Silero VAD tương thích Sherpa-ONNX | Đo cắt mất âm đầu/đuôi, tác động nhạc nền. Với chế độ phím có thể dùng nhấn giữ để chẩn đoán lỗi endpoint. |
| KWS | [Danh mục Sherpa KWS](https://k2-fsa.github.io/sherpa/onnx/kws/pretrained_models/index.html) hoặc model từ khóa tiếng Việt độc lập tương thích ONNX | Chưa xác nhận model sẵn dùng cho câu tiếng Việt mong muốn. Không giả định có thể đưa từ Việt vào model Anh/Trung. Kiểm tra tokenizer, âm vị và dữ liệu huấn luyện. Nếu thiếu, lập gói huấn luyện riêng từ mẫu có đồng ý và giấy phép phù hợp. |
| TTS | Thử giọng vi-VN Android đã cài có thể chạy offline. Đối chứng [Piper tiếng Việt](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN) nếu thiếu | Kiểm tra thực tế khi mất mạng và license từng giọng. Nạp khi cần, dùng âm báo ngắn nếu lỗi. Không để TTS chặn thao tác mở bản đồ. |

**Quy tắc chọn.** Ưu tiên model đạt độ đúng lệnh và tên riêng trên tập chưa từng tinh chỉnh, sau đó so p95 cuối câu, tải CPU và PSS. So hai chiến lược giữ model sau phiên và nhả sau 60–180 s không dùng. Khi hệ thống báo áp lực bộ nhớ, nhả ASR/TTS trước, không dừng KWS đang được bật nếu vẫn đủ tài nguyên. Ghi tên, phiên bản, nguồn, SHA-256, tokenizer, sample rate, license và quyền phân phối cho từng tài sản. Nếu quyền dùng không rõ, không đưa vào bộ phát hành. Không có model phù hợp thì quay lại bước chọn model.

## 4. Tích hợp Android và xe

### Micro nổi, quyền và khởi động

**M2.1.** [Prototype BS12](prototype/index.html) và [quy cách chuyển giao](prototype/README.md) là chuẩn giao diện. DrivePanel dựng bằng Android Views, dùng vector chuyển từ hai SVG Signapse và biểu tượng Lucide kèm giấy phép. DriveActivity nối thao tác với DriveTurns. Công tắc tổng chặn đầu vào trợ lý và tắt nghe nền, không tự cấp quyền hay tự bật lại dịch vụ. Phím vô lăng chỉ lọc sự kiện trợ lý. Không thay bộ nhận dạng, chốt lệnh, Maps, media hoặc giao thức wake word.

Bản Android dùng quyền và trạng thái thật. Xem [khác biệt với mô phỏng](emulator/M2.md). Không nhúng WebView, bản đồ mẫu, nhạc mẫu hay bảng chọn lệnh. Màu nhấn đêm #12D6B1, ngày #00D1A0. Giữ điều khiển từ 48 dp trên BS12.

Dùng WindowManager với TYPE_APPLICATION_OVERLAY sau khi người dùng cấp quyền vẽ đè. Chỉ có cửa sổ nhỏ vừa vùng chạm, không lấy focus, không phủ kín màn hình. Chạm gọi, kéo di chuyển, giới hạn theo inset và nhớ vị trí tương đối. Đổi icon duy nhất khi đổi trạng thái sẵn sàng, nghe, xử lý, lỗi. Không animator vô hạn, sóng âm liên tục hoặc callback theo mỗi frame. Nếu quyền bị từ chối, vẫn dùng nút trong ứng dụng và thử phím hệ thống.

Xin RECORD_AUDIO khi bật tính năng giọng nói. Khai báo foreground service loại microphone và quyền tương ứng với target SDK khi cần nghe nền. Cho phép người dùng dừng nghe từ thông báo. Xử lý quyền thông báo Android 13 riêng. Bắt đầu nghe từ giao diện đang hiển thị hoặc đường kích hoạt hợp lệ đã kiểm chứng. Không giả định quyền overlay, boot receiver hoặc tiến trình còn sống đủ quyền mở mic. Test reboot lạnh, mở khóa, sleep/wake và thu hồi quyền. Nếu không tự khôi phục được, hiển thị trạng thái cần người dùng kích hoạt lại và ghi nhận thiếu chức năng tự khởi động.

### Phím vô lăng

1. Trên xe đỗ, ghi thời điểm nhấn ngắn/dài, app trước và sau, sự kiện phím có thể quan sát hợp lệ, đường gọi ASSIST/VOICE_ASSIST, media button hoặc lựa chọn trợ lý của firmware. Không suy từ DHU.
2. Nếu Android chuyển qua vai trò trợ lý, thử ROLE_ASSISTANT và thành phần VoiceInteractionService/phiên trợ lý phù hợp. Người dùng chọn mặc định qua giao diện hệ thống. Nếu firmware cho gán app, dùng Activity tiếp nhận phím qua tùy chọn chính thức.
3. Nếu phím phát media key, kiểm tra quyền nhận sự kiện của phiên hiện hữu, không tạo trình phát giả để giành phím. Nếu firmware mở cứng Kiki và không có cài đặt gán lại, đánh dấu chặn thay thế hoàn toàn. Không giả danh package, sửa firmware, dùng root hay Accessibility để chặn phím.

### Lệnh và ứng dụng đích

| Ví dụ | Cách xử lý | Trường hợp chưa đủ dữ liệu |
|---|---|---|
| “Chỉ đường đến đường Ba Tháng Hai, quận Mười” | Nhận tiền tố, giữ nguyên địa danh, mã hóa tham số và gọi Google Maps theo intent điều hướng | Hỏi lại khi trống. Nếu chỉ mở được tìm kiếm, báo đang tìm. |
| “Dẫn đường về nhà” | Dùng địa điểm do người dùng lưu cục bộ | Chưa có địa điểm thì đề nghị thiết lập khi xe đỗ. Không tự suy đoán. |
| “Mở Spotify”, “mở bản đồ” | Tra bảng bí danh và package đã cho phép, kiểm tra ứng dụng đích | Nếu thiếu ứng dụng, báo ngắn, không tự cài hoặc chuyển sang ứng dụng khác. |
| “Mở nhạc bolero”, “phát bài … của …” | Ưu tiên lệnh tìm/phát trước luật mở ứng dụng. Dùng chức năng công khai của trình phát. Kiểm tra trạng thái phát nếu được cấp quyền. | Nếu chỉ hỗ trợ tìm kiếm thì phải ghi rõ chưa tự phát. Không coi mở app là hoàn thành lệnh. |
| “Dừng nhạc”, “bài tiếp”, “bài trước” | Chọn MediaController của ứng dụng đang phát và kiểm tra action được hỗ trợ | Khi nhiều phiên không rõ đích, ưu tiên app người dùng đã chọn hoặc hỏi lại. |
| “Đừng mở nhạc”, câu ngoài phạm vi | Kiểm tra phủ định và mức khớp trước khi dispatch | Không thực thi với câu mơ hồ hoặc có nhiều lệnh xung đột. |

Giữ văn bản có dấu cho tham số. Dùng bản chuẩn hóa chữ thường, dấu câu và từ đồng nghĩa cho so khớp. Không đổi số nhà, tên đường và tên bài hát bằng một quy tắc chung. Không mở URL hoặc package tùy ý lấy từ lời nói. Định tuyến một lệnh mỗi phiên. Nếu Android chặn mở Activity từ nền, thử đường tương tác trợ lý hợp lệ và cung cấp nút xác nhận. Không báo thành công khi bị chặn.

Quyền truy cập phiên nhạc qua MediaSessionManager có thể cần người dùng bật NotificationListenerService. Giải thích phạm vi truy cập, không đọc/lưu nội dung thông báo, cho phép từ chối. Không yêu cầu danh bạ, vị trí riêng, toàn bộ danh sách app hoặc INTERNET trong bản lõi nếu không có nhu cầu. Khi mở Maps hoặc gửi truy vấn nhạc, ứng dụng đích có thể đưa nội dung ra mạng. Chế độ offline của trợ lý không đảm bảo các app đó offline.

## 5. Tài liệu nền tảng

- [Foreground service microphone](https://developer.android.com/develop/background-work/services/fgs/service-types) và [giới hạn khởi chạy nền theo API](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start). Tách hành vi Android 13 thực tế khỏi các giới hạn bổ sung từ Android 14.
- [Chia sẻ đầu vào âm thanh](https://developer.android.com/media/platform/sharing-audio-input), [audio focus](https://developer.android.com/media/optimize/audio-focus), [MediaSessionManager](https://developer.android.com/reference/android/media/session/MediaSessionManager).
- [RoleManager](https://developer.android.com/reference/android/app/role/RoleManager), [Google Maps Intents](https://developers.google.com/maps/documentation/urls/android-intents).
