# M1 · Từ gọi giọng thật, thử trên PC

**Bản nghiên cứu, chưa cài lên Docker hoặc BS12.** Giữ nguyên R cho M2. Đây là phép so hai chuỗi có cùng đầu vào, không phải phép đo riêng ảnh hưởng của kiến trúc. Bộ giải mã VI Extended dùng Sherpa 1.13.8 trên PC. Số đo R lấy từ các CSV sẵn có trên Android. Không suy ra RAM, CPU, độ trễ micro hay chất lượng tích hợp từ phép thử này.

## Dữ liệu và ranh giới

- [VN-SLU](https://github.com/tuyen-tran1/VN-SLU) và [cách tách trong Lab](../../emulator/M1-vnslu.md). Chỉ huấn luyện trên 156 bản gốc lô 1–2 do tác giả đánh dấu train, trong đó 56 câu gọi, 24 câu gần âm và 76 câu khác. Ghim SHA-256 trước khi dùng mốc đầu Silero. Lô 3–4 chỉ để kiểm tra, không dùng để chọn ngưỡng hay huấn luyện. Nguồn không đủ thông tin để bảo đảm tách người nói. Đánh giá theo bản thu và không cộng các biến thể nhiễu thành người mới.
- Thêm 24 bản FLEURS dev và 96 bản VKYC dev làm âm tính. Tăng dữ liệu bằng thay tốc độ, dịch mốc, vọng, nhiễu và nhạc huấn luyện gốc 36 giây. Có 6.400 cửa sổ từ dữ liệu thật sau tăng cường, thêm 1.552 cửa sổ Piper tạo riêng. Piper dùng cùng giọng với phép thử tổng hợp. Không nạp các luồng kiểm tra làm mẫu học.
- [Google FLEURS](https://huggingface.co/datasets/google/fleurs) ghi CC BY 4.0, [VKYC](https://github.com/nmnhut/vkyc-data) ghi MPL-2.0. Xem [nguồn runtime, giọng Piper và model](../../emulator/M1-integration.md#tài-sản-và-quyền-sử-dụng). Chỉ dùng tài sản nghiên cứu trong Lab cục bộ. Chưa phê duyệt quyền huấn luyện thương mại, phát hành trọng số hoặc phân phối bản thu. Không đưa âm thanh, văn bản, mã người nói hay trọng số vào Git.

## Thiết kế

[Kiến trúc thử](temporal.py) dùng ý tưởng tích chập thời gian của [TC-ResNet](https://arxiv.org/abs/1904.03814). Khung Hann 32 ms, dịch 20 ms ở 16 kHz. Mỗi cửa sổ 64 khung, 24 dải mel, tổng 1,292 giây. Bốn lớp tích chập chiều thời gian rộng ba, bước lần lượt 2, 1, 2, 1. Hai lớp bước 1 có kết nối tắt. Đầu ra ba lớp. Chi phí lưu 18.363 số float32 gồm cả trung bình và độ lệch chuẩn, 73.452 byte, chưa gồm ASR và bộ nhớ thực thi.

[Quy tắc phát hiện](screen.py) quét cách 80 ms. Tái sử dụng phổ trong từng khối. Chấm cả tệp để phát lại nhanh, song mỗi điểm đầu ra chỉ dùng các mẫu của cửa sổ tương ứng. Chọn đỉnh trong bốn vị trí liên tiếp. Hai vị trí liền nhau phải đạt 0,97. So đỉnh năng lượng khung 100 ms trước lời gọi trong khoảng từ −1,5 s đến −0,1 s với một phần năm đỉnh của giây tiếp theo. Nếu âm trước quá lớn thì không gọi ASR. Hai lần giải mã không gợi ý cùng phải nhận đủ ba từ đầu, có dấu, với 1,5 s âm trước và phần sau lần lượt 1,55 s và 1,75 s. Đầu luồng dùng phần lịch sử đã có. Chặn ứng viên trùng và cửa sổ chồng thời gian TTS cộng 250 ms. Không gửi lệnh. Chỉ đọc mốc chấm dương sau suy luận.

Tệp model cục bộ `research-wake/temporal.npz` có SHA-256 `fc3cef66d8df9b2dc76a11016e723b38654b1d87bf4fb424973ec708ba265563`. Dùng đúng tệp này cho cả ba lượt. Có thể nhận băm khác khi huấn luyện lại do giọng tổng hợp và môi trường số.

## Kết quả VN-SLU

| Cấu hình | Gốc / 56 | Nhiễu 10 dB / 56 | Báo nhầm / 200 |
|---|---:|---:|---:|
| [Lần đầu trên bộ học](dev.csv) | 41 | 37 | 5 |
| [Sau sửa trên bộ học](onset.csv) | 42 | 35 | 0 |
| [R trên lô kiểm tra](../../emulator/M1-stream-r-human.csv) | 24 | 19 | 0 |
| [Ứng viên PC trên lô kiểm tra](check.csv) | 33 | 25 | 0 |

Lượt đầu dùng một điểm cao và kiểm tra âm trước ngắn. Có hai lỗi ở từ gọi nằm giữa câu và ba lỗi ở câu gần âm. Thêm kiểm tra hai điểm và ngữ cảnh trước dài hơn, giữ trọng số và ngưỡng. Sau đó cố định ứng viên và mới mở các luồng kiểm tra. Trên lô 3–4 có 44 và 43 lượt gọi ASR ở hai luồng dương, một và hai lượt ở hai luồng âm tính. Số lượt gọi có thể gồm nhiều ứng viên trên một câu. Chưa đạt ngưỡng 95% khi yên, 90% khi nhiễu.

[Giới hạn khi phối hợp](bounds.csv) tính theo cửa sổ có cùng nhãn và không báo nhầm ở từng bên. Nếu A và B lần lượt trúng a và b trong n cửa sổ, hợp có ít nhất max(a,b) và nhiều nhất min(n,a+b) cửa sổ. Cụ thể 33–56 khi yên và 25–44 khi nhiễu trên 56 lượt. Không biết phần giao chính xác. Không cộng số lần trúng và không suy ra 0 báo nhầm khi phối hợp. Cần phát lại với mốc ứng viên, thời gian khóa và chống trùng dùng chung.

**Giới hạn của phép thử.** Hai luồng dương có câu bắt đầu cách nhau 8 giây. Hai luồng âm tính chỉ cách nhau 1 giây sau khi câu trước kết thúc. Bộ kiểm tra 1,5 giây âm trước có thể vô tình loại nhiều câu âm tính hơn khi khoảng nghỉ ngắn. Cần phát lại với khoảng nghỉ rút ngẫu nhiên cùng phân phối, gồm cả phủ định cách xa cụm gọi. Không dùng các luồng hiện tại để chỉnh tiếp ngưỡng. Không diễn giải mức tăng trên giọng người là bảo đảm sẽ tăng khi có tiếng vọng cabin.

## Chặn kích hoạt nhầm và quyết định

Trong 16 lô FLEURS, đúng 28.800 giây âm thanh, có 2.012 đề xuất qua ngưỡng đầu. Sau bước kiểm tra hai điểm và khoảng yên, 29 lượt gọi ASR, không có lượt nào qua lần đầu để gọi lần hai. Không có báo nhầm trong 8 giờ này, 160 lượt stress, 160 lượt gần âm, 400 giây nhạc riêng hay 50 lượt TTS. Không có lần trúng dư trên luồng dương. Các nhóm gần âm có thể dùng lại giọng và câu. Chưa kiểm tra loa xe. Không suy ra tần suất báo nhầm thực tế bằng 0.

| Bộ Piper | R / 100 | PC / 100 |
|---|---:|---:|
| clean2 | 99 | 36 |
| noise2 | 99 | 94 |
| lownoise2 | 89 | 67 |
| lowmusic2 | 89 | 9 |

R nhận 48/50 câu người dùng xen TTS, PC nhận 0/50. Trong luồng này không lần nào ASR được gọi. Riêng ở clean2, ứng viên PC gọi ASR 83 lượt nhưng chỉ nhận 36. Cần tách mất ứng viên do kiểm tra khoảng yên khỏi lỗi xác minh do cửa sổ quá dài. **Không thay R bằng ứng viên này.** Chỉ nghiên cứu nhánh đề xuất bổ sung cho giọng mới. Khi cân nhắc phối hợp, phải kiểm tra lại từ đầu trên âm thanh độc lập và dữ liệu cabin. Giữ nhánh hiện tại hoạt động riêng trong M2.

## Chạy lại

Dùng PowerShell 7 từ gốc repo, Python 3.11 trở lên trong venv Lab, NumPy, Piper, soundfile và sherpa-onnx 1.13.8. Python chỉ chạy một luồng CPU cho tính toán. Đặt ưu tiên thấp, tránh chạy lúc M2 đo hiệu năng. Đường dẫn `$trainingBed` trỏ đúng tệp nhạc huấn luyện khác với nền phát lại. Phải có dữ liệu và báo cáo gốc của R trong Lab ngoại vi. Không ghi đè trọng số hoặc CSV. Chạy fit trên bản sao Lab mới khi muốn huấn luyện lại.

~~~powershell
$lab = Join-Path $env:LOCALAPPDATA 'BS12-Tools/drive-lab'
$python = "$lab/venv/Scripts/python.exe"
& $python tools/m1_wake/test_temporal.py
& $python tools/m1_wake/fit.py $lab $trainingBed
& $python tools/m1_wake/screen.py $lab dev
# Lần đầu trượt được giữ nguyên. Hai bước sau phải được kiểm tra riêng.
& $python tools/m1_wake/screen.py $lab onset
if ($LASTEXITCODE) { throw 'Rejected on development' }
& $python tools/m1_wake/screen.py $lab check
& $python tools/m1_wake/report.py "$lab/research-wake" --bounds "$lab/research-wake/bounds.csv"
if ($LASTEXITCODE) { throw 'Unsafe or incomplete' }
~~~

`screen.py` đọc từng luồng kèm kiểm tra băm, nạp ASR một lần và chỉ xuất thống kê. `processMs` là CPU trong vòng xử lý PC, không gồm tải model và giải nén. Không so trực tiếp với thời gian chạy Android nạp lười.
