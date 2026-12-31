# M1 · Tinh chỉnh đầu ra R4 trên máy nghiên cứu

Đây là phép thử có giám sát cho hai lệnh nhạc. Giữ encoder, decoder và bộ tách token của R4. Chỉ học ba cột từ của lớp tuyến tính cuối joiner và ba hệ số chệch tương ứng. Không thay model gốc, Android, luật Intent VI hay trọng số kiểm tra âm thanh. Không tự động phát hành.

## Dữ liệu và mô hình

- [Cabin R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/blob/b4b52eb920c25612b190740fb9eb1a812f32df79/README.md), revision `b4b52eb920c25612b190740fb9eb1a812f32df79`, thẻ ghi Apache-2.0. Đối chiếu [SHA-256](../../app/src/main/assets/r4.sha256) của bốn tệp suy luận và SHA-256 của [bpe.model](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/tree/b4b52eb920c25612b190740fb9eb1a812f32df79/icefall). Không nạp tệp pickle hoặc chạy mã của model. Cần rà ghi công YODAS, FLEURS, MUSAN và quyền từng nguồn nếu dự định dùng ngoài máy nghiên cứu.
- [VKYC](https://github.com/nmnhut/vkyc-data/tree/79fecf4d6b988cd09b2fc64132664eb722ce255c/recordings), sáu lớp từ [bộ tạo mẫu](../vkyc.py). Cùng thứ tự băm mã người. Loại cả 176 mã của Lab R kể cả dev. Ba mã đầy đủ cuối dành cho chọn epoch, có 89 bản gồm 15 mở và 15 tắt. Tập học có 366 bản của 35 mã còn lại, gồm 62 mở và 55 tắt. Kiểm tra PCM trùng chéo trước khi tạo lattice. Mã người trong bộ gốc không xác minh được danh tính thực.
- Nhánh đối chứng bổ sung 36 cụm tự soạn ở bốn tốc độ bằng Piper VAIS1000 cục bộ, không dùng WAV của bộ đánh giá. Giọng tổng hợp trùng giọng của các phép thử Piper. Không coi số liệu đó là kết quả trên người mới.

## Phương pháp

Tính 80 đặc trưng fbank 16 kHz với [cấu hình Sherpa](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/sherpa-onnx/csrc/features.h). Không loại câu chỉ vì ngắn hơn một giây. Đệm đầu 100 ms nếu tệp dài tối đa hai giây. Tạo trạng thái decoder theo tiền tố nhãn, bắt đầu với [-1, 0] như [beam search](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/sherpa-onnx/csrc/offline-transducer-modified-beam-search-decoder.cc). Trên từng khung chọn blank hoặc một token. Lấy tổng xác suất mọi đường đi phù hợp bằng quy hoạch động xuôi và ngược. [Kiểm thử số](check_math.py) đối chiếu với liệt kê đầy đủ và đạo hàm sai phân hữu hạn.

Điều chỉnh logit liên tục trên trạng thái tanh đóng băng, giữ đóng góp của 1.997 lớp còn lại trong mẫu số. Cập nhật Adam 12 epoch, lô tối đa 24 mẫu. Chọn epoch theo mất mát trung bình thấp nhất trên ba mã dev sau khi làm tròn trọng số theo thang INT8 gốc. Đây là xấp xỉ vì mô hình thật còn lượng tử hóa động đầu vào joiner. Đo lại bằng Sherpa thật sau xuất. Không kết luận về độ chính xác hay hành động từ hàm mất mát.

## Cách lặp

Dùng PowerShell 7 và môi trường Python 3.12 riêng ngoài checkout có NumPy 2.6.0, soundfile 0.14.0, ONNX Runtime 1.32.0, onnx 1.24.0, kaldi-native-fbank 1.24.0, sentencepiece 0.2.3 và Sherpa-ONNX 1.13.8. Nhánh có giọng tổng hợp cần thêm piper-tts 1.9.2. Thử khi không có benchmark khác. Windows chạy mức Idle và giới hạn một lõi, có thể đặt biến DRIVE_R4_AFFINITY thành mặt nạ một lõi phù hợp máy. Không chạy song song với Gradle hoặc Docker đo tốc độ.

Chuẩn bị tệp ngoại tuyến trong `$lab/cabin-r4`, `$lab/vkyc`, `$lab/research-r4/bpe.model` và đặt `$python` theo môi trường riêng. Giữ cache, tệp trung gian và trọng số ngoài Git. Sử dụng thư mục riêng mới để tái huấn luyện. Cache chứa đặc trưng và token nhạy cảm, chỉ dành cho máy được phép dùng dữ liệu.

~~~powershell
& $python tools/m1_r4/check_math.py
& $python tools/m1_r4/adapt.py $lab
& $python tools/m1_r4/train.py $lab
& $python tools/m1_r4/adapt.py $lab --negatives
& $python tools/m1_r4/train.py $lab --constrained
~~~

Dùng giá trị băm do bước huấn luyện in ra để cố định từng bản. Ví dụ so trên PC với encoder gốc và đánh giá bổ sung bộ lọc âm thanh cho bản thứ hai.

~~~powershell
& $python tools/m1_r4/evaluate.py $lab $pin alignment-dev vkyc/dev pairs/eval negative/eval
& $python tools/m1_r4/evaluate.py $lab $pin2 pairs/eval negative/eval vkyc/dev alignment-dev --constrained --acoustic
~~~

Thêm `--extended` khi muốn so encoder đã tối ưu, giữ cùng encoder ở cả hai phía. `otherSupported` tính trường hợp ASR sai thành mở hoặc tắt nhạc và kiểm tra âm thanh đạt ít nhất 0,8. `correctSupported` tính trường hợp đúng cả hai từ và đạt cùng mức. Chọn bộ lọc theo tứ phân vị dưới của công suất khung như bản R. Đây là chỉ báo rủi ro trước VAD, xác minh lại, Intent VI và chấm hành động. Không phải số lần thực thi. Kết quả trượt cần lưu riêng để đối chiếu.

## Sàng lọc PC ngày 30/12/2026

Đo trên Windows bằng encoder INT8 gốc, Sherpa-ONNX 1.13.8, modified beam search 16 nhánh, một luồng, không gợi ý. Mỗi tệp được giải mã một lần cho mỗi model. Không so trực tiếp số dưới đây với bộ chấm cuối chuỗi trên Android đang dùng Extended, giải mã nhiều lượt, VAD và Intent VI.

| Phép đo | R4 gốc | [V1](dev-v1.csv) | [V2](dev-v2.csv) |
|---|---:|---:|---:|
| Mất mát RNN-T trung bình trên 89 bản chọn epoch | 0,8850 | 0,5567 | 0,6039 |
| VKYC dev, chép đúng câu tắt / 16 | 11 | 15 | 14 |
| VKYC dev, chép đúng câu mở / 16 | 11 | 15 | 15 |
| VKYC dev, câu khác bị chép thành lệnh nhạc / 64 | 0 | 0 | 0 |
| Piper pairs, câu gần âm bị chép thành lệnh nhạc / 80 | 16 | 40 | 38 |
| Piper negative, câu bị chép thành lệnh nhạc / 96 | 1 | 3 | 2 |

- [V1](training-v1.csv), chỉ dùng 366 bản VKYC, chọn epoch 8. SHA-256 `6de0b713194b0b2069207eb2cb386b5dbc03a9d4c2c4425539f8a585ec8ffbe1`. Dừng ở bước phát triển vì thiên lệch nhận dạng, không đo trên các lô tách riêng.
- [V2](training-v2.csv), thêm 144 bản tổng hợp huấn luyện và tăng hệ số phạt L2 từ 0,35 lên 1, chọn epoch 1. SHA-256 `c4aca91ad4d14ffa630bdc3883ab709bd429d037ac1d46f697a617f35c6eb17a`. Thay đổi 1.297 phần tử INT8 và 3 hệ số chệch, các trọng số khác và cấu trúc đồ thị không đổi. Không tách được ảnh hưởng riêng của hai thay đổi.
- V2 chép đúng và vượt kiểm tra âm thanh ở 12/16 câu tắt và 14/16 câu mở trên VKYC dev, so với 9/16 và 11/16 trước đó. Có 0 trường hợp vừa chép nhầm thành mở hoặc tắt vừa vượt kiểm tra ở 64 câu VKYC ngoài phạm vi và 176 câu âm tính Piper. Không loại bỏ bộ lọc chỉ vì điểm ASR trên giọng thật tăng. Cần kiểm tra toàn chuỗi với đối chứng R trước mọi thay đổi ứng dụng.

### Đánh giá sau khi cố định V2

[Số liệu ghép cặp](held-v2.csv) và [ba lô bổ sung](test-v2.csv) trên 160 mã người nói tách khỏi tập học joiner và tập chọn epoch. Các bản này từng dùng ở M1 để đo R. Không xem đây là nghiệm thu độc lập cho cả hệ thống. Đối chiếu SHA-256 của đầu vào với [ma trận R](../../emulator/M1-r-matrix.csv).

| Câu | Số bản | Chép đúng R4 → V2 | Chép đúng và vượt kiểm tra âm thanh R4 → V2 |
|---|---:|---:|---:|
| Tắt, off1–2 | 64 | 43 → 57 | 37 → 46 |
| Tắt, test1–3 | 48 | 29 → 43 | 25 → 37 |
| Mở, test1–3 | 48 | 38 → 42 | 31 → 34 |
| Tắt, unseen1–3 | 48 | 25 → 38 | 21 → 30 |
| Mở, unseen1–3 | 48 | 40 → 46 | 32 → 36 |
| Tắt, [noise1–3](noise-v2.csv) | 48 | 21 → 37 | 17 → 29 |
| Mở, noise1–3 | 48 | 37 → 43 | 31 → 34 |

Cả hai phiên bản có 0/512 bản tắt hoặc mở thiết bị khác bị chép thành ba lệnh nhạc ngắn. Trên 160 câu tắt nhạc, V2 thêm 41 bản chép đúng (97 lên 138), không mất bản chép đúng nào của R4. Bộ kiểm tra âm thanh còn chặn 25/138 bản đã chép đúng ở V2. Tập học không có câu dừng nhạc, tên riêng hoặc từ gọi. Không suy diễn khả năng cải thiện các nhóm đó.

Ba lô noise thêm nhiễu 10 dB vào chính ba lô unseen. Cả hai phiên bản giữ 0/192 câu ngoài phạm vi bị chép thành lệnh nhạc ở điều kiện này. Không cộng thành 48 người mới.

**Loại V2.** Trên 544 câu âm tính tổng hợp từ pairs, negative, challenge và các bản thêm nhiễu, số lần chép sai thành một trong ba lệnh nhạc ngắn tăng từ 35 lên 105. Có 2/544 trường hợp V2 chép nhầm thành mở hoặc tắt và có điểm kiểm tra âm thanh ít nhất 0,8. R4 gốc có 0/544. Cả hai lỗi ở challenge-noise. [Đo toàn chuỗi Android](../../emulator/M1-r4-v2-android.csv) đã xác nhận hai hành động mô phỏng ngoài ý muốn, bị [chặn theo mã ca 27 và 49](../../emulator/M1-r4-v2-diff.csv).

~~~powershell
& $python tools/m1_r4/evaluate.py $lab $pin2 vkyc/off1 vkyc/off2 vkyc/unseen1 vkyc/unseen2 vkyc/unseen3 --constrained --acoustic
& $python tools/m1_r4/evaluate.py $lab $pin2 vkyc/test1 vkyc/test2 vkyc/test3 --constrained --acoustic
& $python tools/m1_r4/evaluate.py $lab $pin2 pairs-noise/eval negative-noise/eval challenge/eval challenge-noise/eval vkyc/noise1 vkyc/noise2 vkyc/noise3 --constrained --acoustic
~~~

### V3 · Giới hạn thay đổi

Đã kiểm tra bước làm tròn trước thử nghiệm. Giữ 25% phần chênh lệch V2 trên thang INT8 gốc chỉ thay đổi 5 phần tử INT8 nên không đánh giá phương án đó. Cố định mức 50% trước khi chạy lại, không điều chỉnh theo các mã người dành riêng. [Công cụ](trust.py) kiểm tra đúng SHA-256 V2 rồi tạo tệp mới `candidate-half.onnx`. Giữ ba thay đổi hệ số chệch ở nửa biên độ và 759 thay đổi INT8. SHA-256 V3 là `31a2470836e4fe3b510fe745dac8380e7c19da3c62ddc1ff66973e9ff7f41887`.

[Sàng lọc V3](dev-v3.csv) dùng encoder Extended cho cả R4 và V3, so ghép cặp ngay trong cùng lượt. Khác encoder ở bước PC V1 và V2, vì vậy không quy toàn bộ chênh lệch giữa các đợt cho mức co trọng số. Có 0/544 câu âm tính vượt kiểm tra âm thanh sau khi chép sai thành mở hoặc tắt. Lỗi chép thành lệnh nhạc trước kiểm tra tăng từ 35 lên 59. Trên VKYC dev, chép đúng 13/16 ở cả mở và tắt thay vì 11/16 mỗi loại. Nếu phải vượt kiểm tra âm thanh, câu mở tăng 11 lên 13, tắt tăng 9 lên 11. Đây là bộ phát triển đã dùng để phát hiện lỗi, không chứng nhận an toàn.

[Hai lô off tách riêng](off-v3.csv) cho 43 → 47/64 câu tắt đúng, không mất câu đúng nào. Khi yêu cầu thêm mức kiểm tra âm thanh, đạt 37 → 41/64. Hai bên đều có 0/128 câu khác chép nhầm thành lệnh nhạc.

Gộp hai lô off với [test, unseen và noise](held-v3.csv) theo từng điều kiện bên dưới. Không mất lượt chép đúng nào trong các nhóm này. Với câu ngoài phạm vi, cả hai model có 0/512 bản gốc và 0/192 bản thêm nhiễu bị chép thành ba lệnh nhạc. Không cộng lượt thêm nhiễu vào số người nói.

| Lệnh | Số bản | Chép đúng R4 → V3 | Đúng và vượt kiểm tra âm thanh R4 → V3 |
|---|---:|---:|---:|
| Tắt, gốc | 160 | 97 → 115 | 83 → 96 |
| Mở, gốc | 96 | 78 → 83 | 63 → 65 |
| Tắt, nhiễu 10 dB | 48 | 21 → 30 | 17 → 24 |
| Mở, nhiễu 10 dB | 48 | 37 → 39 | 31 → 33 |

~~~powershell
& $python tools/m1_r4/trust.py $lab
& $python tools/m1_r4/evaluate.py $lab $pin3 challenge-noise/eval pairs-noise/eval pairs/eval challenge/eval negative/eval negative-noise/eval vkyc/dev --trust --acoustic --extended
& $python tools/m1_r4/evaluate.py $lab $pin3 vkyc/off1 vkyc/off2 --trust --acoustic --extended
& $python tools/m1_r4/evaluate.py $lab $pin3 vkyc/unseen1 vkyc/unseen2 vkyc/unseen3 vkyc/test1 vkyc/test2 vkyc/test3 vkyc/noise1 vkyc/noise2 vkyc/noise3 --trust --acoustic --extended
~~~
