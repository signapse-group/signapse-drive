# M1.3 · Tiếng gọi của người thật

**Câu hỏi** là bộ dò có nhận được “trợ lý ơi” khi người nói khác giọng đăng ký và có biết bỏ qua cụm này ở giữa câu hay không. Đây là bài kiểm tra từ gọi trên WAV. Không mở micro, không thực hiện lệnh điều khiển nhà thông minh.

## Nguồn và phân chia

Nhóm Trần và cộng sự mô tả cách thu tiếng nói trong [VN-SLU tại Interspeech 2024](https://www.isca-archive.org/interspeech_2024/tran24b_interspeech.html). Lấy nhãn và âm thanh từ [thư mục công bố của tác giả](https://github.com/tuyen-tran1/VN-SLU). Kiểm tra SHA-256 của các tệp nhãn, đối chiếu tên mục và CRC trong ZIP, rồi loại trùng theo PCM. Giữ dữ liệu và trọng số nghiên cứu trên máy thử. Chưa duyệt quyền dùng trong sản phẩm hay phân phối.

Từ 17.321 nhãn, chọn 312 WAV mono 16 kHz khác nhau, tổng 1.387,56 giây. Có 112 câu gọi ở đầu câu, 42 câu có đủ cụm ở vị trí khác, 50 câu mở đầu bằng “trợ lý” nhưng không đủ cụm và 108 câu nhắc đến trợ lý ở vị trí khác. Không có bản thu nào trong 17.321 nhãn chứa cụm “dừng nhạc” hay “dừng phát nhạc”. Không cộng lượt tìm thấy từ gọi trong [SoICT](https://huggingface.co/datasets/thanhduycao/soict_train_dataset/tree/559a3180f19fe9ab8da8245d485278ea589f7140) vì chưa xác nhận hai nguồn độc lập.

[Công cụ tạo và chấm](../tools/vn_wake.py) tách thành bốn lô, mỗi lô 28 tiếng gọi và 50 câu đối chứng. Hai lô phát triển lấy từ train. Hai lô kiểm tra có phần còn lại và toàn bộ mục đã chọn từ dev, test của tác giả. Mỗi WAV có thêm bản trộn nhiễu 10 dB. Hai điều kiện cùng một người, cùng câu. Không có mã người nói đủ để khẳng định độc lập theo người. Android chỉ nhận nhãn từ gọi đơn giản và âm thanh qua vùng riêng. Không dùng kết quả lỗi từ của các nhãn thay thế.

## Bản đối chứng L trên Docker

[Số liệu gốc](M1-vnslu-l.csv) gồm cả bốn lô. Silero loại đầu vào có số đoạn khác một. Bộ so khớp DTW với mẫu Piper chọn ứng viên. R4 xác minh tiền tố bằng hai lượt giải mã. Chỉ tính là đánh thức khi qua cả ba bước.

| Nhóm | Có từ gọi | VAD tách nhiều đoạn | Qua DTW đến ASR | Đánh thức đúng | Đánh thức nhầm |
|---|---:|---:|---:|---:|---:|
| Phát triển, gốc | 56 | 6 | 1 | 0 | 0/100 |
| Phát triển, 10 dB | 56 | 4 | 0 | 0 | 0/100 |
| Kiểm tra, gốc | 56 | 7 | 0 | 0 | 0/100 |
| Kiểm tra, 10 dB | 56 | 6 | 0 | 0 | 0/100 |

Kết quả 95/96 trên giọng Piper không chuyển sang giọng thật. Phần lớn câu bị loại trước bước ASR. Đổi ngưỡng câu cuối ở Intent VI không giải quyết được vấn đề này.

## Tách nguyên nhân trên PC

[Đối chứng trên hai lô phát triển](M1-keyword-pc.csv) cấp toàn bộ 156 bản gốc cho từng bộ giải mã, không dùng VAD hay mẫu giọng. Với ASR offline, chỉ xét ba từ đầu. Với [KeywordSpotter của Sherpa](https://k2-fsa.github.io/sherpa/onnx/kws/pretrained_models/index.html) và model R1, tính mọi lần tìm thấy trong câu. Dùng bốn nhánh tìm kiếm, một blank kết thúc và 880 ms đệm cuối. R1 xuất theo khối 320 hoặc 640 ms. Phiên bản này thử trên PC, chưa đưa lên đường nghe nền.

| Phương pháp | Nhận đúng / 56 | Nhận nhầm / 100 |
|---|---:|---:|
| VI Extended greedy | 40 | 3 |
| R4 Extended beam 16 | 43 | 2 |
| R1 320 ms, điểm 1, ngưỡng 0,25 | 42 | 10 |
| R1 320 ms, điểm 2, ngưỡng 0,12 | 43 | 11 |
| R1 320 ms, điểm 2,8, ngưỡng 0,05 | 44 | 13 |
| R1 640 ms, điểm 2, ngưỡng 0,12 | 46 | 11 |

Cấu hình R1 đầu nhận nhầm 7 câu chứa từ gọi ở giữa và 3 câu gần âm. Không chấp nhận bất kỳ cấu hình trực tiếp nào ở bảng này. Kết quả cho thấy cần phát hiện đầu câu và kiểm tra âm học độc lập với việc giải mã ra ba từ.

## Thử bộ lọc đầu câu

[Huấn luyện trên PC](../tools/train_wake_prefix.py) và [chấm trên Android](../app/src/main/java/com/signapse/drive/lab/WakePrefixModel.kt) dùng cửa sổ 965 ms bắt đầu 40 ms trước mốc Silero. Mạng có hai lớp tích chập theo thời gian, hai lớp kết nối đầy đủ và ba đầu ra cho tiếng gọi, câu mở đầu gần âm và nhóm khác. Mẫu số hóa và trọng số chỉ dùng để nghiên cứu. Mỗi tín hiệu đưa đến ASR vẫn gồm cả đầu câu.

- Bản thăm dò dùng lô 1, thử trên lô 2. Ở ngưỡng 0,90, bước đề xuất nhận 22/28 tiếng gọi gốc nhưng đưa thêm 3/50 câu âm tính tới bước sau. Đây là ứng viên, chưa qua ASR.
- Bản tiếp theo dùng hai lô phát triển, thêm các câu Piper riêng, VKYC dev và FLEURS dev. Có 6.654 lượt huấn luyện sau biến đổi tốc độ, mốc bắt đầu và trộn nhiễu. Bộ lọc 53.300 byte có SHA-256 `f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878`. Một câu âm tính trong nhóm phát triển thêm nhiễu đạt điểm 0,970014. Chốt ngưỡng 0,98 trước khi thử hai lô kiểm tra.
- Cấu hình PREFIX chỉ thêm ứng viên khi DTW bỏ qua. Vẫn cần một đoạn VAD và đủ ba từ đầu qua cả hai lượt ASR. Gọi riêng không kèm lệnh vẫn cần so âm cuối. Bộ lọc không tạo văn bản, sửa tham số hay tự kích hoạt.

Kết quả trên tệp đã có biên câu phải tách khỏi [phát lại liên tục](M1-stream.md). Không dùng số báo nhầm của luồng DTW cũ để chứng nhận bộ đề xuất mới.

## Bộ lọc PREFIX trên Docker

[Kết quả N](M1-vnslu-n.csv) khớp băm cả 8 ZIP đầu vào và mẫu đăng ký với [bản L](M1-vnslu-l.csv). Không thay giọng Piper đã đăng ký. Bộ lọc đề xuất thêm ứng viên, R4 Extended một luồng quyết định có đủ tiền tố hay không. Mỗi dòng có 56 câu dương và 100 câu âm tính.

| Nhóm | Qua ASR / 56 | Xác nhận / 56 | Tỷ lệ đúng | Báo nhầm / 100 |
|---|---:|---:|---:|---:|
| Phát triển, gốc | 47 | 33 | 58,9% | 0 |
| Phát triển, 10 dB | 44 | 30 | 53,6% | 0 |
| Kiểm tra, gốc | 32 | **27** | 48,2% | 0 |
| Kiểm tra, 10 dB | 28 | **20** | 35,7% | 0 |

Hai lô kiểm tra từ 0/56 lên 27/56 và 20/56, vẫn dưới yêu cầu. Ở bản gốc, VAD tách 7 câu, 17 câu còn lại không qua bước tìm ứng viên, 5 câu đã đến ASR nhưng không được xác nhận. Khi thêm nhiễu, các số tương ứng là 6, 22 và 8. Có thêm một ứng viên âm tính được gửi tới ASR ở bản gốc, bị chặn trước khi đánh thức. Không có hành động tự động trên 624 lượt.

Trên 519 lượt có đúng một đoạn tiếng nói, thời gian dành cho bước tìm ứng viên và đối chiếu âm cuối nếu có, chưa gồm ASR, tăng từ 13,4 lên 18,9 ms ở trung vị, p95 từ 22,8 lên 28,6 ms. Đo ở hai lượt khác nhau trên cùng giả lập. Số này không gồm chi phí xác minh ASR khi có thêm ứng viên.

Ở [bài hồi quy từ gọi tổng hợp](M1-wake-n.csv), PREFIX trên N đúng 96/96 từ gọi Piper thay cho 95/96 ở L, không đánh thức nhầm trong 192 lượt âm tính. Đúng 36/52 lệnh, trong đó 16/24 lệnh có tham số. Cả ba giọng eSpeak vẫn đạt 0/48 từ gọi cộng lại, với 0/96 báo nhầm. Tách biệt kết quả khuôn giọng này với giọng thật ở bảng trên.

**Kết luận** cần bộ dò chuyên dụng, nhiều người nói độc lập với dữ liệu học và kiểm tra trên cabin. Không dùng các lô 3–4 để điều chỉnh tiếp. Không biến một tệp có nhiều đoạn thành lệnh chỉ bằng cách lấy đoạn sau, vì có thể làm mất phủ định hay cụm dẫn trước.

## Phát liên tục, chưa biết lúc bắt đầu câu

[Bộ tạo luồng](../tools/wake_streams.py) dùng nguyên WAV, không cắt câu. Trong từng điều kiện kiểm tra có 226,8 giây lời gọi và 457,68 giây câu âm tính, đúng các bản thu của lô 3 và 4. Mỗi nguồn dài 640 giây sau khi chèn im lặng. Nhóm dương gồm 56 cửa sổ, mỗi cửa sổ dài 8 giây, lời nói bắt đầu sau 0,5 giây. Chỉ chấm một lần trúng trong 4 giây đầu. Nhóm âm tính gồm 100 câu, cách nhau 1 giây. Các mốc chấm được đọc **sau** khi xử lý hết luồng và nhả ASR. Lần gọi thứ hai trong cùng cửa sổ hay cuộc gọi nằm ngoài cửa sổ đều bị tính lỗi.

[Đối chứng O](M1-continuous-o.csv), cùng mẫu đăng ký Piper, VI Extended greedy, giữ ASR 5 giây sau từ chối. [Bộ dò DTW hai mức](M1-continuous-raw-o.csv) có 41 ứng viên trong bốn luồng, loại 28 trước ASR và nạp ASR 13 lần. Nhận 1/56 bản gốc, 1/56 bản có nhiễu. [Thêm xác minh phổ](M1-continuous-band-o.csv) loại nốt 13 ứng viên, nhận 0/56 ở cả hai điều kiện và không nạp ASR. Cả hai có 0/200 lần đánh thức nhầm. Loại cấu hình chỉ dùng xác minh phổ cho giọng thật vì bỏ sót toàn bộ câu dương. Thiếu người nói độc lập và không đại diện cho mức dội âm trong xe.

### Thử VAD ở đầu câu

Đường ONSET thử hai cách tìm ứng viên. Giữ DTW và so phổ cho giọng đã đăng ký. Đường thứ hai gom đúng khung Silero 512 mẫu từ luồng 10 ms, không bỏ phần khung dư. Lấy mốc bắt đầu xấp xỉ theo [cách tính của Sherpa 1.13.8](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/sherpa-onnx/csrc/voice-activity-detector.cc#L86-L94). Khi đủ tiếng nói đầu câu, dùng lại mạng PREFIX và ngưỡng 0,98 đã chốt ở vòng phát tệp. Không có địa chỉ tệp nguồn, mốc đáp án hay nhãn khi nhận dạng.

Nếu đường thứ hai đề xuất một ứng viên chưa bị khóa, đều cần kiểm tra năng lượng phía trước và **hai lần** ASR xác minh đủ tiền tố, giữ cả âm trước và sau mốc. Thiếu ngữ cảnh cuối thì bỏ ứng viên. Khi TTS phát, xóa trạng thái VAD, ứng viên đang chờ và bộ đệm. Các bước này chỉ kiểm tra từ gọi, không gửi lệnh sang Intent VI.
