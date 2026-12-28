# Signapse Drive Lab · Biên bản M0–M1

Đây là biên bản vòng đầu. Xem thêm [phép đo FLEURS và so sánh cấu hình Zipformer VI](M1-VI.md).

**Quyết định ngày 29/12/2026 (giờ Việt Nam)** — Tiếp tục thử Zipformer VI với giọng người thật có đồng ý. Chưa chốt ASR, chưa đủ điều kiện chuyển sang M2 theo [roadmap](ROADMAP.md). Phím xe và khả năng khôi phục sau boot còn mở. Không chuyển mặc định.

## M0 · Kiểm tra trên bàn

| Hạng mục | Quan sát và giới hạn |
|---|---|
| BS12 | DSB-0230, S10A_123, API 33, ARM64, 6 CPU khả dụng, RAM tổng 7.864.764 KiB, khả dụng 4.815.228 KiB tại lúc kiểm tra, 1280×720. Dùng một transport ADB Wi-Fi theo model và serial. |
| Trợ lý | Google giữ vai trò ASSISTANT và voice interaction service. VOICE_ASSIST liệt kê Google và Kiki. Launcher3 làm Home. Kiki 26.12.01.03 có quyền overlay và mic, chưa xác định công tắc wake word. Không thấy phiên thu đang cấu hình ngay trước phép đo mic. Không đổi mặc định hoặc gán phím. |
| Mic | Nhấn nút lab trên BS12, AudioRecord mono PCM16 16 kHz nhận 32.000 mẫu trong 2 s, 9.332 khác 0, route 15 (mic tích hợp), silenced=false. Đã nhả recorder. Chỉ đếm mẫu trong RAM, chưa kiểm chứng câu nói thật hay mic cabin. |
| Ứng dụng | Maps nhận google.navigation, Spotify 9.2.10.3040 nhận MEDIA_PLAY_FROM_SEARCH, có Google TTS. Chưa xác nhận định tuyến, phát nhạc, giọng offline hoặc quyền media. |
| Phím, boot | Có đầu nhận ASSIST/VOICE_ASSIST khi Activity ở trước, bỏ key repeat. Chưa thử phím vô lăng, ánh xạ firmware, thu nền, sleep hay reboot. Cần xe đỗ để xác nhận. |
| Sau thử | Gói com.signapse.drive.lab vẫn cài với quyền mic, đã dừng, không có service nền. Đã mở lại Maps, Google vẫn là trợ lý, Kiki vẫn chạy. Có thể gỡ riêng lab để xóa cả model và mẫu tổng hợp. |

## M1 · Kết quả trên CPU ARM64

[CSV số đo từng lượt](BS12-M1.csv) có 84 lần giải mã và 40 phép so khoảng cách. Mỗi nguồn âm dùng 5 câu hành động và 2 câu âm tính, phát lại cùng tệp cho 3 model × 2 cấu hình luồng. Đây là 14 mẫu ASR độc lập về tệp, không phải 84 câu khác nhau. Silero phát hiện tiếng nói 84/84, gồm cả câu phủ định. Chưa có đối chứng im lặng cho VAD. App không xin INTERNET, Wi-Fi vẫn bật cho ADB.

| Giọng | Model | Luồng | Nạp (ms) | Giải mã p50 (ms) | RTF p50 | PSS lớn nhất quan sát (MiB) | Đúng / 5 |
|---|---|---:|---:|---:|---:|---:|---:|
| eSpeak | Tiny | 1 | 1671 | 1521 | 1,790 | 284,8 | 0 |
| eSpeak | Tiny | 2 | 1637 | 900 | 1,052 | 286,2 | 0 |
| eSpeak | Base | 1 | 2627 | 3031 | 3,678 | 411,8 | 0 |
| eSpeak | Base | 2 | 2620 | 1713 | 2,108 | 413,0 | 0 |
| eSpeak | VI | 1 | 5888 | 205 | 0,244 | 235,3 | 0 |
| eSpeak | VI | 2 | 5815 | 147 | 0,181 | 232,9 | 0 |
| Piper | Tiny | 1 | 1663 | 1328 | 2,175 | 269,0 | 1 |
| Piper | Tiny | 2 | 1627 | 775 | 1,264 | 266,4 | 1 |
| Piper | Base | 1 | 2575 | 2846 | 4,635 | 387,8 | 0 |
| Piper | Base | 2 | 2623 | 1580 | 2,582 | 389,7 | 0 |
| Piper | VI | 1 | 5799 | 161 | 0,262 | 229,9 | 2 |
| Piper | VI | 2 | 5791 | 125 | 0,199 | 232,0 | 2 |

- Thời gian nạp đo một lần sau xác minh checksum mỗi tiến trình. Trung vị trên 7 tệp gồm lần giải mã đầu. RTF bằng thời gian giải mã chia thời lượng WAV. PSS lấy sau mỗi lần giải mã. VAD xử lý riêng cả tệp cộng 1 s im lặng. Chưa đo p95 cuối câu đến thực thi. Lab không dispatch.
- VI khớp câu chuyển bài và chỉ đường Hà Nội trên Piper. Tiny chỉ khớp chuyển bài. Mọi cấu hình từ chối 2/2 câu âm tính mỗi giọng. Bộ chấm rất hẹp, kết quả không khớp có thể do ASR hoặc luật. Không ghi transcript. Chưa thể suy rộng ra người nói thật.
- VI 1 luồng là ứng viên thử tiếp vì tiết kiệm CPU so với 2 luồng. Nạp gần 5,8 s đã vượt ngân sách phản hồi lạnh 3 s nếu phải nạp khi kích hoạt. Đo giữ/nhả model và độ đúng trên tập tách người nói trước khi chốt. Base vượt mục tiêu PSS 300 MiB.
- Thử riêng cụm tạm “trợ lý ơi” bằng so phổ và Dynamic Time Warping trên tệp, chưa nghe liên tục. Khoảng cách càng thấp càng giống. Piper nói liền lệnh đạt 0,282, câu gần âm 0,228. Một ngưỡng chung không tách được hai ca. Không chọn cách này để nghe nền. Cần đánh giá model KWS tiếng Việt chuyên dụng hoặc huấn luyện riêng theo [ma trận](DELIVERY-AND-TEST.md#4-tập-tiếng-việt-và-ma-trận-kiểm-thử).

## Nguồn và cách tái hiện

Dùng JDK 21, Android SDK platform 35, Build Tools 35.0.0 và platform-tools. [Workflow](.github/workflows/android.yml) tải [Sherpa-ONNX 1.13.8](https://github.com/k2-fsa/sherpa-onnx/releases/tag/v1.13.8) Apache-2.0, kiểm SHA-256, wrapper, tài liệu, unit test, lint, ABI và manifest. Mỗi lần push main, feat/** hoặc PR đều chạy. CI không cần box hoặc model.

~~~powershell
New-Item -ItemType Directory -Force app/libs | Out-Null
curl.exe -fLsS https://github.com/k2-fsa/sherpa-onnx/releases/download/v1.13.8/sherpa-onnx-1.13.8.aar -o app/libs/sherpa.aar
if ((Get-FileHash app/libs/sherpa.aar).Hash -ne (Get-Content gradle/sherpa.sha256).Split(' ')[0]) { throw 'SHA-256' }
python tools/check.py
./gradlew.bat testDebugUnitTest assembleDebug lintDebug
python tools/check.py --build
~~~

Trong thư mục ngoài repo, giải nén [các gói Sherpa](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) sherpa-onnx-whisper-tiny.tar.bz2, sherpa-onnx-whisper-base.tar.bz2 và sherpa-onnx-zipformer-vi-int8-2025-04-20.tar.bz2, giữ tên thư mục. Lưu [Silero VAD v5.1.2](https://github.com/snakers4/silero-vad/tree/v5.1.2/src/silero_vad/data) silero_vad.onnx thành silero.onnx. Dùng [checksum](app/src/main/assets/models.sha256) cho các tệp suy luận, tokenizer và VAD. [Whisper](https://github.com/openai/whisper) và [Silero](https://github.com/snakers4/silero-vad) ghi MIT, [Zipformer VI](https://huggingface.co/zzasdf/viet_iter3_pseudo_label) ghi Apache-2.0. Chưa duyệt phân phối model. Không dùng hai ứng viên có điều khoản NC trong thiết kế ban đầu.

Dùng Python riêng với numpy và espeakng-loader 0.2.4 hoặc piper-tts 1.9.2. Giọng [VAIS1000 medium](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN/vais1000/medium) dùng trên PC, model card ghi dữ liệu VAIS 1000 CC BY 4.0. Đặt tên voice.onnx và voice.onnx.json. Mỗi lần sinh Piper có thể khác nhau, dùng lại WAV đã tạo cho cả lượt so sánh. Chỉ chạy trên box được phép thử, sau khi kiểm tra trạng thái mic và app đang dùng. -Stage cài lại lab, chép tệp, chạy đo. -ClipsOnly thay bộ WAV trên bản đã cài. Không có hai cờ này thì dùng lại tệp trên box.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools\drive-lab'
python tools/samples.py "$lab\clips"
./tools/bench.ps1 -Lab $lab -Stage
python tools/neural_samples.py "$lab\neural\clips" "$lab\voice.onnx"
./tools/bench.ps1 -Lab "$lab\neural" -ClipsOnly -Models vi,tiny,base
~~~

Bản eSpeak Whisper đo với mã 5bdc2e5, SHA-256 APK ced97fa254ad6b49ca72a5cce30005271c5ae4cb22f8a247bdf6f43f0f9631d4. Bản bổ sung VI và phép thử Piper dùng mã Android 51f1d8c, APK cb4ae67db19cc0f8ec8a83a9ef5e22eaca0db2fee84b03be81b314fac1e1767b. Bản ký debug trên máy khác có thể có hash khác.
