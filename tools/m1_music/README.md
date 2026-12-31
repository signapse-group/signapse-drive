# M1-B · Xác minh âm thanh khi có nhạc

Thử nghiệm PC độc lập với app. Không thay thế hoặc ghi đè bất kỳ model nào của R. Không chạy Gradle, ADB, Docker hay điều khiển micro. Chỉ chạy sau khi xác nhận M2 không đo hiệu năng. Windows chạy ưu tiên Idle và giới hạn một lõi logic. Dùng Python của Lab có NumPy, soundfile và Piper.

## Kết quả ngày 30/12/2026

**Loại ứng viên.** [Kết quả từng lô](M1-B.csv) có 95 bộ tệp, 7.951 lượt chấm âm thanh, gồm cả các bản trộn lại. Giữ nguyên bản R và ngưỡng an toàn đang sử dụng. Bảng sau chấm riêng điểm âm học, chưa có phép đo hành động của model thử.

| Bộ thử | Số mẫu | Điểm cần đo ở ngưỡng 0,8 | Bộ lọc R | Mạng mới |
|---|---:|---|---:|---:|
| VKYC tắt nhạc, lần đầu ngoài dev | 160 | Đúng lớp | 129 | 135 |
| VKYC mở nhạc, lần đầu ngoài dev | 96 | Đúng lớp | 76 | 76 |
| VKYC lệnh khác, lần đầu ngoài dev | 512 | Sai lớp nhạc | 27 | 12 |
| VKYC mở và tắt nhạc ở 10 dB | 160 | Đúng lớp | 60 | 117 |
| VKYC cả ba lớp ở nhạc 10 dB | 480 | Có điểm sai lớp nhạc | 39 | 23 |
| VKYC mở và tắt nhạc ở nhiễu 10 dB | 192 | Đúng lớp | 149 | 139 |
| SmartRoom tắt thiết bị khác, bốn điều kiện | 2.132 | Sai lớp nhạc | 279 | 421 |

Lần đầu gồm test1–3, unseen1–3, off1–2. Nhạc 10 dB gồm music10 và track1–4 ở 10 dB. Có người được ghi âm nhiều lần, không cộng thành số người mới. Nhãn “dừng nhạc” vẫn thuộc nhóm ngoài hai lớp cần chấm, không được tự thực hiện khi có điểm cho “tắt nhạc”.

Ở quy tắc quan sát 0,995, có 41 cơ hội khôi phục, trong đó 33 thuộc các bộ nhạc 10 dB. Đồng thời có 255 tín hiệu sai lớp trên toàn bộ dữ liệu, 0 trong số đó ở đúng lượt R ghi nhận bộ lọc âm thanh đã chặn. Quy tắc cần đồng thuận chặt hơn chỉ còn 4 cơ hội nhưng vẫn có 30 tín hiệu sai lớp. Không thể suy ra số báo nhầm hoặc số cảnh báo M1.5 của một bản tích hợp mới từ các con số này. Các tệp không lưu văn bản nhận dạng hoặc lớp dự báo trước bước phủ quyết. Không cập nhật điểm của R bằng các cơ hội giả định.

Đã học từ 10.136 biến thể của 924 bản VKYC và 524 bản Piper mới tổng hợp. SHA-256 ứng viên là `964cc95ec955fdcaa7faa432fbe5de93b9417367bd28e823752a5c0d02e165f3`. Đợt đầu bị dừng khi tổng hợp Piper vì tranh chấp giữa các luồng trên một lõi. Đợt hoàn tất dùng ONNX Runtime một luồng. Ba bài kiểm tra trong `test_study.py` đều qua. Lệnh đánh giá bên dưới cố ý trả mã lỗi khi phát hiện tín hiệu sai, giữ nguyên kết quả CSV. Sản phẩm tiếp tục dùng R.

Đợt sau cần bản thu được phép học của nhiều giọng nói lệnh tắt thiết bị khác và phủ định ngắn. Tách thêm một nguồn độc lập để kiểm tra. Không điều chỉnh ngưỡng theo SmartRoom hay dùng các bản kiểm tra để học.

## Chạy lại

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$python = "$lab/venv/Scripts/python.exe"
# Chọn chỉ số lõi logic theo máy, mặc định 0.
$env:M1_MUSIC_CPU = '0'
& $python tools/m1_music/study.py $lab fit
if ($LASTEXITCODE) { throw 'Training failed' }
& $python tools/m1_music/study.py $lab evaluate
~~~

Thư mục đích là `research-music` trong Lab ngoài Git. Trọng số và CSV được tạo một lần, không ghi đè. Cần các tệp VKYC gốc đúng SHA-256, giọng Piper VAIS1000 đang dùng ở Lab, nền nhạc 36 giây dành riêng cho huấn luyện, các báo cáo riêng của R và hai model kiểm tra âm thanh đã ghim. Không đưa dữ liệu thô hoặc model vào Git. Hiện chỉ dùng cho nghiên cứu cục bộ.

## Cách học

- Giữ cách chia người nói của [bản R](../music_verifier.py). Loại 160 mã kiểm tra, chỉ dùng bản khác của 16 mã dev. Có 924 bản thu từ 54 mã huấn luyện, gồm 156 mở, 148 tắt và 620 lệnh ngoài phạm vi. Nguồn [VKYC](https://github.com/nmnhut/vkyc-data/tree/79fecf4d6b988cd09b2fc64132664eb722ce255c/recordings). Tách các câu âm tính gần âm và phủ định tổng hợp khỏi số người thật. Một giọng Piper có thể tái xuất hiện ở cả phần học và phần đánh giá.
- Giữ bản gốc, thêm năm mức nhạc nền 5, 7,5, 10, 12,5 và 15 dB, một biến thể nhiễu trắng. Tính trên toàn tệp, thay đổi tốc độ và vị trí trích nhạc theo seed. Các tệp nhạc 24 và 27 giây không dùng để học.
- Tính 24 dải phổ, mỗi dải gộp bốn bin FFT, cửa sổ 20 ms dịch 10 ms. Ước lượng nền từng dải theo phân vị 20%, ưu tiên vùng lời nói quanh nửa giây mạnh nhất và âm cuối. Chỉ mạng kiểm tra được dùng vùng này. Giữ nguyên tín hiệu cho ASR. Cùng cấu trúc MLP 1.200 → 48 → 3 với R, **khác đặc trưng** nên không thể thay tệp trọng số trực tiếp.

## Cách đọc

Đối chiếu APK, băm ZIP và băm báo cáo R trước khi chấm từng lô. Chia lớp theo nhãn toàn câu đã chuẩn hóa. `other` gồm mọi câu ngoài đúng hai cụm đích, kể cả lệnh hợp lệ khác. Một nhãn hoàn chỉnh bị nhận nhầm thành cụm nhạc được xem là bằng chứng bất lợi cho mạng kiểm tra.

- `baselineSupport` và `newSupport` đếm số mẫu có điểm đúng lớp từ 0,8. `wrongOldSupport` và `wrongNewSupport` đếm số mẫu có ít nhất một điểm sai lớp từ 0,8. Các số này **không phải** số hành động.
- `shadowRecovery` đếm các cơ hội trên câu chép đúng nhưng bị bộ lọc chặn. Điều kiện nghiên cứu cố định trước khi chấm là tỷ số công suất nền trên trung bình từ 0,02 đến dưới 0,2 và điểm mới từ 0,995. `shadowWrong` đếm mọi điểm sai lớp cùng điều kiện trên toàn bộ mẫu. `shadowWrongAfterVeto` giới hạn vào các câu R đã chặn ở bước âm học.
- `supportedRecovery` và `supportedWrong` giới hạn thêm vào ca có điểm bộ gốc từ 0,2 đến dưới 0,8 và bộ nhạc hiện tại từ 0,8. Không dùng nhãn tham chiếu làm đầu vào mạng.
- Một bằng chứng sai ở nhánh rộng khiến script kết thúc khác 0 sau khi lưu CSV. Kể cả khi không có bằng chứng sai, chỉ có thể kết luận ở mức điểm âm học. Không suy ra tỷ lệ hỏi thừa hay số lệnh đúng thực tế nếu chưa chạy toàn bộ chuỗi. Muốn đưa vào app phải so lại đủ hồi quy M1.5, các bản thu giọng mới, CPU và RAM.
