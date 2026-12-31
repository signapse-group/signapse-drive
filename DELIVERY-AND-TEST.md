# Signapse Drive · Lộ trình triển khai và nghiệm thu

[Phạm vi](README.md) · [Kiến trúc](DESIGN.md) · [Roadmap và CI](ROADMAP.md) · [Đánh giá M1 trên Docker](emulator/M1-review.md)

Đã cài APK lab, đo tín hiệu mic và chạy mẫu tổng hợp trên BS12. Xem [biên bản M0–M1](LAB.md). Chưa thu bộ giọng người dùng, đổi trợ lý mặc định hay thử trên xe. Các ngưỡng bên dưới vẫn là mục tiêu đề xuất.

## 1. Lộ trình theo phụ thuộc

Ước tính sơ bộ cho một người phát triển Android có thiết bị thử và model sẵn dùng. Đơn vị là ngày công, chưa tính thời gian đợi thử xe, xin quyền sử dụng model, huấn luyện KWS mới hay tích hợp riêng của hãng. Cập nhật ước tính sau M0 và M1.

| Mốc | Phụ thuộc | Công việc và đầu ra | Điều kiện qua mốc | Ngày |
|---|---|---|---|---:|
| M0 · khả thi | Duyệt kế hoạch | Xác nhận firmware, ABI, route mic trên PC/xe, vai trò trợ lý, intent phím, launcher, Maps, trình phát, quyền khi boot. Ghi baseline và phương án trả lại mặc định. Kiểm tra license và nguồn KWS. | Có ma trận hỗ trợ và đường thử phím thật. Nếu chưa tiếp cận xe, chỉ kết luận khả thi trên PC. | 1–2 |
| M1 · thử engine | M0 có ABI, mẫu và model hợp lệ | [M1.1–M1.5](ROADMAP.md#3-phân-công-m1) gồm ASR/VAD, Intent VI, wake word, nối Lab và đo toàn chuỗi. Thử WAV và mic thật trên ARM64, theo dõi RTF, lỗi JNI và phím tối thiểu. | Có bảng A/B, bản ghi lỗi theo nhóm, lựa chọn model và kết luận có cần huấn luyện KWS. Nếu không có model đạt, chưa chốt engine. | 3–5 |
| M2 · bấm để nói | M1 chọn ASR | Hoàn thiện recorder, điều phối phiên, hủy, timeout, mic nổi tĩnh, báo trạng thái, TTS và quyền. Luật lệnh có thể chuẩn bị từ M0 bằng transcript giả. | Cắt mạng vẫn nhận lệnh, không chạy suy luận khi nghỉ, đổi app không mất mic. Thao tác nhanh không chạy hai phiên. | 3–5 |
| M2.1 · giao diện | M2 và [prototype](prototype/README.md) | Dựng màn hình quản lý native và mic nổi. | [Đối chiếu 1280 × 720](emulator/M2.md), thử từ chối quyền, kéo, đặt lại, hủy và đường WAV. | Trong M2 |
| M3 · hành động | M2 có phiên hoàn chỉnh, M0 biết app đích | Tích hợp Maps, app launcher, nhạc, audio focus, thông báo lỗi và quyền tùy chọn. Thử lệnh thực thay vì chỉ ghi transcript. | Mỗi nhóm lệnh có ca thành công, offline, thiếu app, bị từ chối và hủy. Xác minh nhạc thực sự phát và bản đồ đúng đích. | 3–5 |
| M4 · phím và nghe nền | M1 chứng minh khả thi, M2 có bộ điều phối | Hoàn thiện đường phím, KWS, chuyển từ wake word sang nghe, xử lý sleep, boot, cuộc gọi, mất mic. Thử chống tự kích hoạt từ TTS. | Phím và câu đánh thức cùng đi qua một phiên. Không phải giữ màn hình trợ lý phía trước. Không làm mất phím media. | 4–7 |
| M5 · thử thay thế | M3 và M4 | So sánh Kiki, kiểm tra tải kéo dài, nhiệt, độ trễ, hồi quy trên xe, kiểm tra chữ ký và quay lại bản gốc. | Có báo cáo đạt/trượt từng tiêu chí, danh sách phần còn thiếu và xác nhận khôi phục. Chỉ đề nghị chuyển mặc định sau khi đạt. | 3–5 |

Tổng 17–29 ngày công nếu không phát sinh nhánh huấn luyện hoặc hạn chế firmware. Có thể thử đường phím độc lập với model ASR, thử lệnh bằng văn bản độc lập với micro. **Không nên đợi tới M4 mới kiểm tra phím trên xe.** Nếu M0 xác nhận gọi cứng Kiki, trình bày lại phạm vi trước khi đầu tư bản thay thế hoàn chỉnh.

## 2. Mốc so sánh và cách đo

Trong các mẫu đo BS12 ở 30 Hz ngày 28/12/2026, CPU Kiki 26.12.01.03 từng là 24,91% một lõi khi có gợi ý, còn 1,31% khi chỉ có mic. RenderThread tương ứng 15,85% và 0,20%. Số khung mới 28,37/s và 0/s. PSS khoảng 168 MiB là snapshot khác khi Spotify ở trước. Chưa có đối chứng Kiki luôn nghe wake word đã xác nhận. Không lấy mẫu có gợi ý làm chuẩn duy nhất.

1. **Đúng thiết bị.** Kiểm tra model, serial, transport ADB và ưu tiên phiên DHU đang chạy. Dùng DHU USB 720p30. ADB có thể qua Wi-Fi riêng. Nếu mất ADB khi tắt mạng, dùng bộ đếm cục bộ của app và đọc sau khi kết nối lại. Không sửa driver, firmware hay thông số hiển thị.
2. **Cùng điều kiện.** So gốc chỉ mic với app chỉ mic. So hai chế độ nghe nền riêng khi xác nhận thực sự thu. Mỗi cấu hình lấy 5 cửa sổ 60 s sau ổn định, đo 2 phút đầu boot riêng. Giữ cùng trang, độ lớn nhạc, nguồn, mạng, thời điểm sau boot và điều kiện nhiệt. Lặp với Maps dẫn đường và nhạc đang phát.
3. **Tài nguyên.** CPU theo chênh lệch utime + stime chia CLK_TCK và thời gian thực, nhân 100, tính theo một lõi. Tách main, RenderThread, audio, KWS và ASR. Không cộng RenderThread lần nữa. Đọc gfxinfo và SurfaceFlinger theo lớp mic, meminfo PSS Java/native/graphics, thread, wake lock, byte UID và nhiệt. Đổi PID thì bắt đầu lại mẫu. Dùng Perfetto nếu có để khoanh vùng khựng UI hoặc giành CPU.
4. **Thời gian.** Ghi các mốc nguồn kích hoạt, recorder sẵn sàng, đầu/cuối tiếng nói, VAD kết thúc, transcript cuối, dispatch, app đích phản hồi. Đo riêng chờ VAD, giải mã và thời gian app ngoài. Ghi RTF bằng thời gian suy luận chia thời lượng âm thanh. Với streaming ghi cả phần xử lý còn lại sau cuối câu. Dùng mẫu WAV có mốc kết thúc đã đánh dấu, tránh dùng chính VAD làm chuẩn. Không gộp thời gian người dùng đọc lệnh vào độ trễ phản hồi.
5. **Lặp lại.** Tối thiểu 30 lượt mỗi đường gọi khi ấm, 10 lần mở lạnh, ba lần boot và 10 lần ngủ/thức. Báo p50/p95 với số mẫu, tách lỗi và timeout. Với boot ít mẫu ghi từng lượt. Thử 1/2 luồng, ngưỡng VAD, giữ/nhả model lần lượt, không đổi nhiều biến trong một lần.

## 3. Ngưỡng đề nghị review

Đây là mục tiêu ban đầu, chưa phải cam kết hiệu năng. Sau M1 ghi lại kết quả và lý do nếu cần điều chỉnh.

| Phép đo | Mục tiêu đề xuất | Điều kiện xem xét lại |
|---|---|---|
| Mic tĩnh, KWS tắt | 0 khung mới trong 60 s khi không đổi trạng thái, CPU trung vị ≤2% một lõi, RenderThread ≤0,5% | Tìm invalidate, timer và callback còn sống. |
| KWS bật, không có lệnh | CPU trung vị ≤8% một lõi, không vẽ liên tục, không chạy ASR toàn phần | Nếu vượt, đo riêng resample, VAD, KWS và số luồng. Không bỏ wake word để đạt số. |
| Bộ nhớ | PSS khi nghỉ sau nhả ASR ≤150 MiB, khi nghe nền ≤180 MiB, đỉnh một phiên ≤300 MiB | So cả native và bộ nhớ tiến trình phụ. Sau 50 phiên và thời gian nhả cache, PSS không tăng dai dẳng quá 10% so với trạng thái ấm ban đầu. |
| Kích hoạt và phản hồi | p95 chạm/phím → sẵn sàng nhận âm ≤300 ms khi ấm. Cuối câu → gửi lệnh ≤1,5 s p95 khi ấm, ≤3 s khi lạnh | Không tính thời gian tải mạng của Maps/Spotify vào ASR. Vẫn báo tổng thời gian tới kết quả thực. |
| Độ đúng lệnh | Đúng hành động và đủ tham số ≥95% khi yên, ≥90% khi có nhạc/ồn. Báo riêng từng nhóm, giọng và tên riêng. | Sai địa điểm hoặc phát nhầm bài phải ghi lỗi dù transcript gần đúng. |
| Wake word | Nhận ≥95% khi yên, ≥90% khi ồn, tối đa 1 báo nhầm trong 8 giờ âm thanh âm tính, không tự gọi do TTS | Báo tổng giờ và số lần. 8 giờ chỉ là vòng sàng lọc. Thử lại trên xe thật. |
| Phím, an toàn và offline | 30/30 lần nhấn hợp lệ kích hoạt đúng một phiên, không chiếm phím khác. Không có hành động ngoài ý muốn trong tập âm tính. Không truyền audio/transcript từ lõi trợ lý. | Một lỗi tranh mic, mở sai app do nhấn kép, mất tiếng hoặc cản camera lùi là lý do dừng thử thay thế. |

## 4. Tập tiếng Việt và ma trận kiểm thử

- Đề xuất tối thiểu 6 người nói, bao phủ Bắc, Trung, Nam. Mỗi người 30 câu ở hai điều kiện yên và có tiếng nền, tổng 360 lượt. Dành ít nhất 2 người chưa dùng khi tinh chỉnh cho kiểm thử cuối. Tách dữ liệu phát lại trên bàn và lời nói thực trong cabin. Chỉ thu mẫu có đồng ý, lưu cục bộ theo thời hạn thống nhất. Không bật lưu âm trong bản dùng hằng ngày.
- Mỗi bộ 30 câu có 10 câu bản đồ, 10 câu nhạc, 5 mở ứng dụng và 5 phủ định/ngoài phạm vi. Có quận, số nhà, đường trùng tên, từ tiếng Anh xen tiếng Việt, ca sĩ và bài hát gần âm. Đánh nhãn hành động, tham số, kỳ vọng hỏi lại hoặc từ chối trước khi chạy. Đo lỗi từ sau chuẩn hóa để chẩn đoán. Ưu tiên kết quả hành động thật.
- Tách bộ wake word gồm ít nhất 100 lượt dương mỗi điều kiện, có đọc liền lệnh và ngắt sau từ khóa. Tập âm tính có radio, podcast, hội thoại, từ gần âm và giọng TTS của chính app. Tinh chỉnh trên tập khác với tập báo cáo.

| Ca | PC/DHU, bench BS12 | Trên xe đỗ |
|---|---|---|
| Khởi động, quyền và vòng đời | Cài mới offline, từ chối từng quyền, mất quyền khi đang nghe, mở lại, khởi động lạnh, không có TTS | Bật nguồn, ngủ/thức, launcher tự mở Maps, mic xuất hiện đúng vị trí, thử lệnh đầu. |
| Kích hoạt | Chạm, hủy, bấm nhanh, wake word, giọng phát lại, hai trigger gần nhau | Nhấn ngắn/dài phím thật, nói ngay, mic gần/xa, nhạc nền, cửa kính đóng/mở. |
| Bản đồ | Truy vấn tên đường tiếng Việt, app vắng, tọa độ đã lưu, mạng tắt, địa danh mơ hồ | Maps đang dẫn đường, chuyển đích chủ động, nghe lại hướng dẫn, không che vùng điều khiển. |
| Âm nhạc | Spotify và trình phát cục bộ nếu có, hai phiên media, tìm bài, từ chối notification access | Âm thanh qua xe, tạm dừng và trả focus, gián đoạn cuộc gọi, nút trước/sau và âm lượng. |
| Độ bền | 50 phiên, thử tải 2 giờ, 8 giờ kiểm báo nhầm, kiểm tra RAM/nhiệt, mất kết nối USB | Màn hình thật, chuyển camera lùi trong điều kiện an toàn, không che hình hoặc mất âm thanh. |
| Quay lại Kiki | Dừng dịch vụ mới, kiểm tra giải phóng mic, trả vai trò và ứng dụng mặc định | Xác nhận phím, giọng nói, Maps và nhạc hoạt động như trước. |

### Kiểm thử phiên nghe P0

Đối chiếu [đặc tả phiên nghe](DESIGN.md#điều-kiện-nhận-và-chốt-lệnh). Từ M1.5, đếm quyết định mô phỏng trên JVM. Ở M2, đếm yêu cầu tới bộ nhận giả và kiểm tra riêng đường thu trên BS12. Chưa gọi Maps hoặc trình phát thật trong các ca này.

| ID | Tình huống | Kết quả bắt buộc |
|---|---|---|
| P0-MIC | Đảo thứ tự model sẵn sàng và PCM đầu tiên. Thử phòng yên, mic bị tắt, PCM toàn 0 kéo dài, luồng treo, đổi nguồn, mất quyền và tràn đệm. | Báo nghe một lần khi đủ điều kiện, kể cả khi chưa có lời nói. Không báo sẵn sàng giả. Khi đường thu hỏng, hủy câu dở, gửi 0 lệnh và không giữ mic của phiên lỗi. Kiểm tra phiên kế tiếp hoạt động. |
| P0-REPLAY | Phát lại cùng chuỗi hai lần. Đảo thứ tự hủy và kết quả cuối tại cùng mốc, thử hết hạn đúng biên, mở phiên mới khi callback cũ còn chờ. | Cùng đầu vào và thứ tự cho cùng kết quả. Hủy trước khi gửi hoặc đến đúng hạn hết hiệu lực thì gửi 0 lần. Nếu đã gửi trước khi hủy thì chỉ gửi 1 lần. Phiên cũ không nhả mic của phiên mới. |
| P0-FINAL | Thử câu thiếu đích, kết quả tạm, lời nói tiếp chưa giải mã, hai đoạn, kết quả cuối trùng và kết quả muộn. Đối chứng bằng hai phiên cùng nói “bài tiếp”. | Câu chưa đủ hoặc đã hết hiệu lực gửi 0 lần. Kết quả cuối hợp lệ lặp trong một phiên chỉ gửi 1 lần. Hai phiên hợp lệ gửi tổng cộng 2 lần. |

Chặn qua mốc tương ứng khi sai kỳ vọng. Trên BS12, đo từ chạm/phím đến lúc đủ điều kiện P0-MIC theo [ngưỡng hiện hành](#3-ngưỡng-đề-nghị-review), ghi riêng số lần không sẵn sàng và nguyên nhân. Thiếu thiết bị, phím hoặc đường thu thật thì ghi chưa thử cho phần đó. Kết quả JVM không thay thế phép đo thiết bị.

## 5. Cài thử và hoàn tác sau phê duyệt

- Lưu biên bản trước thử gồm phiên bản, trợ lý mặc định, gán phím nếu có, quyền, tình trạng wake word, mic và trình phát. Không sao chép token. Dùng package, authority và khóa ký riêng. Giữ nguyên Kiki cùng dữ liệu. Không dùng quyền root trong thiết kế ứng dụng.
- Bắt đầu với nút trong app. Sau đó thử từng quyền, mic nổi, phím, rồi nghe nền. Chỉ đổi mặc định khi thử nghiệm được duyệt. Không chạy hai trình nghe liên tục cùng lúc. Nếu không thể tạm ngưng bộ nghe cũ bằng tính năng được hỗ trợ, ghi hạn chế và thử trên máy phụ.
- Khi lỗi, dừng nghe và đóng overlay mới, trả trợ lý và gán phím về giá trị đã ghi, thu hồi các quyền đặc biệt đã cấp cho app thử, khôi phục trạng thái nghe của Kiki. Kiểm tra lại sau reboot nếu được duyệt. Không cần gỡ Kiki hoặc thay chữ ký.
- Đầu ra mỗi mốc gồm phiên bản APK và model thử, cấu hình, kết quả từng ca, số đo thô không chứa nội dung riêng tư, so sánh với mốc trước, lỗi còn mở và kết luận tiếp tục hay dừng. Không đánh dấu đạt cho mục chưa thử trên xe.
