# M1 · Hướng xử lý sau bản R

Đã thực hiện [huấn luyện và đánh giá trên giọng thật](M1-human-study.md). Phân biệt V3 của joiner R4 với Hybrid v3 của Intent VI. Hai thành phần có nhiệm vụ riêng.

Giữ R cho M2 chạm để nói. Dùng bản R làm đối chứng nghiên cứu, đồng thời giữ chuẩn L của M1.5 để phát hiện hồi quy cũ. Không thay APK hay trọng số đang dùng khi sàng lọc.

## Ba điểm nghẽn

1. **Lệnh ngắn trên giọng gốc.** Cộng nhóm T của test1–3, off1–2 và unseen1–3 trong [bảng lỗi](M1-r-causes.csv). [Cách chọn](../tools/vkyc.py) dùng 160 mã người nói khác nhau ngoài dev. Có 81/160 đúng ngay, 64 sai từ, 13 chép đúng nhưng bị bộ kiểm tra âm thanh chặn, một không có đoạn nói và một bị tách. Giữ nguyên văn bản thì ngay cả việc cứu đủ 13 câu cũng chỉ đạt 94/160. Tệp dài tối đa 2 giây đạt 37/65, dài hơn đạt 44/95. Đây là thời lượng tệp gồm cả im lặng. Không có cơ sở quy mọi lỗi cho câu quá ngắn.
2. **Giọng có nhạc nền.** Ghép track1 và track2 với bản trộn 10 dB theo mã ca, 32 người, mỗi người một câu mở và một câu tắt. Trên [bản R](M1-r-matrix.csv) có 10 câu đúng cả hai điều kiện, 22 câu mất khi trộn nhạc, 2 câu chỉ đúng khi có nhạc, 30 câu trượt cả hai. Trong 22 câu mất, 18 có errors bằng 0 và acousticVeto bật, 4 có lỗi từ. Các số ghép cặp lấy từ báo cáo cục bộ, không thể suy ngược từ tổng theo lô. Không cộng các lần trộn thành người mới.
3. **Từ gọi.** [Luồng VN-SLU](M1-stream-r-human.csv) có 32−5 và 33−6 ứng viên qua bộ lọc trong hai điều kiện, cùng bằng 27. Đó là số ứng viên, có thể trùng cửa sổ. Tối đa 27/56 câu gọi có thể được xác nhận ở mỗi điều kiện, thực tế 24 và 19. Chỉ đổi model xác minh không thể vượt giới hạn này.

## Thứ tự thử

| Ưu tiên | Thử một thay đổi mỗi lượt | Điều kiện để tiếp tục |
|---|---|---|
| 1 · ASR cho M2 | Đếm riêng lỗi động từ, danh từ, thiếu từ ở lần đầu và sau giải mã lại. Chỉ xuất số đếm. So R với một lượt giải mã bổ sung có [gợi ý theo ngữ cảnh](https://k2-fsa.github.io/sherpa/onnx/hotwords/index.html) cho câu chưa chắc chắn. Bao gồm câu cạnh tranh và phủ định. | Chỉ đo trước, không cấp quyền hành động bằng gợi ý. Nếu không tăng số câu đúng trên người mới hoặc tăng nhầm gần âm, loại. Đã có [phản ví dụ khi ưu tiên cụm nhạc](M1.md#thử-nghiệm-trước-đó--lệnh-ngắn). |
| 2 · Bộ kiểm tra nhạc | Giữ nguyên ASR và điểm chặn. Huấn luyện lại mạng nhỏ với nhiều nền khác nhau ở 5–15 dB, giọng thật và câu gần âm. Giữ riêng người và bản nhạc kiểm tra. | Giảm số câu chép đúng bị bác ở 10 dB. Không mất lệnh gốc, không tăng hỏi thừa. Không dùng 22 câu trên làm mẫu học. |
| 3 · Từ gọi | Thử [TC-ResNet](https://arxiv.org/abs/1904.03814) với [suy luận liên tục](https://arxiv.org/abs/2005.06720). Bước đầu thử cửa sổ 1,2 giây dịch 80 ms, tái sử dụng phổ. VAD bổ trợ thay vì phụ thuộc duy nhất vào mốc đầu câu. Giữ hai lần xác minh và khóa TTS. | Đo số cửa sổ đúng đến từng tầng, báo nhầm và trùng, số lần nạp ASR, PSS và CPU. Tránh lặp mức tăng từ 54 lên 143 lần nạp trên [8 giờ đối chứng](M1-stream-r-comparison.csv). |

Các ngưỡng thử tín hiệu là giả thuyết. [Pipeline](../app/src/main/java/com/signapse/drive/lab/Pipeline.kt) hiện chấm lời sau xử lý, chưa phân biệt được lỗi lần đầu và lỗi do giải mã lại. Không ghi âm, lời nói, tham số hay mã người vào báo cáo.

## Khi nào nên tinh chỉnh R4

Nếu giải mã bổ sung không cải thiện giọng mới, chuyển sang tinh chỉnh có giám sát. [Thẻ R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/blob/b4b52eb920c25612b190740fb9eb1a812f32df79/README.md) và [thư mục Icefall](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/tree/b4b52eb920c25612b190740fb9eb1a812f32df79/icefall) cung cấp điểm xuất phát. Kiểm tra khả năng nạp checkpoint và bộ tách token, đối chiếu suy luận trước khi cập nhật trọng số. Không tinh chỉnh trực tiếp encoder INT8 trong Lab. Đối chiếu FP32 với bản xuất INT8 và Android sau huấn luyện.

Đếm theo số mẫu PCM của hai ZIP gốc, 177/179 bản dừng nhạc dưới một giây. [Ví dụ Icefall cho LibriSpeech](https://github.com/k2-fsa/icefall/blob/master/egs/librispeech/ASR/zipformer/finetune.py#L1215-L1230) loại đoạn dưới một giây. Nếu sao chép nguyên điều kiện thì mất gần hết mẫu ngắn kiểu này. Không có bằng chứng Cabin dùng điều kiện đó. Kiểm kê độ dài trước và sau lọc, giữ kiểm tra đủ khung cho nhãn. SmartRoomSimulator chỉ dùng kiểm tra. Thu bộ huấn luyện riêng có đồng ý và quyền sử dụng, gồm cả tiếng nói thông thường, phủ định và câu dễ nhầm.

## Điều kiện lựa chọn

Sàng lọc trên PC, chỉ đưa ứng viên có cải thiện lên Docker qua khóa chung khi M2 rảnh. Không huấn luyện trong lúc M2 đo hiệu năng. Tách theo người trước khi tạo biến thể. Dùng lại tập R để kiểm hồi quy, không để chứng nhận khả năng tổng quát. So từng mã ca cả đúng thêm và mất đúng. Chặn bất kỳ hành động sai, sai tham số, bỏ xác nhận hoặc báo nhầm nào. Báo riêng hỏi thừa trên ca cho phép làm ngay và số hỏi trên câu âm tính.

Chạy đủ 8 giờ âm tính cho ứng viên cuối của từ gọi. Không suy rộng 0 lần quan sát thành xác suất bằng 0. Trước nghiệm thu dùng [ma trận cabin](../DELIVERY-AND-TEST.md#4-tập-tiếng-việt-và-ma-trận-kiểm-thử) cùng người nói chưa dùng, kiểm tài nguyên trên ARM64. Giữ kết quả có nhiễu tách khỏi bản gốc.
