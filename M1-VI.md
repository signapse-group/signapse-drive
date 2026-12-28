# M1 · Đánh giá Zipformer VI trên BS12

**Đề xuất dùng PAD, 2 luồng cho vòng thử lệnh tiếp theo.** Giữ greedy cho câu dài, thêm 200 ms im lặng trước câu dài tối đa 2 s. Chưa chốt engine hay thay trợ lý. PAD là tùy chọn đo trong lab, không đổi đường đo gốc. [CSV 186 lượt đo](BS12-VI.csv) chỉ lưu số liệu. Không có âm thanh, câu tham chiếu hoặc kết quả nhận dạng trong CSV.

Đo ngày 29/12/2026, mã Android `ee78942`, gói com.signapse.drive.lab, APK SHA-256 `c9b58f08ad647cec89f34334a4086c6a81c007149e3742196e6d42022a7191c1`. BS12 S10A_123, Android 13, ARM64, CPU 2 luồng, Sherpa-ONNX 1.13.8, [Zipformer VI INT8](https://huggingface.co/zzasdf/viet_iter3_pseudo_label). Cấu hình và model giữ nguyên giữa các lượt trừ thay đổi ghi dưới đây. Không huấn luyện lại, không thay luật lệnh hay mở app đích.

## Giọng thật

Nguồn [Google FLEURS vi_vn](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/vi_vn), Conneau và cộng sự, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Dùng 24 câu dev và 48 câu test, tổng 593,28 giây. Chọn theo thứ tự TSV, thời lượng 2–10 s, mỗi mã câu dùng một lần xuyên hai tập. Không dùng tập train. Không thể xác nhận tập huấn luyện gốc của model đã loại FLEURS. Không có ID người nói để tự kiểm tra tách người. Metadata vi_vn của hai tập tải về đều ghi MALE. Không kết luận về phân bố giới tính thực, vùng miền, nhiễu hoặc cabin từ phép đo này.

Đổi WAV float sang PCM16, giữ nguyên 16 kHz mono. Dùng nhãn transcription cột 4, chuẩn hóa NFC, chữ thường và tách theo ký tự ngoài chữ, dấu kết hợp và số. WER tính tổng khoảng cách Levenshtein chia tổng số đơn vị cách nhau bằng khoảng trắng, gần với âm tiết tiếng Việt. CER dùng ký tự sau bỏ khoảng trắng. Giữ dấu tiếng Việt. Một câu đúng tuyệt đối cần 0 lỗi. Không gửi âm thanh hay nội dung nhận dạng lên CI.

- **BASE** giải mã greedy, không đệm, như vòng trước.
- **PAD** giải mã greedy, chèn 200 ms số 0 ở đầu tệp dài tối đa 2 giây. Tất cả câu FLEURS đã chọn dài hơn 4 giây nên PAD và BASE có đầu vào giống nhau trên tập này.
- **BEAM** dùng cùng quy tắc đệm và modified beam search, tối đa 4 đường giải mã. Đo BASE trước BEAM trên dev, đảo lại trên test. Test chỉ dùng đối chiếu sau khi đã cố định cấu hình.

| Tập | Cấu hình | WER | CER | Đúng toàn câu | p50 / p95 (ms) | RTF | PSS cao nhất (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|
| dev | BASE | 30/491 (6,11%) | 76/1684 (4,51%) | 9/24 | 1132 / 1377 | 0,140 | 323,9 |
| dev | BEAM | 28/491 (5,70%) | 66/1684 (3,92%) | 10/24 | 1333 / 1625 | 0,165 | 321,1 |
| test | BASE | 86/1052 (8,17%) | 211/3518 (6,00%) | 16/48 | 1227 / 1390 | 0,142 | 321,7 |
| test | BEAM | 84/1052 (7,98%) | 201/3518 (5,71%) | 17/48 | 1439 / 1633 | 0,166 | 322,5 |

Trên test, BEAM giảm lỗi ở 2 câu, tăng ở 1 và hòa 45. Chênh lệch 0,19 điểm phần trăm chưa đủ để kết luận ưu thế ổn định. CPU cộng dồn tăng từ 115,668 s lên 145,805 s (+26%). Riêng giải mã đã vượt 1,5 s ở 17/48 câu với BEAM và 0/48 với BASE. Cả hai không kích hoạt lệnh ở 72 câu đọc, nhưng đây là tập âm tính dễ và không có lệnh thật.

**Hai điểm còn chặn.** Nạp ASR mất 5,79–5,99 s trên các lượt FLEURS, chưa tính xác minh tệp. Mỗi cấu hình có 43/48 mẫu PSS sau giải mã vượt 300 MiB trên test. Cần đo tách Java/native và chiến lược giữ/nhả model. Kiểm thử giọng người ra lệnh ngắn trong cabin, gồm câu phủ định và địa danh, trước khi áp dụng PAD ngoài lab.

## Kiểm tra lệnh ngắn

Phát lại 14 WAV tổng hợp cũ, gồm 5 câu hành động, 1 phủ định và 1 ngoài phạm vi mỗi giọng. Đây là tập chẩn đoán đã dùng để chọn thời lượng đệm. Không coi đây là tập nghiệm thu. Giữ cố định luật từ [Score.kt](app/src/main/java/com/signapse/drive/lab/Score.kt).

| Cấu hình | eSpeak đúng / 5 | Piper đúng / 5 | Từ chối đúng / 4 | WER | p50 / p95 giải mã (ms) |
|---|---:|---:|---:|---:|---:|
| BASE | 0 | 2 | 4 | 38,64% | 131,5 / 228 |
| PAD | 0 | 4 | 4 | 27,27% | 161 / 248 |
| BEAM | 1 | 4 | 4 | 20,45% | 183 / 299 |

**Nguyên nhân.** Khi đối chiếu bằng cùng runtime trên PC, một số câu Piper ngắn mất động từ đầu hoặc bị thay cả cụm. Đệm đầu đã khôi phục hai ca mở bản đồ và mở nhạc trên BS12. Câu dừng nhạc vẫn sai. Biến thể thêm đệm cuối trên PC không cho cùng lợi ích. VAD không cắt luồng vào decoder ở vòng trước, nên lỗi trước đây không thể quy cho VAD. Khác biệt eSpeak và Piper trên cùng văn bản cho thấy độ nhạy với giọng tổng hợp. Không đủ bằng chứng để quy lỗi cho lượng tử hóa.

Một câu eSpeak phủ định bị ASR làm mất từ phủ định trong chẩn đoán trên PC. Câu vẫn bị từ chối vì phần còn lại không khớp luật. Không thêm bí danh lỏng hoặc tự sửa câu gần âm để tăng số đúng. Các ca hành động dùng chính câu chuẩn đã qua unit test. Với tập này, kết quả nhận dạng sai đã xảy ra trước bước thực thi. FLEURS chỉ đo chép lời và kích hoạt nhầm, không đo đúng hành động thật.

## Chạy lại

Sau khi [chuẩn bị lab và stage model VI](LAB.md), dùng Python 3.12 với soundfile 0.14 và numpy. Giữ hai thư mục clips và neural/clips của vòng trước để dùng đúng WAV tổng hợp. Nếu thiếu, chỉ chạy hai tập FLEURS. Dùng PowerShell với ADB trong hướng dẫn BS12.

~~~powershell
$root = Join-Path $env:LOCALAPPDATA 'BS12-Tools'
$adb = Join-Path $root 'tools\platform-tools\adb.exe'
$lab = Join-Path $root 'drive-lab'
python tools/fleurs.py $lab
python tools/evaluate.py $adb $lab commands BASE PAD BEAM
python tools/evaluate.py $adb $lab dev BASE BEAM
python tools/evaluate.py $adb $lab test BEAM BASE
python tools/metrics.py $lab
~~~

Script xác minh serial và checksum, truyền qua exec-in vào vùng riêng của bản debug. Mỗi lượt khởi động lại riêng app lab. Sau đo, script dừng lab và xóa eval.zip trên box. Nếu mất ADB, kiểm tra lại transport trước khi dọn. Trên PC, tệp tải về và các gói dữ liệu nằm ngoài repo. Báo cáo chỉ ghi số đo theo mã ca. Các chỉ số p95 dùng thứ hạng làm tròn lên, RTF = tổng thời gian giải mã / tổng thời lượng âm gốc. PSS là mẫu sau giải mã, không phải đỉnh bộ nhớ liên tục. Không bao gồm VAD, mic, gọi app ngoài hoặc chờ nạp model trong thời gian giải mã.
