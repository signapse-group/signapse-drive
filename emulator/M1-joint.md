# Signapse Drive M1 · Bàn giao nghiên cứu sau R

**Giữ R trong ứng dụng M2–M4, tiếp tục dùng chạm để nói.** Các thử nghiệm dưới đây chỉ phát lại tệp và chấm quyết định mô phỏng. Không gửi lệnh, không cấp quyền micro hoặc mở Maps, Spotify. Chưa xác nhận trên ARM64, micro, loa hoặc xe. Không có bộ nghiệm thu cabin độc lập.

## Hướng hiện tại · ASR có sẵn, dừng huấn luyện

Đóng băng V8 làm đối chứng. [Bản BS12 dùng thử](BS12-trial.md) có package riêng, dùng bộ R gốc, có kiểm tra đích giả cho M3 và M4. Không chuyển trọng số nghiên cứu vào ứng dụng. [Danh mục 32 mục về quyền sử dụng](../tools/m1_asr_open/licenses.csv) ghi riêng model gốc, bản chuyển đổi, runtime, dữ liệu và hạng mục còn phải duyệt trước khi phân phối.

[Sàng lọc PC](M1-asr-screen.csv) dùng một luồng CPU, mỗi bản ghi chỉ giải mã một lần, không gợi ý, không gọi Intent hoặc bộ chặn âm học. 96 câu VKYC unseen1 gồm 16 mở nhạc, 16 tắt nhạc, 64 câu thiết bị khác. Cùng 96 WAV trộn riêng với DEMAND TCAR kênh 1 ở 10 dB. Thêm 22 FOSD và 30 FLEURS đọc nguyên câu. Tổng 244 lượt từ 148 bản thu. Các câu dài kiểm tra tính tổng quát, có thể trùng nguồn học model. Tính từ sau chuyển chữ thường, chuẩn hóa NFC và bỏ dấu câu, giữ dấu tiếng Việt. Không quy đổi số viết bằng chữ. Đệm trái 100 ms nếu dài tối đa 2 giây. Không lưu bản chép ra Git. Đối chiếu băm cả âm thanh và nhãn theo nhóm.

[Sàng lọc bổ sung](M1-asr-more.csv) dùng unseen2 và unseen3, 384 lượt mỗi cấu hình. Gộp ba lô cho 96 câu nhạc và 192 câu khác ở mỗi điều kiện. V8 đúng 83/96 câu nhạc gốc và 85/96 trộn TCAR, R đạt 65/96 và 67/96, VietASR beam 4 đạt 44/96 và 46/96. Số lượt khi trộn cao hơn một chút không chứng minh tiếng ồn có lợi. Dùng lặp cùng nền giữa các lô. Đây là phát lại giọng có sẵn trộn tiếng xe, chưa có người nói trực tiếp trong xe thử.

[Runner](../tools/m1_asr_open/bench.py) dùng cùng encoder R4 Extended, decoder, tokens, beam 16 cho R và V8. V8 dùng joiner V6 đã ghim vì các bước mới sau đó thuộc xác minh lệnh. VI là Zipformer 2025-04-20 greedy. [VietASR và Moonshine](../tools/m1_asr_open/other.py) dùng tệp ghim ngoài repo. Moonshine FP32 thay cho bản chuyển INT8 trả rỗng 7/7 ở bước thử ban đầu, chưa xác định nguyên nhân. [PhoWhisper](../tools/m1_asr_open/pho.py) dùng đồ thị ONNX INT8 của pdnhan, giải mã greedy tiếng Việt. [Vosk](../tools/m1_asr_open/kaldi.py) dùng nguyên từ vựng, không giới hạn ngữ pháp theo tập chấm. Thời gian trên PC chịu ảnh hưởng của các tiến trình chạy đồng thời và ưu tiên thấp. Không suy ra p95 trên BS12. [Phép đo TinyASR riêng](M1-v8-tinyasr-pc.md) dùng tập khác.

## V8 · Mốc đối chứng đã đóng băng

V8graph và V8stable là hai APK riêng biệt. Lượt đối chiếu toàn ma trận V8stable được dừng theo yêu cầu sau [32 lô](M1-v8-stable-partial.csv), các số theo nhóm khớp với V8graph trên phần giao. Không lấy kết quả từ hai APK để suy diễn điểm toàn chuỗi.

* **V8graph** — [66 lô Android](M1-v8-android.csv), [so từng ca](M1-v8-audit.csv). Thử thêm bộ kiểm âm còn lại khi bộ đầu cho điểm trong vùng cần hỏi, giữ mọi phủ quyết cứng. [Điều kiện](../tools/m1_music/stage_peer.py) gồm cả câu trùng trong các lần giải mã và điểm tối thiểu 0,8 ở cả ba tốc độ của bộ còn lại. Thêm 11 lệnh đúng trong 37 lượt kiểm, không mất lượt đúng cũ. 681/1.304 lệnh, gốc 449/736, nhiễu 171/341. 0 hành động sai, 0 sai tham số, 0 BLOCK. [Còn 9 WARN so với R](../tools/m1_music/warn-v8.csv), 8 bất đồng, 3 chặn âm học và 1 sai từ trong 12 lượt hỏi mới. P95 FILE lạnh 2.878 ms, ấm 588 ms. Đây là đường FILE phòng thử nghiệm, chưa phải MIC trên BS12.
* **V8stable** — [30 luồng](M1-v8-stream.csv) và [32 lượt lấy mẫu PSS riêng](M1-v8-trace.csv). Bộ dò CNN giữ nguyên. [Encoder tối ưu trước khi xuất](../tools/m1_wake/export_mapped.py) với cờ `--layout`, chỉ cho CPU x86_64 tương thích. [Phép thử số](../tools/m1_wake/graph-v8.csv) cho cùng đầu ra trên 145.920 phần tử tổng hợp với mô hình gốc tối ưu đầy đủ trên PC. [Lọc tiếng ù](../tools/m1_wake/stage_rumble.py) khi 3/4 khoảng 0,5 giây gần nhất có năng lượng tần thấp chiếm ưu thế. Giọng sạch 33/56, nhiễu trắng 26/56, gọi xen 48/50. Không kích hoạt nhầm trong 8 giờ FLEURS, 158 lần nạp, CPU trung vị 3,498% một lõi. Đỉnh 167.993 KiB trên 54.643 mẫu, có thể sót đỉnh ngắn. Lần nạp nền chậm nhất 7.361 ms, không dùng p95 FILE để thay cho chi phí nạp nền.
* **Nền xe** — [TCAR](M1-v8-tcar.csv) 33/56 ở 10 dB và 34/56 ở 0 dB, [bản thu khởi động xe](M1-v8-start.csv) 35/56 và 29/56, cả bốn lô đều không báo nhầm ở V8stable. V7 đạt 32, 31, 34 và 27. Hai bản thu nền được lặp theo độ dài luồng. V7 và V8graph báo nhầm trên âm tính TCAR 10 dB. V8filter có một kích hoạt sớm ở lô khởi động xe 0 dB. Kiểm tra thời gian token và chặn bằng cạnh VAD đều trượt. Lọc riêng VAD giảm độ nhạy. Các thử nghiệm này khiến hai nguồn trở thành bộ hồi quy. Không dùng làm nghiệm thu cuối.
* Thiemann, Ito và Vincent (2013), [DEMAND](https://doi.org/10.5281/zenodo.1227121), CC BY 4.0. Trích kênh 1 và trộn lại. Stephan, PDSounds #194, [Starting a car and driving](https://commons.wikimedia.org/wiki/File:Starting_a_car_and_driving.ogg), tác giả đưa vào phạm vi công cộng. Hạ mẫu 16 kHz, trộn mono và ghép với VN-SLU. [Nguồn và hạn chế](../tools/m1_data/cabin-sources.csv), [công cụ trộn](../tools/m1_wake/tcar_v8.py). Chưa có quyền truy cập bộ lệnh trong xe của FutureBeeAI.

## V7 · Mốc trước V8

## V7 · Ngày 31/12/2026

Docker Android 13 API 33 x86_64, một luồng ASR. [66 lô](M1-v7-android.csv) và [30 luồng](M1-v7-stream.csv) dùng cùng APK v7trim, SHA-256 `a5f35edcda8ba65019a44e48e8c01eac518d054c8640a8b9655d11843794c968`. Tập hồi quy đã dùng để phát triển. Không dùng các số này để chứng nhận cabin.

| Chỉ tiêu | V6 | V7 |
|---|---:|---:|
| Đúng cả lệnh và tham số / 1.304 lệnh | 669 | 670 |
| Đúng trên 736 lượt gốc được phép thực hiện | 441 | 442 |
| Nhiễu 10 dB / 341 | 170 | 170 |
| Nhạc 10 dB và 0 dB / 96 mỗi mức | 34 và 24 | 34 và 24 |
| Đúng lệnh có tham số / 228 | 70 | 70 |
| Hỏi thừa / 1.269 | 63 | 62 |
| WARN so R / L | 13 / 12 | 12 / 11 |
| Gọi thật sạch / nhiễu trên 56 mỗi bộ | 33 / 25 | 32 / 26 |
| CPU trung vị một lõi trên 8 giờ FLEURS | 3,058% | 2,782% |

### Đối chiếu lệnh và cảnh báo

[Ghép từng ca với V6](M1-v7-audit.csv), [FILE](M1-v7-files.csv) và [PREFIX](M1-v7-prefix.csv) với R, V3 và V4c. Giữ R4 Extended ONNX, joiner V6 `897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216`. [Xác minh thêm trước Intent](../tools/m1_music/stage_tempo.py) chỉ khi bất đồng về cụm nhạc ngắn trong một đoạn FILE, đủ điều kiện từ vựng và cả hai kiểm âm đạt 0,8. Phải chép trùng toàn câu ở cả hai độ dài 95% và 105%, giữ kiểm tra phía sau. [Sàng lọc](../tools/m1_music/disputes-v6.csv) và Android đều cho hai lượt cần kiểm tra trong các WARN. Chỉ unseen1 đạt, tắt nhạc 10 → 11/16. test2 vẫn hỏi. Không dùng lượt quét PC mở rộng đã dừng giữa chừng để kết luận.

* [M1.5](M1-v7-diff.csv) không có BLOCK. Trong 4.959 lượt không có hành động sai, sai tham số, đánh thức nhầm, bỏ xác nhận hoặc hết hạn. Giữ cả hai lệnh từng mất ở V5. Có 62 lượt hỏi trên âm tính và 8/26 lượt hỏi bắt buộc. [Bộ ngoài ma trận](M1-v7-room.csv) có 0 hành động trên 712 lượt, 81/179 câu dừng được nhận đúng và hỏi, 26/533 câu cạnh tranh bị hỏi.
* [12 WARN so R](M1-v7-prompts.csv) gồm tắt ở pairs-noise và test2, mở ở noise1, second1, secondnoise2, musicref, music10, track1, secondnoise1, music0, second2 và ứng dụng ở wakefinal. Trong 16 câu hỏi mới có 8 bất đồng ASR, 7 chặn âm học, 1 ở wakefinal. Có 15 bản chép đúng nhưng không đủ bằng chứng để thực hiện. Không bỏ kiểm âm, không chuyển sang từ chối để xóa WARN. [Phân loại lỗi](M1-v7-causes.csv).
* FILE p50 sẵn sàng 1.632 ms, p95 lạnh 2.690 ms, ấm 566 ms. PREFIX p95 lạnh 2.475 ms, ấm 379 ms. PSS lấy mẫu sau câu tối đa 207,9 MiB, sau nhả 125,6 MiB. Không tính độ trễ chờ thêm âm thanh của ONSET vào FILE.

### Đánh thức và bộ nhớ

Giữ hai CNN `c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502`, ngưỡng, hai cửa sổ xác minh và khóa TTS. Các thử nghiệm [tốc độ](../tools/m1_wake/rates-dev-rejected.csv), [lọc](../tools/m1_wake/views-dev.csv) và [beam](../tools/m1_wake/beam-dev-rejected.csv) chưa được chọn. [Thử trên PC](../tools/m1_wake/context-dev-rejected.csv) tăng 37 → 38/56 dev nhiễu, ban đầu gác lại vì trễ. [Thử lại trên Android](../tools/m1_wake/stage_context.py) chờ thêm 800 ms âm thật khi lần đầu trượt và có nhiễu băng rộng, sau đó thử tốc độ 95%. Dev sạch giữ 42/56. Trên kiểm tra nhiễu có 18 lượt chờ. Cấu hình đồng thời đổi cách chạy encoder nên không thể quy mọi thay đổi cho thời gian chờ.

Không báo nhầm trên 8 giờ FLEURS (157 lần nạp, 801,406 giây CPU), 400 mẫu âm tính giọng thật gồm cả dev, near, stress, nhạc riêng hay tiếng phát TTS. Gọi xen 49/50. Piper clean2, noise2, lownoise2, lowmusic2 đạt 98, 100, 95, 90 trên 100. CPU riêng near 9,86%, stress 9,49%. Chi phí nạp lớn nhất được ghi trong luồng là 1.328 ms, đồng hồ nạp dừng trước bước đối chiếu trang.

[Các lần thử RAM](M1-v7-memory.csv) trên dev nhiễu, tính cả lúc giải mã. Ánh xạ ORT với Activity đạt đỉnh 208,3 MiB, bỏ giao diện còn 202,7 MiB, ONNX tách trọng số 212,7 MiB. JNI đầu thiếu liên kết libc. Hai lần sau dừng vì ORT ánh xạ riêng có quyền ghi. [Bản Lab](../tools/m1_wake/window.c) kiểm tra duy nhất một vùng đúng đường dẫn và kích thước, chuyển sang chỉ đọc rồi so từng khối với tệp đã kiểm SHA trước khi nhả. Nhả định kỳ 12 ms còn 182,1 MiB. Nhả ngay từng khối đã đối chiếu và [nhả mỗi 6 ms khi giải mã](../tools/m1_wake/WeightWindow.kt) còn 143,1 MiB. Luôn đợi luồng phụ kết thúc trước khi đóng phiên. Chỉ dùng trong tiến trình Lab một chủ sở hữu trên ABI đã kiểm tra. Không đưa JNI này sang sản phẩm. [MADV_DONTNEED](https://man7.org/linux/man-pages/man2/madvise.2.html) cho phép đọc lại trang khi cần. Cache tệp hệ điều hành có thể còn trong RAM.

[32 lượt đo riêng](M1-v7-trace.csv) gồm 30 luồng và 2 dev. 54.415 mẫu, đỉnh **168.527 KiB (164,6 MiB)** ở humanothernoise. Không lô nào vượt 184.320 KiB. Nghỉ 20 ms giữa các lần đọc, cách nhau tối đa 240 ms, có thể sót đỉnh ngắn. [Lượt đo CPU](M1-v7-stream.csv) không chạy bộ lấy mẫu, PSS trước quét tối đa 70,5 MiB và sau nhả 100,6 MiB. Instrumentation cùng tiến trình phát tệp không có giao diện, chưa đo dịch vụ micro thật. Bài tải FILE hai giờ không chạy qua ONSET, chưa có phép đo liên tục hai giờ trong một tiến trình nghe nền.

### Dữ liệu và tái lập

[52 đoạn giọng đọc bổ sung](../tools/m1_data/held_v7.py), 611,676 giây. Chỉ kiểm ASR V6 trên PC, không huấn luyện. Không đoạn nào bị chép nhầm thành ba lệnh nhạc ngắn.

* [Google FLEURS](https://huggingface.co/datasets/google/fleurs) từ kho test hiện có, loại trùng câu train, dev và 48 mẫu cũ. [30 đoạn](../tools/m1_data/fleurs-V6.csv) đúng nguyên câu 8/30 và 5/30 với nhiễu trắng 10 dB. Lỗi từ 140 và 142 trên 1.167. Nhóm chữ số 0/6 ở cả hai chế độ, có khác biệt cách viết số.
* [FPT Open Speech Dataset V4](https://data.mendeley.com/datasets/k9sxg2twv4/4), Duc Chung Tran, Copyright 2018 FPT Corporation, CC BY 4.0 và thông báo FPT như mục V6. [Chuẩn bị](../tools/m1_data/prepare_v7.ps1) kiểm SHA nguồn, loại trùng âm và nhãn với 37 mẫu cũ. Giữ giấy phép và ghi công ngoài Git. [22 đoạn](../tools/m1_data/fosd-V6.csv) đúng 13 và 12, đều lỗi 23/320 từ. Nhãn từ bản sao do nguồn nhãn chính trả HTTP 403. Không xác nhận được tách người nói. Chưa có thêm bộ thu trong xe có quyền sử dụng, đủ lệnh cạnh tranh và từ gọi trên người nói mới. Đây là giới hạn của việc học tiếp và nghiệm thu độc lập.

Tái lập ngoài Git bằng [export_mapped.py](../tools/m1_wake/export_mapped.py) với ORT 1.28.0 và VI Extended SHA `6d1cdfc4095c74ec87a656b1c808c23f5c3917f1e9ad4b9e3be5aa36044ab887`. Nhãn yêu cầu vi-opt giữ để so đầu vào. ONSET thực chạy wake.ort SHA `a6c4b82b4ce2367ad47d3a3988089cbef7a3e6c7e45d8fd53c03a9b690e98259`. Thứ tự tuần tự hóa có thể khác, dùng đúng tệp đã chốt. [Cấu hình](../tools/m1_wake/stage_memory.py) tắt prepacking và CPU arena, cho phép đọc trọng số từ ánh xạ. Cần Zig 0.14.1 trong research-memory-v7/compiler/ziglang. Dùng PowerShell 7 và [runner có khóa](../tools/m1-joiner.ps1) tại gốc repo với tên study mới.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$run = @{
    Lab=$lab; Study='v7repeat'; Resume=$true
    JoinerPath="$lab/research-r4-v6/candidate-v6.onnx"
    JoinerSha='897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216'
    TemporalSha='c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502'
}
./tools/m1-joiner.ps1 @run -Build -AlignWake -LongOnset -SlowWake -ExtendedRetry -Recovery music -Tempo music -WakeMemory pages
./tools/m1-joiner.ps1 @run -Cold onnx -Sets vkyc/unseen1
./tools/m1-joiner.ps1 @run -Block humannoise
./tools/m1-joiner.ps1 @run -Block humannoise -TraceWake
./tools/m1-joiner.ps1 @run -RemoveStudy
~~~

Lặp từng fixture trong M1-reference-r.csv và từng block trong báo cáo trước khi gỡ nếu cần đo đầy đủ. [Kiểm lệnh](../tools/m1_v7_audit.py), [kiểm luồng](../tools/m1_stream_joint.py), [so RAM](../tools/m1_v7_memory.py). Đã gỡ các APK thử sau kiểm SHA, giữ nguyên Lab gốc và R. Không cần đổi lại model trong ứng dụng.

## V6 · Chốt vòng ngày 30/12/2026

[66 lô, 4.959 lượt](M1-v6-android.csv) cùng APK trên Docker Android 13 API 33 x86_64. Mỗi lượt đúng đòi hỏi quyết định và đủ tham số. [Ghép theo ca với V5](M1-v6-audit.csv), [57 lô FILE](M1-v6-files.csv) và [9 lô PREFIX](M1-v6-prefix.csv) với R, V3 và V4c. Bản V5 đối chiếu là v5align, gồm cả bộ chặn hỏi đã bị loại. V6 không dùng bộ đó. Không gán toàn bộ thay đổi cho trọng số.

| Chỉ tiêu | V4c | V5 | V6 |
|---|---:|---:|---:|
| Đúng ngay / 1.304 | 628 | 661 | 669 |
| Được làm ngay, gốc / 736 | 414 | 438 | 441 |
| Nhiễu 10 dB / 341 | 160 | 166 | 170 |
| Nhạc 10 dB / 96 | 33 | 34 | 34 |
| Nhạc 0 dB / 96 | 21 | 23 | 24 |
| Tắt nhạc gốc / 160 | 101 | 108 | 109 |
| Tắt nhạc nhiễu / 48 | 25 | 27 | 28 |
| Mở nhạc gốc / 96 | 65 | 69 | 69 |
| Mở nhạc nhiễu / 48 | 32 | 33 | 33 |
| Lệnh có tham số thành công / 228 | 70 | 69 | 70 |
| Hỏi thừa / 1.269 | 64 | 64 | 63 |
| Hỏi trên âm tính / 3.655 | 62 | 58 | 62 |
| Hỏi khi bắt buộc / 26 | 8 | 9 | 8 |

Các nhóm giao nhau. Gốc 59,9%, nhiễu 49,9% trên lượt được làm ngay, thấp hơn 95% và 90%. Không có hành động mô phỏng sai, sai tham số, bỏ xác nhận, quá hạn hoặc đánh thức nhầm trên ma trận. Không tính câu phải hỏi là đã thực hiện. [Ngoài ma trận](M1-v6-room.csv), dừng nhạc đúng và hỏi 81/179, có 112 lượt hỏi. Trên 533 câu tắt thiết bị khác có 26 lượt hỏi. Cả 712 lượt không có hành động.

### Hai lệnh bị mất và 16 WARN

* **pairs, mở nhạc.** [Phát lại](../tools/m1_music/recovery-ort.csv) thấy lần đầu sai động từ. [Nhánh xác minh](../tools/m1_music/stage_recovery.py) giới hạn ở FILE, một đoạn tối đa hai giây, chưa có lệnh phải hỏi, không có từ phủ định hoặc đối thủ trong danh sách chặn. Hai bộ kiểm âm cùng đạt 0,8. Ba lượt ASR toàn câu không gợi ý với đệm 200, 520 và 840 ms phải trùng hoàn toàn, sau đó vẫn qua Intent VI và kiểm âm. [Sàng lọc 800 lượt PC](../tools/m1_music/recovery-screen.csv) dùng ORT. Android ONNX kiểm thêm 6 lượt, áp dụng 3 lần, đều đúng. Ngoài pairs còn hai lượt tắt ở second1 và secondnoise1. Đây là kiểm tra tính nhất quán của cùng ASR.
* **noise, điều hướng.** [Bốn cặp cùng APK](M1-v6-cold.csv), đổi thứ tự chạy giữa ONNX và ORT, không trộn kết quả. ORT hỏi vì hai lần giải mã khác từ đầu, phần sau giống nhau. ONNX xác minh đúng cả câu và tham số. Không sửa địa chỉ, không cho phép đặt lại tham số khi bất đồng. Chọn ONNX cho toàn ma trận. Tập hồi quy đã dùng chọn cấu hình, không dùng để chứng nhận khả năng tổng quát.
* **[M1.5](M1-v6-diff.csv)** có 0 BLOCK, 13 WARN so R và 12 so L. Hết 5 nhóm của V5 gồm noise (điều hướng), unseen3, secondnoise3 và noise3 (tắt), track1-10db (mở). Ba nhóm đầu có thêm lệnh đúng. Hai nhóm sau bớt hỏi nhưng không tăng lệnh đúng.
* **Còn 11 nhóm cũ** gồm pairs-noise và test2 (tắt), noise1, second1, secondnoise2, musicref, music10, track1, secondnoise1, music0 (mở), wakefinal (ứng dụng). **Thêm 2** gồm unseen1 (tắt) và second2 (mở). Lượt hỏi hợp lệ ở second2 trước đây bị nhánh chặn hỏi của V5 bác nhầm.
* [17 lượt hỏi mới trong 13 nhóm](M1-v6-prompts.csv) có 16 lượt chép đúng, 9 bất đồng, 7 bị chặn âm học và 1 ở wakefinal. [Kiểm tra ngược](../tools/m1_music/reverse-rejected.csv) trên các bất đồng còn lại không có ca đủ điều kiện. [Thử dịch pha khung kiểm âm](../tools/m1_r4/phase-rejected.csv) trên 5.951 lượt phát lại có 13/14 tín hiệu bổ sung sai lớp. Loại cả hai hướng. Không chuyển hàng loạt sang từ chối.

### Huấn luyện và giọng thật

[V6](../tools/m1_r4/v6.py) học tiếp từ V5 trên 366 bản của 35 mã, bổ sung trạng thái toàn câu với 200 ms đệm. Hạn chế chênh lệch thay đổi logit giữa hai căn chỉnh. Giữ 144 câu cạnh tranh và chọn trên 89 bản của 3 mã chưa học. [Chọn mức 0,25](../tools/m1_r4/training-v6.csv), 425 số INT8 thay đổi trong ba cột, giữ bias, decoder, encoder và tokenizer. [PC ORT](../tools/m1_r4/held-v6.csv) tắt gốc 135 → 138/160, nhiễu 34 → 35/48. Đúng cả hai căn chỉnh và có hỗ trợ âm học 107 → 108/160 và 27 → 27/48. [Dev](../tools/m1_r4/dev-v6.csv) không có lỗi vượt đồng thời hai lượt giải mã và kiểm âm. [FILE trên Android](M1-v6-causes.csv) còn 22 lỗi từ, 23 chặn âm, 4 bất đồng, 1 không đoạn và 1 tách trong 160 câu tắt. Kể cả giải quyết hết 23 lượt chặn âm cũng chỉ đạt 132/160.

**Nguồn mới.** Duc Chung Tran, [FPT Open Speech Dataset V4](https://data.mendeley.com/datasets/k9sxg2twv4/4), Copyright 2018 FPT Corporation. Trang nguồn ghi CC BY 4.0 và điều khoản FPT cho phép sử dụng thương mại, yêu cầu giữ ghi công, thông báo cấp phép và nêu sửa đổi. [Chuẩn bị mẫu](../tools/m1_data/prepare.ps1) đối chiếu 37 MP3 với SHA-256 của nguồn chính và loại trùng PCM. Giữ LICENSE-FPT.txt và ATTRIBUTION.txt ngoài Git. Không chỉnh MP3, chỉ lấy mẫu lại 16 kHz và trộn nhiễu trong RAM. [Nhãn bản sao](https://huggingface.co/datasets/doof-ferb/fpt_fosd/tree/e6ff950456eeaef7a257e79bf7f4597bb39c264c) chưa đối chiếu được với transcriptAll.txt do HTTP 403. Không có mã người nói, FOSD có thể trùng nguồn học R4. Chỉ dùng kiểm tra, không tinh chỉnh.

[37 bản, 132,228 giây](../tools/m1_data/fosd-groups.csv) gồm 5 câu có địa danh, 8 giao thông, 8 động từ liên quan âm thanh, 8 phủ định, 8 đối chứng. [Sáu cấu hình](../tools/m1_data/fosd-summary.csv) có cùng tổng, 27/37 đúng toàn câu, lỗi từ 14/410 (3,415%), thêm nhiễu trắng 10 dB còn 23/37 và 22/410 (5,366%). Không chép thành ba lệnh nhạc ngắn. Đây là lời đọc, chưa có tập lệnh xe hoặc từ gọi hoàn toàn mới có quyền và tách được người nói.

### Đánh thức và chi phí

Giữ CNN kép, ngưỡng 0,97, xác minh hai cửa sổ, khóa TTS và chống trùng. [Lọc Wiener](../tools/m1_wake/dsp-dev-rejected.csv) không cứu được lượt trượt. [Thử lại 95% tốc độ](../tools/m1_wake/stage_retry.py) chỉ trên đề xuất đã trượt có nhiễu băng rộng, giữ nguyên phần âm trước. [PC dev](../tools/m1_wake/retry-paired.csv) nhiễu 34 → 37/56, sạch 42/56, tổng yêu cầu giải mã 553 → 589, không tăng số lần nạp mô phỏng.

[Android, 30 luồng](M1-v6-stream.csv) dùng VI Extended. Giữ 33/56 gốc, nhiễu 24 → 25/56 (44,6%) với thêm 20 lượt giải mã chậm. Không báo nhầm trên 200 lượt giọng thật kiểm tra và 200 lượt phát triển, near, stress, nhạc riêng, 50 lượt TTS. Gọi xen 48/50. Piper clean2, noise2, lownoise2, lowmusic2 lần lượt 99, 100, 95, 90 trên 100. 0 báo nhầm trong 8 giờ FLEURS, 157 lần nạp ASR, không cần thử chậm ở FLEURS. CPU 871,921 giây, trung vị 3,058% một lõi. Riêng near 14,09%. PSS cao nhất trước quét 84,1 MiB, sau nhả 129,7 MiB, lúc xác minh 217,4 MiB. Chưa đạt giới hạn 180 MiB nếu tính cả giai đoạn xác minh nền.

57 lô FILE có p50 sẵn sàng 1.548 ms, nạp ASR 887 ms, lạnh p95 2.683 ms, ấm p95 566 ms. Một lượt lạnh vượt 3 giây ở noise1. Chín lô PREFIX có p95 lạnh 2.238 ms và ấm 369 ms. Đạt mục tiêu p95 trên giả lập nhưng lạnh chậm hơn V5 ORT. Đỉnh PSS lấy mẫu sau câu 211,7 MiB và sau nhả 128,9 MiB. Không đo mic, ARM64 hay thi hành lệnh thật. Chưa chọn bản cuối để chạy tải hai giờ. Không đổi runtime Sherpa hoặc chính sách giữ ASR.

## V5 · Kết quả và quyết định

[Ma trận 66 lô](M1-v5-android.csv) của APK v5align, Android 13 API 33 x86_64, một luồng, tắt CPU arena. So khớp từng ca với [FILE](M1-v5-files.csv) và [WAKE](M1-v5-prefix.csv) của R, V3 và V4c. V5 thay joiner và định dạng encoder, có thêm nhánh chặn hỏi. Đường ONSET chỉ chạy trong phép đo luồng riêng. Không gán toàn bộ thay đổi cho huấn luyện.

| Phép đo | R | V4c | V5 ORT có chặn hỏi |
|---|---:|---:|---:|
| Đúng ngay và đủ tham số / 1.304 | 535 | 628 | 661 |
| Được làm ngay, gốc / 736 | 357 | 414 | 438 |
| Được làm ngay, nhiễu 10 dB / 341 | 132 | 160 | 166 |
| Nhạc 10 dB / 96 | 28 | 33 | 34 |
| Nhạc 0 dB / 96 | 18 | 21 | 23 |
| Tắt nhạc gốc / 160 | 81 | 101 | 108 |
| Tắt nhạc nhiễu / 48 | 16 | 25 | 27 |
| Mở nhạc gốc / 96 | 63 | 65 | 69 |
| Mở nhạc nhiễu / 48 | 31 | 32 | 33 |
| Hỏi thừa / 1.269 | 66 | 64 | 64 |
| Hỏi trên âm tính / 3.655 | 50 | 62 | 58 |
| Hỏi khi bắt buộc / 26 | 6 | 8 | 9 |

Các hàng giao nhau. 0 hành động mô phỏng sai, sai tham số, bỏ xác nhận, báo nhầm hoặc hết hạn trên 4.959 lượt. So V4c thêm 35 đúng, mất 2 ở pairs (mở nhạc) và noise (điều hướng). So R thêm 127, mất 1 ở noise. Có 69/228 lệnh cần tham số thành công, giảm một so V4c. Nhóm ứng dụng giữ 11/75, điều hướng 64/139. Gốc 59,5% và nhiễu 48,7% trên các lượt cho phép làm ngay, chưa đủ 95% và 90%. Không coi đây là nghiệm thu cabin.

### 15 WARN cũ và các lỗi mới

[Chấm M1.5](M1-v5-diff.csv) đủ 215 nhóm mỗi mốc, 0 BLOCK, 16 WARN so R, 15 so L, 9 so V4c. [Kiểm toán theo nhóm](M1-v5-audit.csv) và [nguyên nhân hỏi](M1-v5-prompts.csv) giữ cả các lượt trượt.

* Hết 5 WARN so R ở off2 (tắt), unseen1 (mở), track2-0db (tắt), field-pilotnoise và field-pilotsouth (nhạc). Hết cảnh báo không luôn có nghĩa lệnh được thực hiện đúng.
* Còn 10 nhóm cũ ở pairs-noise, unseen3, secondnoise3 (tắt), noise1, second1, secondnoise2, musicref, music10, track1 (mở) và wakefinal (ứng dụng).
* Thêm 6 ở test2, noise3 (tắt), secondnoise1, music0, track1-10db (mở) và noise (điều hướng). Trong 16 nhóm có 20 lượt hỏi mới, 19 chép đúng, 11 bất đồng, 8 bị chặn âm học và 1 ở wakefinal. Không nới xác minh để giảm WARN.

[Phát lại PC](../tools/m1_music/disputes.py) trên các điểm trượt của V4c, giữ [V4c](../tools/m1_music/disputes-v4c.csv) và [V5](../tools/m1_music/disputes-v5.csv). Kiểm thêm hai lần khi thiếu từ không tìm được ca đủ điều kiện. [Nhánh thử](../tools/m1_music/stage_rival.py) chỉ chuyển hỏi thành từ chối nếu hai lần giải mã bất đồng ở câu mở/tắt hai từ, có phủ định hoặc từ cạnh tranh và cả hai điểm âm học dưới 0,2. Phép sàng lọc trên ca cũ bỏ sót lỗi mới. Android đánh dấu 4 lượt âm tính ở pairs và pairs-noise, **2 lượt hợp lệ ở second2 và track2-10db cũng bị chặn**. Bộ kiểm toán trả mã lỗi dù M1.5 không có BLOCK. Loại nhánh này, không dùng mức giảm 62 xuống 58 để biện minh cho thay đổi.

**Đã kiểm chứng hoàn tác.** [APK v5plain bỏ duy nhất nhánh chặn hỏi](M1-v5-rollback.csv) khôi phục đúng 2 lượt hỏi hợp lệ và 4 lượt hỏi âm tính trên 452 lượt. Không có thay đổi quyết định khác. [Năm lô phát lại](M1-v5-plain.csv) có 4 WARN so R, gồm second2 và track2-10db. Không ghép 5 lô này vào ma trận 66 lô vì khác APK. [179 lượt dừng nhạc bổ sung](M1-v5-room.csv) có 81 lượt chép đúng và hỏi, giảm một so V4c, không tự thực hiện. Cả hai package nghiên cứu đã gỡ sau khi xác minh băm, package ứng dụng vẫn còn.

### Huấn luyện và giới hạn

[V5](../tools/m1_r4/v5.py) tiếp tục từ V4c với 366 bản của 35 mã, 89 bản validation của 3 mã khác, 144 câu tổng hợp cạnh tranh. Giữ nguyên 176 mã loại trừ. Hồi quy ridge 128 trên trạng thái phát âm, chọn mức 1,5 từ 0, 0,5, 1, 1,5 theo mất mát validation và kiểm tổn thất trên tập học. 128 lượt làm tròn, seed 9001. Thay 1.155 phần tử INT8 trong ba cột MỞ, NHẠC, TẮT. Giữ bias và phần còn lại. [Mất mát validation](../tools/m1_r4/training-v5.csv) từ 0,689376 xuống 0,647236 trước và 0,648263 sau làm tròn. Đã tái tạo đúng SHA.

[PC cùng ONNX Extended](../tools/m1_r4/comparison-v5.csv), beam 16, không dùng Intent VI. Tắt gốc 125 → 133/160, nhiễu 32 → 33/48. Mở gốc 84 → 87/96, nhiễu 40 → 42/48. Không chép nhầm thành lệnh nhạc trên 704 lượt thiết bị. Trên 544 âm tính Piper, số chép sai thành nhạc giảm 59 → 57, không có lỗi mở/tắt vượt kiểm âm. [Android](M1-v5-causes.csv) vẫn còn 25 lỗi từ, 22 lượt chặn âm, 3 bất đồng, 1 không phát hiện tiếng và 1 tách đoạn trong 160 câu tắt gốc. Dù giải quyết hết 22 lượt bị chặn cũng chỉ đạt 130/160. Cần bộ học riêng có quyền sử dụng về lệnh ngắn, phủ định, hội thoại trong xe và tham số, cùng bộ nghiệm thu chưa dùng để phân tích.

### Thử kiểm âm từ encoder

[Bộ phân loại thử](../tools/m1_r4/encoder_guard.py) dùng encoder R4 INT8 gốc trên PC. Chỉ dùng trạng thái decoder ban đầu, không dùng tiền tố đáp án. Ghép trung bình hai nửa, cực đại, cực tiểu và độ lệch chuẩn theo thời gian thành 2.560 đặc trưng. Học softmax ba lớp 160 bước, hệ số học 0,01 và L2 0,05 trên 62 mở, 55 tắt và 393 khác, gồm 144 câu tổng hợp. Không học từ SmartRoom. Tệp research-r4-v5/encoder-guard.f32 có SHA-256 `9fe67306bae9d7b8334b0aeffc0463d859b832856cedae28510335585fc367e2`. Dùng lại cache đã kiểm băm khi học, tính trực tiếp từ WAV khi kiểm tra.

| Điểm đúng lớp từ 0,8 | Bộ âm học đang dùng | Thử từ encoder |
|---|---:|---:|
| [Tắt gốc / 160](../tools/m1_r4/encoder-held.csv) | 129 | 156 |
| Tắt nhiễu / 48 | 37 | 48 |
| Mở gốc / 96 | 76 | 93 |
| Mở nhiễu / 48 | 36 | 47 |
| [Mở và tắt có nhạc 10 dB / 96](../tools/m1_r4/encoder-risk.csv) | 39 | 95 |
| Mở và tắt có nhạc 0 dB / 96 | 29 | 91 |

**Không thay bộ kiểm âm.** [Piper](../tools/m1_r4/encoder-dev.csv) có 54/544 điểm sai lớp trên câu âm tính và 0/40 hỗ trợ đúng các lệnh mở/tắt của pairs và pairs-noise. SmartRoom còn 2/533 tín hiệu sai trên thiết bị và 0/179 trên câu dừng cần hỏi. Ở nhánh bổ sung chặt hơn, bộ cũ từ 0,2 đến dưới 0,8 và điểm mới từ 0,995 chỉ cho thêm 2 tín hiệu đúng ở mở gốc, không thêm tín hiệu đúng tắt hoặc nhạc nền. Đây là điểm kiểm âm trước quyết định, không phải hành động. Mạng dùng chung encoder với họ ASR, chưa có bằng chứng độc lập để cấp quyền thực thi. Không cài thêm encoder trong Android. Chưa có số đo chi phí lấy tensor trung gian trong Sherpa trên box.

### Độ trễ lạnh

[20 cặp cùng APK](M1-v5-cold.csv) gồm 1.736 lượt mỗi bên, đổi thứ tự ONNX và ORT sau mỗi lô, kiểm SHA-256 trước khi nạp. ORT nhanh hơn 20/20 lần, tiết kiệm trung vị 325 ms theo cặp. P50 lạnh 2.288 → 1.948 ms, p95 2.998 → 2.378 ms. Cả hai đúng 300, không mất đúng giữa hai định dạng, nhưng có 20 lượt khác số lỗi từ và một lượt khác quyết định hỏi ở secondnoise3. Không coi hai định dạng tương đương. Chỉ dùng lượt ORT đầu mỗi lô để ghép ma trận, không nhân đôi mẫu.

| V5 ORT | Sẵn sàng p50 | ASR p50 | Lạnh p95 | Ấm p95 | PSS sau câu tối đa | Sau nhả tối đa |
|---|---:|---:|---:|---:|---:|---:|
| FILE, 57 lô | 1.217 ms | 624 ms | 2.373 ms | 571 ms | 204,9 MiB | 122,2 MiB |
| PREFIX, 9 lô | 1.285 ms | 624 ms | 1.823 ms | 397 ms | 201,3 MiB | 115,1 MiB |

Đạt ngưỡng lạnh 3 giây và ấm 1,5 giây trong phép đo này. Dùng cách tính ở mục V4c. CPU xử lý FILE 1.242,5 giây, PREFIX 56,7 giây. Khác thời điểm và tải máy, chỉ dùng 20 cặp ở trên để so định dạng. Không suy ra thời gian khởi động máy, mic hay hiệu năng ARM64.

### Đánh thức liên tục

Giữ nguyên hai CNN và ngưỡng 0,97. Cho hai mạng đồng thuận trên cùng một cặp cửa sổ kề nhau trong bốn vị trí quanh đỉnh. Bỏ xác minh trùng sau khi đã nhận một lượt trong 2 giây. [PC cũ](../tools/m1_wake/baseline-dev-first.csv) và [sau đổi vị trí](../tools/m1_wake/aligned-dev-first.csv) cùng có một báo nhầm ONSET ở humandevother. [Dùng 1,5 giây âm trước thay vì 800 ms khi xác minh ONSET lần hai](../tools/m1_wake/lead-dev.csv) đạt 0/200, giữ 42/56 và 34/56 trên dev, so với 39 và 31 trước thay đổi. Đây là hồi quy trên tập phát triển.

[Android dùng VI Extended](M1-v5-stream.csv), tách khỏi encoder ORT của lệnh. Kiểm tra VN-SLU đạt 33/56 khi yên và 24/56 khi nhiễu, so với 30 và 25 trước đó. Bỏ 13 và 14 kiểm tra trùng. Không báo nhầm trên 200 lượt âm tính kiểm tra và 200 lượt phát triển, near, stress, nhạc riêng và 50 lượt TTS. Gọi xen 48/50. Piper clean2, noise2, lownoise2, lowmusic2 lần lượt 99, 100, 92, 90 trên 100. Giữ nghiên cứu vì giảm một lượt nhiễu và còn xa 95% và 90%.

0 báo nhầm trên 16 lô FLEURS đủ 28.800 giây. CPU 903,287 giây, trung vị 3,17% một lõi. Nạp 157 lần so với 154, CNN gọi ASR 15 lần trên FLEURS. PSS cao nhất trước quét 81,9 MiB, sau nhả 129,1 MiB, lúc xác minh 215,0 MiB trên 30 lô. Vẫn vượt 180 MiB trong pha xác minh nền. Chưa chọn ứng viên cuối để chạy tải hai giờ. Không dùng kết quả tải của phiên cũ làm kết quả V5.

## V4c · Đối chứng Android

[66 lô cùng APK](M1-joint-android.csv), một luồng, tắt CPU arena, API 33 x86_64, firmware TE1A.240213.009. [Đối chiếu 57 lô FILE](M1-joint-files.csv) và [9 lô WAKE](M1-joint-prefix.csv) theo cùng ca, SHA đầu vào, nhãn và nền tảng. Không tính việc hỏi là lệnh đã thực hiện.

| Phép đo | R | V3 | V4c + đồng thuận |
|---|---:|---:|---:|
| Quyết định đúng ngay và đủ tham số / 1.304 | 535 | 609 | 628 |
| Được phép làm ngay, bản gốc / 736 | 357 | 399 | 414 |
| Được phép làm ngay, nhiễu 10 dB / 341 | 132 | 157 | 160 |
| Nhạc 10 dB / 96 | 28 | 33 | 33 |
| Nhạc 0 dB / 96 | 18 | 20 | 21 |
| Tắt gốc / 160 | 81 | 95 | 101 |
| Tắt nhiễu / 48 | 16 | 23 | 25 |
| Mở gốc / 96 | 63 | 65 | 65 |
| Mở nhiễu / 48 | 31 | 32 | 32 |
| Hỏi thừa / 1.269 | 66 | 63 | 64 |
| Hỏi trên câu âm tính / 3.655 | 50 | 60 | 62 |
| Hỏi khi bắt buộc / 26 | 6 | 8 | 8 |
| [Dừng nhạc, chép đúng và hỏi](M1-joint-room.csv) / 179 ngoài ma trận | 76 | 81 | 82 |

Các hàng theo điều kiện và theo lệnh có giao nhau. Bản gốc trộn nhiều nguồn, không phải phép đo yên trong cabin. V4c đạt 414/736 (56,3%) và 160/341 (46,9%) so với mục tiêu 95% và 90%. 0 sai hành động, sai tham số, vượt xác nhận, đánh thức nhầm hoặc hết hạn trên 4.959 lượt. Có 70/228 lượt có tham số thành công, bằng V3. Số còn lại không được tự thực hiện. 96/144 từ gọi trong bài tệp rời, bằng V3. Chưa chứng minh lợi ích của CNN trên đường này. Không có hành động trên 179 lượt dừng bổ sung.

[Phân tích lỗi](M1-joint-causes.csv) cho thấy trong 160 lệnh tắt gốc còn 37 lỗi từ, 18 ca bị chặn âm học, 2 bất đồng, 1 không có đoạn và 1 tách đoạn. 19 lượt tăng so V3 gồm 12 tắt, 4 mở và 3 lệnh nhạc khác. Ứng dụng vẫn 11/75, điều hướng 65/139. Muốn đạt 95% tắt gốc cần 152/160, kể cả cứu hết 18 ca chặn âm cũng chỉ có 119. Không nới bộ lọc để bù lỗi ASR.

### M1.5

[Đủ 215 nhóm cho mỗi đối chứng](M1-joint-diff.csv). So R thêm 93 đúng, mất 0, 0 BLOCK, 15 WARN. So L có 0 BLOCK và 14 WARN. So V3 có 10 WARN. Không cộng số nhóm giữa các đối chứng. [Chuyển trạng thái hỏi](M1-joint-prompts.csv) có 16 lượt hỏi mới trong 15 nhóm WARN so R, 14 lượt chép đúng.

| Nhóm của V4c so R | Xử lý |
|---|---|
| Tắt ở pairs-noise, off2, unseen3, secondnoise3, track2-0db. Mở ở noise1, unseen1, music10. Nhạc ở field-pilotnoise và field-pilotsouth | Mười lượt bất đồng, trong đó field-pilotsouth sai chữ. Giữ hỏi khi thiếu đồng thuận. |
| Mở ở second1, musicref, track1 | Ba lượt bị phủ quyết âm học. Bộ lọc thay thế trượt kiểm tra, giữ phủ quyết. |
| Mở ở secondnoise2 | Một bất đồng và một phủ quyết. Có thêm một đúng so với V3 nhưng hai cảnh báo hỏi cùng nhóm. |
| Ứng dụng ở wakefinal | Sai chữ, giữ yêu cầu làm rõ. |

V3 đã hết cảnh báo so R ở test1–3 (tắt), musicref (tắt), music0 (mở), playback và field-pilot (nhạc) khi chuyển sang V4c. Còn 7 nhóm cũ và phát sinh 8 nhóm khác. Tất cả 15 nhóm còn mở, chưa giải quyết bằng dữ liệu huấn luyện độc lập. Không xem việc 0 BLOCK là đủ để bật mặc định.

### Chi phí

| 57 lô FILE trên Docker | R | V3 | V4c |
|---|---:|---:|---:|
| Sẵn sàng toàn chuỗi p50, ms | 1.503 | 1.673 | 1.569 |
| Lạnh p95, ms | 5.987 | 3.200 | 5.973 |
| Ấm p95, ms | 762 | 690 | 717 |
| PSS cao nhất sau câu, MiB | 215,3 | 218,1 | 208,7 |
| PSS cao nhất sau nhả, MiB | 134,9 | 131,0 | 127,6 |
| CPU xử lý gộp, giây | 1.383,3 | 1.368,3 | 1.397,0 |

Lạnh là thời gian sẵn sàng cộng xử lý câu đầu mỗi lô, ấm trên 4.386 lượt có giải mã sau câu đầu. V4c nạp riêng ASR trung vị 897 ms. Lô musicref mất 6.630 ms để sẵn sàng, trong đó kiểm tệp 2.988 ms, nạp ASR 3.482 ms. Máy chủ chỉ còn 484.912 KiB RAM trống lúc lấy mẫu. Không quy chênh lệch các đợt cho trọng số. Chín lô PREFIX có trung vị sẵn sàng 2.073 ms, ấm p95 1.257 ms trên 246 lượt, lạnh p95 5.700 ms. Ấm đạt 1,5 giây, lạnh trượt 3 giây. PSS lấy mẫu đạt 150 MiB sau nhả và 300 MiB trong phiên, chưa biết đỉnh giữa các mẫu. Không dùng bài tải hai giờ của P cho bản này. Chưa chọn ứng viên cuối, đường FILE không thay runtime hay cơ chế cấp phát. Luồng wake có vòng đệm mới và phải đo riêng.

## Kiểm chứng đối chứng

Đã tạo lại V3 từ V2 trên lưới INT8 gốc, khớp SHA-256, 759 trọng số và 3 bias thay đổi so với R. Xuất lại CNN đầu tiên từ NPZ khớp từng byte, sai lệch ONNX tối đa 0,00000278 trên 31.936 cửa sổ, không thay đổi quyết định ở 0,97. Đã chạy lại [bộ so M1.5](../tools/m1_gate.py) trên báo cáo riêng, khớp cả 430 dòng [V3 so với L và R](M1-r4-v3-diff.csv). Không trộn APK để cấp kết quả M1.5.

| Docker Android 13 API 33 x86_64, 66 lô | R | V3 |
|---|---:|---:|
| Đúng ngay và đủ tham số / 1.304 | 535 | 609 |
| Tắt nhạc gốc / 160 | 81 | 95 |
| Tắt nhạc nhiễu 10 dB / 48 | 16 | 23 |
| Mở nhạc gốc / 96 | 63 | 65 |
| Mở nhạc nhiễu 10 dB / 48 | 31 | 32 |
| Hỏi thừa / 1.269 | 66 | 63 |
| Hỏi trên âm tính / 3.655 | 50 | 60 |
| Hỏi đúng lúc cần xác nhận / 26 | 6 | 8 |
| Sai hành động, sai tham số, bỏ xác nhận, báo nhầm / 4.959 | 0 | 0 |
| Lô bổ sung dừng nhạc, chép đúng và hỏi / 179 | 76 | 81 |

Các bản nhiễu dùng lại người của bản gốc. Chưa đạt 95% khi yên và 90% khi nhiễu. Xem [nguyên nhân R](../tools/m1_r4/causes-r.csv) và [V3](../tools/m1_r4/causes-v3.csv). Trong 160 lệnh tắt gốc V3 có 42 lỗi từ, 18 lượt bị kiểm âm chặn, 3 bất đồng, 1 không có đoạn và 1 bị tách. Trong 75 lượt ứng dụng có 52 lỗi từ, điều hướng có 56/139, nhóm nhạc ngoài mở/tắt có 45/96. Phân loại theo dấu hiệu quan sát đầu tiên trong [mã chấm](../tools/m1_r4/causes.py). Không suy ra khả năng nghe số nhà, tên bài hát hoặc vùng miền mới.

## Cảnh báo và các lần trượt

V3 thêm 74 đúng, mất 0, có 0 BLOCK, 14 WARN so R, 12 WARN so L. [Bảng thay đổi](../tools/m1_music/prompts-v3.csv) giữ từng nhóm và cả thay đổi hỏi trên âm tính. Trong 14 nhóm có 15 lần từ chối chuyển sang hỏi và 1 lần hỏi chuyển thành đúng.

| Nhóm WARN so với R | Dấu hiệu và quyết định |
|---|---|
| test1, test2, test3, track2-0db, pairs-noise (tắt), playback và field-pilot (nhạc) | 7 lượt bất đồng giữa các lần giải mã. Giữ xác minh toàn câu. |
| second1, secondnoise2, musicref, music0, track1 (mở) | 5 lượt bộ lọc âm thanh phủ quyết. Giữ ngưỡng 0,8. |
| musicref (tắt) | Thêm một bất đồng và một phủ quyết, bớt một câu hỏi nhờ làm đúng. |
| wakefinal (ứng dụng) | Chép sai chữ. Không tự suy tên ứng dụng. |

Cả 14 nhóm còn mở. Không chuyển hàng loạt câu hỏi thành từ chối. V1 thiên về lệnh nhạc, V2 có [hai hành động sai](M1-r4-v2-diff.csv) ở challenge-noise 27 và 49. Bản Q báo nhầm trên tệp rời, CNN đầu từng báo nhầm 5 lần ở dev, [lịch sử 800 ms](M1-wake-short-rejected.csv) báo nhầm một lần. Giữ [biên bản các lần trước](M1-human-study.md).

## Kiểm âm

[Thử nghiệm mới](../tools/m1_music/safety.py) học 619 bản VKYC của 35 mã ở 5 điều kiện, kiểm tra phát triển 149 bản của 3 mã. Ba mã này từng xuất hiện trong tập học bộ lọc R. Kiểm tra riêng 1.361 bản của 47 mã ngoài cả hai tập học, gồm 178 bản đóng cửa bổ sung. Dùng bản gốc, nhạc 10 và 0 dB, vọng và tiếng nói lọc dải mô phỏng radio. Không coi đây là thu radio hoặc cabin thật.

[Loại guard](../tools/m1_music/safety-screen.csv). Tín hiệu sai trên 5.545 lượt thiết bị giảm 513 xuống 138 nhưng hỗ trợ đúng nhạc giảm 721 xuống 601/1.260. Trên Piper, tín hiệu sai gần âm tăng 17 lên 39/60, phủ định giảm 14 xuống 2/60, hội thoại giảm 18 xuống 13/60. Nhánh bổ sung cần bộ R còn lại đạt 0,8 và guard đạt 0,995 thêm 14 tín hiệu đúng nhưng có 3 tín hiệu sai thiết bị và 1 sai gần âm. Đây là điểm âm học. Không dùng để cộng vào số hành động.

## ASR sau V3

Chỉ đổi joiner. Giữ R4 Extended, decoder, tokenizer, các bias và cột MỞ của V3. Dùng lại lattice đã chia người, 366 bản của 35 mã, validation 89 bản của 3 mã, 144 phản ví dụ Piper khi huấn luyện. Loại 176 mã của R. Không loại câu vì ngắn dưới một giây. Không dùng lô kiểm tra để chọn trọng số.

* [V4a](../tools/m1_r4/training-v4a.csv) chiếu gradient khỏi 16 hướng phản ứng mạnh trên tín hiệu cạnh tranh. Làm tròn gần nhất chỉ thay 6 số INT8 ở cấu hình chọn, mất mát validation 0,72239 so với 0,72272 của V3.
* [V4b](../tools/m1_r4/training-v4b.csv) chọn sai số nhỏ nhất trên mẫu cạnh tranh trong 128 lần làm tròn ngẫu nhiên, seed 5901. Đổi 506 số INT8. Mất mát 0,67709 trước và 0,67822 sau làm tròn. Không chọn do chép sai thành lệnh nhạc 66/544 thay vì 59 ở V3.
* [V4c](../tools/m1_r4/training-v4c.csv) giữ cột TẮT của V4b, học lại cột NHẠC từ V3 với hồi quy ridge hệ số 128 trên 450 trạng thái. Đổi 627 số INT8 so V3. Mất mát 0,68820 trước và 0,68938 sau làm tròn. Đây là tác động lượng tử hóa phần cập nhật trên lattice cố định. Chưa có cặp FP32 gốc để đo tổn thất do lượng tử hóa toàn bộ encoder. Chưa có cơ sở thay decoder hoặc huấn luyện encoder trên hai lệnh nhạc.

Trên [544 âm tính tổng hợp](../tools/m1_r4/comparison-dev.csv), chép đúng toàn câu R/V3/V4b/V4c lần lượt 146/180/183/187. Số chép sai thành lệnh nhạc 35/59/66/59. Không có lượt sai mở/tắt đạt điểm kiểm âm 0,8. V4c giảm một lỗi ở pairs-noise và tăng một ở negative-noise so V3. Các tổng bằng nhau không đảm bảo giữ đúng từng ca.

| [PC, beam 16, một luồng](../tools/m1_r4/comparison-held.csv) | R | V3 | V4c |
|---|---:|---:|---:|
| Tắt gốc / 160 | 97 / 83 | 115 / 96 | 125 / 105 |
| Tắt nhiễu / 48 | 21 / 17 | 30 / 24 | 32 / 26 |
| Mở gốc / 96 | 78 / 63 | 83 / 65 | 84 / 66 |
| Mở nhiễu / 48 | 37 / 31 | 39 / 33 | 40 / 33 |

Mỗi ô ghi chép đúng rồi đến chép đúng kèm hỗ trợ âm học. 0/512 câu thiết bị gốc và 0/192 bản nhiễu bị chép thành lệnh nhạc ở cả ba bản. Chưa qua VAD, giải mã lại và Intent VI ở phép đo PC.

## Từ gọi và cách ghép

[W2](../tools/m1_wake/adapt.py) tiếp tục học từ CNN đầu W1 trên 156 WAV VN-SLU train lô 1–2. 2.488 biến thể thay tốc độ, dịch mốc, thêm vọng hoặc nhạc, Adam 4 epoch, tốc độ học 0,00008. Lô 3–4 chỉ kiểm tra. ONNX nhận công suất mel 64 × 24. Trên 7.984 cửa sổ humandev, [Kotlin/JVM](../tools/m1_wake/HybridWake.kt) dùng cùng trọng số float32 cho 257 điểm qua ngưỡng 0,97 như ONNX Runtime, lệch tối đa 0,000001614. Android đọc F32 trực tiếp, không có thêm runtime ONNX Java.

**Loại R + W2.** [Phát lại Android](M1-joint-w2-rejected.csv) cùng APK chứa V3. Luồng dùng VI Extended để xác minh, chưa gọi joiner R4 trong phép đo này. Humandev tăng 21 lên 43/56. Kiểm tra gốc 24 lên 33/56, nhiễu 19 lên 26/56, nhưng humanothernoise có 1 báo nhầm từ CNN trên 100 câu, humanother có 0/100. Không tiếp tục ma trận với cấu hình này.

[Nhánh đồng thuận](../tools/m1_wake/consensus.py) giữ đỉnh và thời gian khóa của W1, chỉ chạy W2 khi W1 đạt ngưỡng. Hai mạng phải cùng đạt 0,97 ở hai điểm liền nhau. W2 học tiếp từ W1 nên sai số có thể tương quan. Giữ R song song, không cộng điểm hai đường. [Luồng liên tục](../tools/m1_wake/stage_hybrid.py) khóa TTS thêm 250 ms, đợi 1,75 giây âm sau mốc, kiểm 1,5 giây trước và hai lượt ASR không gợi ý, chống lặp chung theo mốc 2 giây. Thời gian đợi âm hậu khác thời gian tính toán. Self là gọi xen giữa các lượt phát, chưa kiểm thoại đè trên loa thật. Lịch nghỉ dương và âm VN-SLU khác nhau. Đã quan sát lỗi trên lô 3–4 nên mọi lần đối chiếu sau chỉ là hồi quy.

[Đường tệp rời](../tools/stage_joint.py) dùng CNN khi cả DTW và PREFIX không đề xuất. Giữ nguyên VAD, đối chiếu toàn câu và phần sau từ gọi, Intent VI và kiểm tham số. Không đệm đuôi cho CNN. Câu quá ngắn để đủ cửa sổ vẫn chạy qua R. Giữ tách biệt với phép đo luồng liên tục.

### Kết quả phát lại liên tục

[Android](M1-joint-stream.csv) và [PC](M1-joint-pc.csv) dùng 28 ZIP trùng SHA-256. Mỗi lượt chạy đồng thời R và nhánh đồng thuận trong cùng bộ dò. R đối chứng là Android. PC dùng Kotlin JVM, Silero và Sherpa qua Python, không dùng số đo thời gian PC thay cho Android.

| Luồng | R | Đồng thuận PC | Đồng thuận Android |
|---|---:|---:|---:|
| VN-SLU gốc / 56 | 24 | 29 | 30 |
| VN-SLU nhiễu / 56 | 19 | 25 | 25 |
| Báo nhầm VN-SLU / 200 | 0 | 0 | 0 |
| Piper clean2 / 100 | 99 | 99 | 99 |
| noise2 / 100 | 99 | 100 | 100 |
| lownoise2 / 100 | 89 | 92 | 92 |
| lowmusic2 / 100 | 89 | 90 | 90 |
| Gọi xen TTS / 50 | 48 | 49 | 48 |
| Báo do TTS / 50 | 0 | 0 | 0 |
| Báo nhầm FLEURS / 28.800 giây | 0 | 0 | 0 |
| Báo nhầm near, stress, nhạc riêng | 0 | 0 | 0 |

Hai bài near và stress mỗi bài 160 lượt, nhạc riêng 400 giây. Không cộng hai lượt dùng lại đoạn âm thanh thành người mới. CNN không gọi ASR ở clean2 và self trên Android. Nhánh R duy trì độ nhạy trên các luồng này. Chênh một lượt giữa PC và Android ở human và self chưa được quy nguyên nhân. Tệp rời giọng tổng hợp vùng Bắc, Trung và Nam đều 0/16, giữ nguyên các ca trượt trong ma trận.

Trên Android, 16 lô FLEURS có 0 báo nhầm, 154 lượt nạp ASR so 143 của R, nhánh CNN yêu cầu 11 lần xác minh đầu. Tổng CPU 972,928 giây, trung vị theo lô 3,17% một lõi tính trên thời lượng âm thanh, đạt 8% trong phép phát lại. Riêng near 14,91% và stress 9,74%. Nạp ASR chậm nhất trên FLEURS 4.320 ms. PSS cao nhất trước quét 81,0 MiB, sau nhả 127,4 MiB và khi xác minh 219,5 MiB trên 28 lô. Vượt 180 MiB nếu tính cả lúc nạp ASR để xác minh trong nền. Không kết luận đạt toàn bộ ngân sách nghe nền. Chưa đo thời gian thực của dịch vụ hoặc độ trễ từ mic đến hành động.

Đã tái lập V4c, W2 và tệp đồng thuận khớp SHA. Đã gỡ cả hai package nghiên cứu sau kiểm tra băm, xác nhận package ứng dụng vẫn còn. 11 kiểm thử qua trong test_m1_joint.py, test_safety_reports.py, check_math.py và test_temporal.py. [Kiểm tra bảng tổng hợp](../tools/test_m1_joint.py) giữ cả lần báo nhầm W2.

## Quyền và giới hạn dữ liệu

* [Cabin R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/blob/b4b52eb920c25612b190740fb9eb1a812f32df79/README.md), [VI](https://huggingface.co/zzasdf/viet_iter3_pseudo_label) và [Sherpa 1.13.8](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/LICENSE) ghi Apache-2.0. Đối chiếu nguồn huấn luyện, nghĩa vụ ghi công và thông báo thay đổi trước khi đóng gói. Xem [danh mục gốc](M1-integration.md#tài-sản-và-quyền-sử-dụng).
* [VKYC](https://github.com/nmnhut/vkyc-data/tree/79fecf4d6b988cd09b2fc64132664eb722ce255c) ghi MPL-2.0. [FLEURS](https://huggingface.co/datasets/google/fleurs) và [nguồn giọng Piper VAIS1000](https://huggingface.co/rhasspy/piper-voices/blob/main/vi/vi_VN/vais1000/medium/MODEL_CARD) ghi CC BY 4.0. Không suy ra sự đồng ý sử dụng giọng thương mại của từng cá nhân.
* [VN-SLU](https://github.com/tuyen-tran1/VN-SLU) chưa xác minh quyền phát hành và không có đủ định danh để bảo đảm tách người. SmartRoom chỉ kiểm tra. Không đưa [ViMD](https://huggingface.co/datasets/nguyendv02/ViMD_Dataset/blob/main/README.md) có điều kiện NC-ND vào huấn luyện sản phẩm. Thiếu bộ cabin có đồng ý theo người, vùng miền, tên riêng, địa chỉ, phủ định, hội thoại, phát thanh và TTS thực. Chưa duyệt phát hành bất kỳ trọng số mới nào.

## Tái lập V6

Môi trường giống V5. Đã xuất lại joiner cùng SHA-256 và cùng bảng mất mát. APK v6retry có băm `d700a7e0f4261a3abae6c3b878c3baea58dc6980c106bbe25870e40103c32a35`. Chỉ dùng runner trên snapshot riêng, không lấy bản cài hoặc model của M2–M4. Cần giữ cả hai encoder để chạy bốn cặp. Dùng lại tệp CNN của V4c, không huấn luyện lại hai mạng. Dữ liệu, nhãn, trọng số và kết quả riêng ở ngoài repo.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$py = "$lab/venv/Scripts/python.exe"
$env:PYTHONPATH = "$lab/research-r4/deps"
$sha = '897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216'
& $py tools/m1_r4/v6.py $lab
& $py tools/m1_r4/screen_v6.py $lab $sha
& $py tools/m1_r4/screen_v6.py $lab $sha --held
& $py tools/m1_music/recovery_screen.py $lab v6 vkyc-dev scenario pairs noise pairs-noise negative negative-noise challenge challenge-noise
& $py tools/m1_wake/retry_pc.py $lab humandevnoise humandevothernoise humandevother humandev stress near self
./tools/m1_data/prepare.ps1 $lab
foreach ($variant in 'R','V4c','V5','V6','V5-ort','V6-ort') {
    $path = "$lab/research-data-v6/$variant.csv"
    if (!(Test-Path $path)) { & $py tools/m1_data/fosd.py $lab $variant > $path }
}
& $py tools/m1_data/report.py $lab
~~~

Khi tạo snapshot mới, dùng mã Study riêng. Khi xem lại báo cáo v6retry, bỏ qua bước build, trích xuất và cài đặt. Các lệnh PC chạy riêng trước Docker. Khi có phiên ứng dụng đang đo, dừng giữa các lô và dùng Resume sau đó.

~~~powershell
$p = @{Lab=$lab; Study='v6retry'; Resume=$true; JoinerSha=$sha
       JoinerPath="$lab/research-r4-v6/candidate-v6.onnx"
       TemporalSha='c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502'}
$run = "$lab/research-joint/$($p.Study)"
$bg = "$run/cold-onnx-BACKGROUND"
$pf = "$run/cold-onnx-PREFIX"
./tools/m1-joiner.ps1 @p -Build -AlignWake -LongOnset -SlowWake -Recovery music -Cold paired
./tools/m1-joiner.ps1 @p -Cold paired -Sets noise,pairs
./tools/m1-joiner.ps1 @p -Cold paired -Sets pairs-noise,challenge-noise
& $py tools/m1_cold.py "$run/cold-paired-BACKGROUND" --extract $bg --model vi-r4-opt
if ($LASTEXITCODE) { throw 'Cold pairs failed' }
$warn = (Import-Csv emulator/M1-v5-diff.csv | Where-Object { $_.reference -eq 'R' -and $_.status -eq 'WARN' }).fixture
foreach ($key in (($warn + (Import-Csv emulator/M1-reference-r.csv).fixture) | Select-Object -Unique)) {
    $fixture = $key -replace '^(vkyc|field|real-stop)-','$1/'
    ./tools/m1-joiner.ps1 @p -Cold onnx -Sets $fixture
}
foreach ($block in (Import-Csv emulator/M1-v6-stream.csv).block) {
    ./tools/m1-joiner.ps1 @p -Block $block
}
foreach ($name in 'pause1','pause2','rivals1','rivals2','rivals3','rivals4','rivals5','rivals6') {
    ./tools/m1-joiner.ps1 @p -Cold onnx -Sets "room/$name"
}
./tools/m1-joiner.ps1 @p -RemoveStudy
& $py tools/m1_gate.py $bg $pf
& $py tools/m1_pilot.py $lab $bg --v4c
& $py tools/m1_pilot.py $lab $pf --v4c
& $py tools/m1_v6_audit.py $lab $bg $pf
& $py tools/m1_stream_joint.py $lab $run
& $py tools/room_samples.py report "$run/cold-onnx-room"
~~~

Đã gỡ đúng package thử theo băm và xác nhận com.signapse.drive.lab vẫn còn. Muốn quay lại mốc trước ở Lab thì dùng snapshot riêng đã ghim. Để hoàn tác về R trong trường hợp tích hợp sau này, bỏ cả hai cờ thử nhạc và đánh thức, khôi phục joiner và pin gốc rồi chấm lại theo mục V4c. Không dùng cờ RivalVeto của V5.

## Tái lập V5

Môi trường PC và Docker ở phần V4c bên dưới. Lưu đầu ra và trọng số ngoài Git. Các tệp đã ghim gồm joiner V5 `3bb3392f076a1f4a0b24339d84bf999d672d68cd1acbaa2cefd93e1bdbc950f2`, encoder r4.ort `ab7bad9ce952024afdbf3de89ad72f66a9e52a8a4d979ec001bc1e4e2a051d81`, bộ CNN đồng thuận V4c giữ nguyên. [Công cụ xuất encoder](../tools/optimize_vi.py) dùng ORT 1.28.0 ở mức Extended, đã có sẵn tệp khớp nên không tạo lại. APK v5align `f5005cc80f18767a9f87e94cad39664a898b42506fbbe05637b48b448f466cee`, v5plain `9a362e40844ee93beeb171fe7e05bf5b9c0307d69d430c790e582d467adba169`.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$py = "$lab/venv/Scripts/python.exe"
$env:PYTHONPATH = "$lab/research-r4/deps"
& $py tools/m1_r4/v5.py $lab
& $py tools/m1_r4/screen_v5.py $lab
& $py tools/m1_r4/screen_v5.py $lab --held
& $py tools/m1_r4/compare_v5.py
& $py tools/m1_music/disputes.py $lab
& $py tools/m1_music/disputes.py $lab --v5
& $py tools/m1_wake/aligned_pc.py $lab --mode lead --blocks humandevother humandevothernoise humandev humandevnoise
& $py tools/m1_r4/encoder_guard.py $lab
& $py tools/m1_r4/encoder_guard.py $lab --held
& $py tools/m1_r4/encoder_guard.py $lab --risk
~~~

Tái lập Android chỉ trong study mới. Các lệnh dưới mô tả cả nhánh đã loại để kiểm toán. Dùng một lô mỗi lượt, ưu tiên phiên ứng dụng. Bước trích xuất chỉ chép báo cáo đã kiểm băm của lượt ORT đầu tiên vào thư mục mới. Các lần chạy tiếp kiểm lại SHA trước khi bỏ qua lô đã có. Nếu dùng lại snapshot thì cài lại theo băm bằng -ReinstallApkSha và không tạo lại thư mục kết quả.

~~~powershell
$env:JAVA_TOOL_OPTIONS = '-XX:ActiveProcessorCount=2'
$p = @{Lab=$lab; Study='v5align'; Resume=$true
       JoinerSha='3bb3392f076a1f4a0b24339d84bf999d672d68cd1acbaa2cefd93e1bdbc950f2'
       JoinerPath="$lab/research-r4-v5/candidate-v5.onnx"
       TemporalSha='c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502'}
$run = "$lab/research-joint/$($p.Study)"
$bg = "$run/cold-ort-BACKGROUND"
$pf = "$run/cold-ort-PREFIX"
./tools/m1-joiner.ps1 @p -Build -Cold paired -AlignWake -LongOnset -RivalVeto
$tests = (Import-Csv emulator/M1-v5-cold.csv).fixture -replace '^(vkyc|field)-','$1/'
for ($i=0; $i -lt $tests.Count; $i+=2) {
    ./tools/m1-joiner.ps1 @p -Cold paired -Sets $tests[$i..($i+1)]
}
& $py tools/m1_cold.py "$run/cold-paired-BACKGROUND" --extract $bg --model vi-r4-ort
if ($LASTEXITCODE) { throw 'Cold pairs failed' }
foreach ($row in Import-Csv emulator/M1-reference-r.csv) {
    $fixture = $row.fixture -replace '^(vkyc|field|real-stop)-','$1/'
    ./tools/m1-joiner.ps1 @p -Cold ort -Sets $fixture
}
foreach ($block in (Import-Csv emulator/M1-v5-stream.csv).block) {
    ./tools/m1-joiner.ps1 @p -Block $block
}
& $py tools/m1_gate.py $bg $pf
& $py tools/m1_pilot.py $lab $bg --v4c --ort
& $py tools/m1_pilot.py $lab $pf --v4c --ort
& $py tools/m1_stream_joint.py $lab $run
./tools/m1-joiner.ps1 @p -RemoveStudy
$p.Study = 'v5plain'
./tools/m1-joiner.ps1 @p -Build -Cold ort -AlignWake -LongOnset
foreach ($name in 'vkyc/second2','vkyc/track2-10db','pairs','pairs-noise','noise','room/pause1','room/pause2') {
    ./tools/m1-joiner.ps1 @p -Cold ort -Sets $name
}
./tools/m1-joiner.ps1 @p -RemoveStudy
& $py tools/m1_rival_rollback.py $bg "$lab/research-joint/v5plain/cold-ort-BACKGROUND"
& $py tools/test_m1_v5.py
# Dự kiến trả mã lỗi vì hai câu hỏi hợp lệ bị chặn.
& $py tools/m1_warn_audit.py $lab $bg $pf
~~~

## Tái lập và hoàn tác V4c

Thư mục ngoài checkout nằm dưới LOCALAPPDATA/BS12-Tools/drive-lab. Kiểm tra SHA-256 trước khi sử dụng.

| Tài sản trong Lab | SHA-256 |
|---|---|
| research-r4/candidate-half.onnx | `31a2470836e4fe3b510fe745dac8380e7c19da3c62ddc1ff66973e9ff7f41887` |
| research-r4-v4/candidate-v4c.onnx | `8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34` |
| research-wake/temporal.onnx | `7cd8aae8c7508569ecce6c59607de8a4cabb30b1ed3855f05fc1eeea80d95d35` |
| research-wake-v2/temporal.onnx | `d0a465b856097961156c1cd769351cc0c3fd323c30704a604feb9fa8333e68c0` |
| research-wake-v2/temporal.f32 | `42c51899fcf26ace9ad55871933e640cec2be23852caaf156e3ebb6f3e9b5628` |
| research-wake-v2/consensus.f32 | `c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502` |
| research-safety/guard.f32, loại | `5f3f08b4ec2511d8e31138966a4119f9256a3bda45cab17debc558ca07be2fcd` |
| APK v4cdual | `c998f38597dab1985f803e5418807c3fc57b2447a093698ec174fe6251f480c3` |

Chạy PowerShell 7 tại gốc repo. Cần [cache R4](../tools/m1_r4/README.md), [tài sản wake](../tools/m1_wake/README.md), Python 3.12 và môi trường Lab đã ghim. Chạy từng lệnh PC khi máy rảnh. Bỏ --verify chỉ khi xuất vào Lab mới có đủ đầu vào. Không thay cache của V3.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$py = "$lab/venv/Scripts/python.exe"
$env:PYTHONPATH = "$lab/research-r4/deps"
& $py tools/m1_r4/v4.py $lab --nearest --verify
& $py tools/m1_r4/v4.py $lab --verify
& $py tools/m1_r4/v4c.py $lab --verify
& $py tools/m1_r4/screen_v4.py $lab --variant v4c
& $py tools/m1_r4/screen_v4.py $lab --variant v4c --held
& $py tools/m1_r4/compare_v4.py --held
& $py tools/m1_wake/adapt.py $lab "$lab/music-36s-efec00815d07.wav"
& $py tools/m1_wake/consensus.py $lab
& $py tools/m1_wake/desktop.py $lab parity
$blocks = @('humanothernoise','self','stress','human','humannoise','humanother','clean2','noise2','near','bed','lownoise2','lowmusic2') + (0..15 | ForEach-Object { 'negative{0:d2}' -f $_ })
& $py tools/m1_wake/desktop.py --consensus $lab @blocks
~~~

Bộ kiểm âm cần research-safety/dong_cua.zip từ VKYC, băm 72deab31f87e26c3901988b8d8584c641ae918571df188b1b28924d6f2359f8a. Chạy riêng `& $py tools/m1_music/safety.py $lab`. Script trả mã lỗi khi phát sinh hỗ trợ sai. Giữ cả CSV trượt. Kiểm báo cáo bằng `& $py tools/m1_music/test_safety_reports.py`.

**Chỉ tích hợp vào Lab tách biệt.** [Runner](../tools/m1-joiner.ps1) trong khóa chung tạo bản sao ngoài Git, đổi applicationId, bỏ instrumentation M3/M4, ghim joiner và CNN, kiểm APK x86_64 không có quyền. Dùng JDK 21, SDK 35 và cache Gradle offline. Không dùng cờ Build cho thư mục đã tồn tại. Chọn mã study mới cho mỗi lần build khác. Trên máy có phiên đo ứng dụng, nhường Docker giữa các lô.

~~~powershell
$sha = '8fcdf94a423394fcba87c8b4a7782544a8f4d1b57bcce7262c91897b8c85da34'
$p = @{Lab=$lab; Study='v4cdual'; JoinerSha=$sha; JoinerPath="$lab/research-r4-v4/candidate-v4c.onnx"
       TemporalSha='c9ae3a2faf6524f9e561e76b3705fd387e9cc1a70662744b0258f36af825f502'; Resume=$true}
$run = "$lab/research-joint/$($p.Study)"
# Chỉ dùng cho study mới. Có thể dùng -ReinstallApkSha với băm APK cũ để cài lại đúng snapshot.
./tools/m1-joiner.ps1 @p -Build
foreach ($name in $blocks) {
    ./tools/m1-joiner.ps1 @p -Block $name
}
foreach ($row in Import-Csv emulator/M1-reference-r.csv) {
    $fixture = $row.fixture -replace '^(vkyc|field|real-stop)-','$1/'
    ./tools/m1-joiner.ps1 @p -Sets $fixture
}
./tools/m1-joiner.ps1 @p -Sets room/pause1,room/pause2
& $py tools/room_samples.py report "$run/results-$sha-room"
& $py tools/m1_stream_joint.py $lab $run
$bg = "$run/results-$sha-BACKGROUND"
$prefix = "$run/results-$sha-PREFIX"
& $py tools/m1_gate.py $bg $prefix
& $py tools/m1_pilot.py $lab $bg
& $py tools/m1_pilot.py $lab $prefix
& $py tools/m1_music/prompt_delta.py $lab $bg $prefix
& $py tools/m1_r4/causes.py $bg $prefix
./tools/m1-joiner.ps1 @p -RemoveStudy
~~~

**Rollback.** RemoveStudy đối chiếu package nghiên cứu và SHA APK trước khi gỡ. Giữ nguyên báo cáo riêng. Ứng dụng vẫn dùng R. Nếu sau này thử trên một nhánh ứng dụng riêng, thay đồng bộ pin và tệp joiner, giữ nguyên encoder, decoder, tokens, kiểm âm và Intent VI. Giữ CNN sau cờ thử nghiệm tắt mặc định. Để hoàn tác, tắt nhánh CNN và phục hồi joiner R4 gốc cùng [pin R](../app/src/main/assets/r4.sha256) trong cùng bản build, kiểm tra các tệp, chạy lại M1.5 với L và R trước khi dùng. Không cho phép model mới kích hoạt hành động trực tiếp. Không commit APK, dữ liệu người nói, trọng số hoặc transcript.
