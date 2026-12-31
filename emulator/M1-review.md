# Signapse Drive · Đánh giá M1

**Chốt M1 với R làm nền Lab cho M2 theo quyết định ngày 30/12/2026.** Lab nhận WAV trên Android, trả quyết định mô phỏng, có thể kiểm tra từng lỗi và so lại trên cùng bản thu. Tỷ lệ làm đúng lệnh còn thấp. Chưa có bộ đánh thức hoạt động tin cậy trên người nói mới. Không thay trợ lý mặc định hay bật nghe nền.

## Vòng tối ưu R ngày 30/12/2026

**Đạt kiểm tra hồi quy M1.5 so với L. Độ nhạy trên người thật còn thấp. M2 dùng chạm để nói, tiếp tục tối ưu AI riêng. Chưa nghiệm thu ARM64, mic cabin hoặc quyền phân phối model.** Android 13 API 33 x86_64 trên Docker. APK R có SHA-256 `cbd2c325d8f5d9f65720a1fc622c345c937bb37ca68609fc67354722d2e0fa70`. Giữ nguyên model và Intent VI của P. Bài tải hai giờ dưới đây thuộc P.

| Chỉ số | P | R |
|---|---:|---:|
| [Nhóm cảnh báo so với L](M1-r-diff.csv) | 7/215 | 0/215 |
| Lệnh đúng ngay, gồm tham số | 535/1.304 | 535/1.304 |
| Hỏi thừa khi có thể làm ngay | 74/1.269 | 66/1.269 |
| Hỏi trên câu âm tính | 50/3.655 | 50/3.655 |
| [Từ gọi thật trên luồng gốc](M1-continuous-r.csv) | 14/56 | 24/56 |
| Từ gọi thật trên luồng nhiễu 10 dB | 6/56 | 19/56 |
| Báo nhầm trên 200 lượt âm tính VN-SLU | 0 | 0 |
| [Báo nhầm trên 8 giờ FLEURS](M1-stream-r-comparison.csv) | 0 | 0 |
| Nạp ASR trong 8 giờ | 54 | 143 |
| CPU quy đổi một lõi | 1,525% | 2,814% |

**ASR và xác minh lệnh.** Cả bảy nhóm đều có lỗi khi chọn trọng số cho nền mạnh. R nâng ngưỡng tỷ lệ công suất từ 0,1 lên 0,2. Với điểm nền từ 0,2 đến dưới 0,8, bộ gốc chỉ có quyền bác yêu cầu hỏi lại nếu thiếu bằng chứng. [57 lô lệnh](M1-r-matrix.csv) và [9 lô từ gọi](M1-wake-r.csv) không có sai hành động, sai tham số, vượt xác nhận hay báo nhầm. Khôi phục ca mở nhạc 60 của track2-10db nhưng mất một lượt tắt nhạc từng tăng ở track1-10db so với P. So với L vẫn thêm 13 lượt đúng và không mất lượt đúng nào. Các bộ này đã được dùng để sửa lỗi.

“Tắt nhạc” giữ 36/64 trên off1–2. [Lần thu thứ tư](M1-fourth-r.csv) giữ 6/32 câu tắt khi nhạc lớn ngang giọng, mất một lượt mở ở 10 dB so với P. [Dừng nhạc](M1-room-pause-r.csv) giữ 76/179 bản gốc, 21/179 khi nhiễu, luôn hỏi khi chép đúng. [Tắt thiết bị khác](M1-room-rivals-r.csv) và [các bản trộn nhạc](M1-room-music-r.csv) không có hành động trên 2.132 lượt âm tính.

**Wake word.** ONSET kiểm tra mốc VAD và các độ lệch −80, +80, +160 ms cho riêng mạng đề xuất, giữ ngưỡng 0,98 và hai lần ASR trên cửa sổ gốc. Áp dụng cùng cách cho PREFIX trên tệp rời đã gây [một báo nhầm ở Q](M1-vnslu-q.csv) trên câu cạnh tranh có nhiễu ở lô 2. R giữ một mốc cho [tệp rời](M1-vnslu-r.csv), đạt 27/56 và 20/56 trên nhóm kiểm tra. Không báo nhầm trên cả 400 lượt âm tính phát triển và kiểm tra. So sánh trên cùng bản thu đã dùng trước đó, không phải nhóm người nói mới.

[Luồng liên tục](M1-stream-r-all.csv) đạt 99/100 trên cả hai bộ Piper kiểm tra và không tự gọi lúc TTS. [Stress](M1-stream-r-stress.csv) không báo nhầm. PSS sau xác minh lớn nhất trên FLEURS là 211,0 MiB, vẫn vượt 180 MiB. [Đối chứng 7 câu](M1-controls-r.csv) giữ nguyên điểm P và đủ 10 khoảng cách mỗi lượt. Build qua 53 bài JVM và 30 bài Python. Lint có 0 lỗi và 5 cảnh báo.

## Kết luận vòng Docker ngày 29/12/2026

**Hoàn tất đo Lab, chưa đạt để chuyển M2.** Bản P dùng R4 Extended một luồng, BACKGROUND, Silero 450/150 ms và Hybrid v3 cho lệnh. Từ gọi dùng PREFIX trên từng tệp và ONSET với VI Extended trên luồng liên tục. Chỉ bản giả lập tắt CPU arena. SHA-256 APK x86_64 là `69db2a2d649fa2fa11353f0d8b44b4494b40a49cf6505664ef042c302570a01c`, debug ARM64 chỉ build là `e9ac68041be52a181203c27388be5d92a649cf663d28a539fb7afdf57e6dafda`. Dùng các tệp model ghim như N bên dưới.

### M1.5 và phần bổ sung từ Freefall

[So P với chuẩn L theo mã ca](M1-p-diff.csv) gồm 66 lô, 215 nhóm. [57 lô lệnh](M1-p-matrix.csv) và [9 lô từ gọi](M1-wake-p.csv) có tổng 4.959 lượt. 208 nhóm ổn định hoặc cải thiện, 7 nhóm cảnh báo, 0 nhóm bị chặn. Tất cả là quyết định mô phỏng.

| Chỉ số | L | P |
|---|---:|---:|
| Đúng ngay trên 1.304 lượt có đáp án hành động | 522 | 535 |
| Hỏi thừa trên 1.269 lượt được thực hiện ngay | 72 (5,67%) | 74 (5,83%) |
| Hỏi trên 3.655 lượt không cho phép hành động | 50 | 50 |
| Hỏi trên 26 lượt bắt buộc xác nhận | 6 | 6 |
| Hành động sai, sai tham số, bỏ qua xác nhận, kích hoạt nhầm | 0 | 0 |

P thêm 14 lượt đúng và mất một lượt mở nhạc ở vkyc-track2-10db, mã 60. Sáu nhóm tăng hỏi thừa gồm stop ở test2, secondnoise2, music0, track1-0db và play ở secondnoise3, track1-0db. Giữ kết quả [lần đầu trượt](M1-blocked.csv) và [phát lại sau sửa](M1-replay.csv). Không coi từ chối thay xác nhận là đã hoàn thành lệnh.

### Lệnh ngắn và từ gọi

- P đúng 36/64 câu tắt nhạc ở off1–2. [Lần thu thứ tư](M1-fourth-p.csv) khi nhạc lớn ngang giọng đúng 6/32 thay cho 0/32 của REPEAT. Trên [179 câu dừng nhạc](M1-room-pause-p.csv), số chép đúng và hỏi lại tăng từ 71 lên 76 ở bản gốc, từ 16 lên 21 khi nhiễu. [Với nhạc](M1-room-music-p.csv) đúng 32 ở 10 dB và 6 ở 0 dB. Chỉ thử nghe lặp khi câu ngắn còn bằng chứng phù hợp, không có từ chặn và cả hai bản sao đều được chép đúng. Không tự thực hiện. [Tắt thiết bị khác](M1-room-rivals-p.csv) cộng hai nền nhạc có 0/2.132 hành động, 101 lần hỏi.
- [Phát triển ONSET](M1-continuous-dev-p.csv) loại R4 khi dùng xác minh từ gọi vì có một báo nhầm. VI có 0/200 báo nhầm. Trên [giọng thật kiểm tra liên tục](M1-continuous-p.csv), VI nhận 14/56 gốc, 6/56 có nhiễu và 0/200 báo nhầm. Trên [tệp rời](M1-vnslu-p.csv) PREFIX nhận 27/56 và 20/56. Cần KWS chuyên dụng.
- [Cùng 8 giờ FLEURS](M1-stream-p-comparison.csv) có 0 báo nhầm. Từ L sang P số lần nạp giảm 163 xuống 54, CPU một lõi quy đổi tăng 1,35% lên 1,525%. PSS trung vị chờ 86,5 MiB, lớn nhất sau xác minh 206,5 MiB, vượt mục tiêu nghe nền 180 MiB. [Gần âm, TTS và nhạc riêng](M1-stream-p-all.csv) cùng [stress](M1-stream-p-stress.csv) đều không báo nhầm. Hai bộ [0 dB](M1-stream-p-loud2.csv) đạt 89/100 mỗi bộ. Vòng O dừng sau ba lô của All, chỉ P có đủ vòng cuối.

### RAM, tốc độ và độ bền

- [Lấy mẫu trong lúc chạy](M1-trace-p.csv) trên 48 đoạn dài ghi PSS tối đa 267,8 MiB khi xử lý, sau câu tối đa 208,5 MiB. Mẫu cách nhau tới 124 ms nên vẫn có thể bỏ sót đỉnh ngắn. So riêng với [đo định dạng và bộ cấp phát](M1-integration.md#giảm-ram-của-asr).
- [Hai giờ thực](M1-soak.csv) và [26 mốc cùng kết quả cuối](M1-soak-trend.csv) có 1.440 phiên cách nhau 5 giây, 576/864 lệnh đúng, 0 sai, 0 quá hạn, p95 ấm 326,6 ms. Lặp lại 60 câu tổng hợp, không tăng số mẫu độc lập. CPU 3,185% một lõi. PSS phiên 10, phiên 50 và cuối lần lượt 195,0 / 206,0 / 200,8 MiB, tăng cuối 3,01%. Sau nhả 60 giây còn 123,1 MiB.
- [Năm cửa sổ nghỉ](M1-idle.csv) đều 0 khung mới, CPU trung vị 0,0656%, RenderThread trung vị 0%. [Đối chứng 7 câu](M1-controls-p.csv) eSpeak và Piper lần lượt 2/7 và 4/7 với BASE, 4/7 và 6/7 với RECHECK, 3/7 và 6/7 với R4 BEAM16. Mỗi lượt đủ 10 khoảng cách từ gọi. Đã kiểm tra chuyển khóa Docker giữa hai tiến trình.

## Mốc và bằng chứng

| Mốc | Kết quả có thể kiểm tra | Giới hạn |
|---|---|---|
| M1.1 · ASR và VAD | [So model, câu ngắn](M1.md), [bản thu dừng nhạc](M1-pause-real.md) và [biên VAD](M1-integration.md#vad-và-thời-điểm-sẵn-sàng). Trên 3.764 lượt đối chiếu biên có 36 lượt không nhận tiếng và 8 lượt tách nhiều đoạn. | Mốc năng lượng tự động. Thiếu nhãn biên lời người và mic trong cabin. |
| M1.2 · Intent VI | [Phiên Intent VI](../intent/cascade/README.md) chọn Hybrid v3 để thử nối. Giữ đúng 333/464 lệnh, hoãn 131. Chặn 285/285 trường hợp cần chặn. | Đo văn bản. Không dự đoán được độ đúng sau nhận giọng nói. |
| M1.3 · Wake word | [Luồng liên tục](M1-stream.md) và [312 câu VN-SLU](M1-vnslu.md). | Bài liên tục và bài trên từng tệp có cách phát hiện khác nhau. Cần KWS chuyên dụng, tiếng vọng và người nói độc lập. |
| M1.4 · Tích hợp | [VAD → ASR → Hybrid → xác minh](M1-integration.md#giao-diện-và-chấm-điểm). Kiểm tra thời hạn, hủy, sai mã phiên, lặp, mâu thuẫn, phủ định và tham số. | Chỉ mô phỏng. Chưa gửi yêu cầu và chưa quan sát kết quả tại ứng dụng đích. |
| M1.5 · So toàn chuỗi | [Độ trễ và RAM](M1-integration.md#nạp-model-và-ram-toàn-chuỗi), [chuẩn hồi quy](M1-baseline.csv), [phân tích lỗi](M1-diagnostics.csv). | Docker Android 13 API 33 x86_64, 2 vCPU, 2 GiB, firmware giả lập TE1A.240213.009. Chưa đo bản mới trên ARM64. |

## Đối chứng và cách đọc

- **Bản L** dùng Cabin R4 Extended một luồng, REPEAT, Silero 450/150 ms và Hybrid v3. Đúng 36/64 câu “tắt nhạc” ở hai lô off. [Một bản thu “dừng nhạc”](M1-integration.md#so-các-model) chép đúng và phải hỏi lại. 24 bản trộn từ câu này không làm tăng số người. “Dừng phát nhạc” còn bị quy tắc xung đột của Intent VI chặn.
- **Bản N** chọn bộ lọc âm thanh theo mức nền trước khi nhận dạng. [Thử trên lần thu thứ tư của 32 người](M1-fourth-n-paired.csv) tăng “tắt nhạc” từ 0 lên 6/32 khi nhạc lớn ngang giọng. Kết quả còn thấp. Với [179 bản “dừng nhạc” mới](M1-pause-real.md), R4 Extended chép đúng 71 bản gốc, luôn hỏi lại nếu khớp. Không có hành động trên 2.132 lượt tắt thiết bị khác, có 101 lần hỏi.
- [Bộ chuẩn L](M1-integration.md#sai-lệnh-và-hỏi-thừa) gồm 4.959 lượt, trong đó 3.655 lượt không được phép thực hiện lệnh. Có 0 hành động nhầm và 50 lần hỏi trên các lượt này. Trong 1.269 lượt có thể chấp hành ngay, 72 lượt bị hỏi thừa. Tập gồm bản gốc, bản trộn, dữ liệu phát triển và giọng tổng hợp. Không coi đây là 4.959 câu độc lập.
- Đã có [lỗi hành động trên câu hợp lệ](M1-integration.md#lỗi-khi-thử-48-người-tách-riêng) ở bản H, [lỗi khi nối ban đầu](M1-bridge.csv) và [báo nhầm ở bản dò cũ](M1-stream.md). Giữ các lần trượt. Mốc 0 chỉ có ý nghĩa trên cấu hình và dữ liệu cụ thể.
- [Đường chấm cũ](M1-controls-l.csv) dùng eSpeak và Piper, mỗi lượt có 10 khoảng cách từ gọi. VI gốc BASE đúng 2/7 và 4/7. VI Extended RECHECK đúng 4/7 và 6/7. R4 Extended BEAM16 đúng 3/7 và 6/7. Không trộn số này với điểm hành động có tham số.

## Điều kiện còn thiếu

1. Dùng [quy trình 360 lượt](README.md#chuẩn-bị-30-câu-mỗi-người) của sáu người có đồng ý, 30 câu mỗi người, hai điều kiện. Dành riêng hai người cuối. Cần ít nhất 48/50 khi yên, 45/50 khi ồn và không hành động ngoài ý muốn trên 20 câu âm tính. Chưa có mẫu cabin được duyệt. Các bản thu công khai và kịch bản tổng hợp không thay được bộ này.
2. [Trên BS12 và xe đỗ](../DELIVERY-AND-TEST.md#4-tập-tiếng-việt-và-ma-trận-kiểm-thử), đo lại ARM64, phím 30 lần, mic thật, phản hồi cuối câu, nhiệt, nền, ba lần boot và mười lần ngủ/thức. Đo KWS với người khác, nhạc và TTS. [Kết quả phần cứng trước đây](../LAB.md) không chứng nhận bản thử hiện tại.
3. Rà lại [quyền của model và dữ liệu](M1-integration.md#tài-sản-và-quyền-sử-dụng) trước khi đóng gói. APK thử tách ABI và không nhúng model, bản thu, văn bản hay khóa của trợ lý khác. [Cách chuẩn bị và chạy](README.md#m14-và-m15--đo-toàn-chuỗi) dùng khóa Docker chung. Không cần cài lên BS12 để lặp bài giả lập.

**Kế hoạch còn lại.** Ước tính cũ cho M2–M5 là 13–22 ngày công sau M1. Chi phí này chưa bao gồm thu và đánh dấu dữ liệu, huấn luyện KWS, chọn lại ASR, xin quyền phân phối và chờ xe. Ưu tiên chốt bộ mẫu được phép dùng và khả năng lấy phím thật trước khi cam kết lịch giao. Không cộng ngày công của hai phiên vào thời gian chạy máy.

## Bản thử N

Bản nội bộ trên nền commit `0ab49130835fd26ab12a8ce5d64570a354186f0d`, có thay đổi cục bộ. APK không chứa trọng số suy luận. [Quy trình chạy](README.md) kiểm tra băm khi chép và trước khi nạp. Chỉ dùng các bản thử ở máy nghiên cứu.

| Tệp | SHA-256 |
|---|---|
| APK emulator x86_64 | `08996ecb78eb21a0762a5cd9bcef95c51d1b98eef60a35692a4b660fbb2a06ac` |
| APK debug arm64-v8a, chỉ build | `f982079a3b8690ab2914eb4c951cb301500aef5d9284e217b25a3746c42c70f0` |
| R4 Extended ONNX | `349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734` |
| R4 ORT | `ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81` |
| VI Extended ONNX | `6d1cdfc4095c74ec87a656b1c808c23f5c3917f1e9ad4b9e3be5aa36044ab887` |

Các tệp còn lại được ghi ở [manifest VI, VAD và Hybrid](../app/src/main/assets/models.sha256), [Cabin R4](../app/src/main/assets/r4.sha256), [Cabin R1](../app/src/main/assets/r1.sha256), [hai bộ lọc nhạc](M1-integration.md#đổi-trọng-số-kiểm-tra-âm-thanh) và [bộ lọc tiếng gọi](M1-vnslu.md#thử-bộ-lọc-đầu-câu).

**Kiểm tra cục bộ.** JDK 21, SDK 35, hai ABI tách riêng, 51 kiểm thử JVM và 30 kiểm thử Python qua. Android Lint báo 0 lỗi, 6 cảnh báo gồm phiên bản SDK mục tiêu, Android Gradle Plugin, hai cấu hình ABI ChromeOS, chính sách sao lưu và biểu tượng ứng dụng. Giữ nguyên cấu hình Lab. GitHub Actions của commit nền thành công. Chưa đẩy bản thay đổi cục bộ lên GitHub.

[Lộ trình](../ROADMAP.md#3-phân-công-m1) · [Ngưỡng đánh giá](../DELIVERY-AND-TEST.md#3-ngưỡng-đề-nghị-review) · [CI thành công trên commit nền](https://github.com/signapse-group/signapse-drive/actions/runs/52355981521)
