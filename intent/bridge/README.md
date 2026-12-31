# Rà soát đường hiểu lệnh tiếng Việt

## Phạm vi 272 mục ban đầu

Mỗi mục là dấu vân tay của một dòng mã, có tính số lần lặp. Số dòng thay đổi không tương ứng với số lỗi.

| Nhóm đã kiểm tra | Ban đầu | Còn trong danh sách | Kết quả |
|---|---:|---:|---|
| Fusion, IntentVi, Cascade, Evidence, IntentBridge | 124 | 0 | Bỏ gợi ý ghi đè nhãn, nhánh trả lệnh trực tiếp, regex theo lệnh và danh sách tên đóng. Các khóa JSON, chuẩn hóa số và nhãn kỹ thuật được kiểm tra theo ngữ cảnh. |
| Chọn từ hoặc thay câu trực tiếp trong Replay và Session | 5 | 0 | Giữ nguyên bản chép đầu. Lần giải mã độc lập chỉ được phủ quyết. |
| Đáp án cho bộ chấm trong Pipeline và Score | 34 | 34 | Replay trả kết quả trước khi bộ chấm đọc đáp án. |
| Evaluation | 23 | 23 | Các thử nghiệm ASR cũ, gồm cả gợi ý theo cụm và chuẩn hóa. Không gọi từ ChainDecoder hoặc Replay. |
| WakeInput và WakeProbe | 4 | 4 | Xác minh câu đánh thức và mẫu đối chứng. |
| MapsActions và MediaActions | 3 | 3 | Chọn ứng dụng đích sau khi có quyết định, chỉ hỗ trợ các tích hợp hiện có. |
| Khác | 79 | 79 | Tên tệp, mã model, cấu hình, chỉ số đo, giao diện, trạng thái và lý do từ chối. |
| Tổng | 272 | 143 | Không thêm dấu vân tay. |

## Suy luận

SVM và fastText chạy trên toàn câu. Khi bất đồng, Hybrid hoãn. Cascade là thí nghiệm riêng, có thể dùng fastText khi đủ tự tin. Không có đường trả nhãn từ cụm từ. Các số đo Hybrid và Cascade cũ là kết quả lịch sử.

[Huấn luyện](train_slots.py) dùng mười họ mẫu train đầu mỗi nhãn trong patterns.txt, các họ bổ sung của v3 và [dữ liệu bổ sung](slot-train.txt). Mô hình Markov ẩn học xác suất chuyển trạng thái, phát từ và thống kê cặp từ. Bộ giải mã Viterbi dùng nhãn đã dự đoán để tách một đoạn tham số liên tục. Từ chưa thấy có thể thuộc tên riêng. Mức âm lượng và đơn vị được kiểm tra riêng. Không có dịch vụ xác minh địa danh thật.

APK gồm trọng số tách tham số và nhãn hai lớp âm thanh của bộ kiểm âm. Nhãn này phải khớp thứ tự huấn luyện của bộ kiểm âm. Chúng chỉ giới hạn phạm vi kiểm chứng của hai lớp, không tạo nhãn ý định. Các lệnh nhạc hai từ chưa có lớp âm thanh tương ứng vẫn có thể cần hỏi lại. Không suy ra đã thực thi từ kết quả văn bản.

## Kiểm tra

- Chạy `python intent/bridge/train_slots.py --check` để tái tạo trọng số trong bộ nhớ và kiểm tra trùng nguyên câu với 845 ca v3. Kiểm tra này không chứng minh các họ diễn đạt hoàn toàn độc lập.
- Chạy `python tools/check_nlu.py` để kiểm tra luật viết tay và các lệnh gọi bộ chấm trong đường nhận lệnh. Kiểm tra tĩnh không thay thế review dữ liệu hay đo trên giọng thật.
- [Test JVM](../../app/src/test/java/com/signapse/drive/lab/LearnedIntentTest.kt) nạp trọng số thật. Trong 845 ca hồi quy tổng hợp gồm cả dev, Hybrid giữ đúng nhãn 190/551 lệnh hợp lệ, hoãn 361 và không nhận nhầm 294 câu cần chặn. Sau Evidence còn 72/209 lệnh thuộc nhóm nhãn được hỗ trợ. Chỉ chấm tham số ở câu có nhãn tham số. Đây là số đo hồi quy sau khi phân tích lỗi trên chính bộ này. Không so trực tiếp với độ chính xác nhãn thô của v3 hay kết quả WAV của V8.
- Trước khi phát hành, đo lại luồng âm thanh, độ trễ và tỷ lệ hỏi lại trên tập độc lập. Các đường thử lại theo câu của V8 đã tách khỏi Replay. Chưa đo lại tác động lên nhận dạng trong cabin.
