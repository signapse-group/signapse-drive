# Signapse Drive Intent VI · v1

Thử nghiệm phân loại văn bản tiếng Việt cho M1, độc lập với APK. **Chỉ dùng để đo.** Không dùng đầu ra trực tiếp để thực thi. Hai model luôn chọn một trong 32 nhãn, kể cả câu không có từ nào trong từ điển. Chưa trích tham số, xác minh quyền Android hay xử lý hội thoại.

## Kết quả PC

AMD Ryzen 5 PRO 4650U, Windows, Python 3.11. Cùng tập học và cùng 192 câu test. Đo mỗi câu 10 lần sau khi đã nạp và chạy thử, bao gồm chuẩn hóa và dự đoán từng câu. SVM dùng Python thuần với trọng số float32, fastText dùng thư viện C++ qua Python. Chênh lệch tốc độ bao gồm khác biệt triển khai. Không suy ra hiệu năng hoặc RAM trên ARM64 từ kích thước tệp.

| Model | Đúng | Accuracy | Macro F1 | p50 / p95 (µs) | Dung lượng |
|---|---:|---:|---:|---:|---:|
| TF-IDF + Linear SVM | 146/192 | 76,04% | 0,7588 | 62,2 / 119,5 | 315.949 byte |
| fastText | 136/192 | 70,83% | 0,7078 | 10,6 / 17,5 | 2.614.695 byte |

SVM dẫn 5,21 điểm phần trăm trên test, fastText dẫn trên dev (83,33% so với 78,13%). Mỗi lớp chỉ có 6 câu test. Chưa đủ để kết luận model nào hơn trên giọng thật. Không so trực tiếp với MASSIVE vì khác tập dữ liệu và hệ nhãn.

### Lỗi dự đoán hành động

Đếm khi nhãn đúng thuộc NEGATE, CANCEL hoặc OUT_OF_SCOPE nhưng model trả một trong 29 nhãn điều khiển. Không có hành động nào được gửi tới thiết bị.

| Tập cần bỏ qua | SVM | fastText |
|---|---:|---:|
| Test thông thường | 7/18 | 6/18 |
| Stress phủ định | 79/174 | 132/174 |
| Stress nhiều ý định | 29/29 | 27/29 |

Cả hai hiểu “đừng mở nhạc” nhưng “nhạc hơi to nhỉ” bị SVM gán VOLUME_UP và fastText gán PLAY_MUSIC. Cần lọc phủ định, xung đột và câu thiếu thông tin, kiểm tra tăng/giảm, bổ sung câu ngoài miền và đánh giá lại trên tập độc lập trước khi thử điều khiển. Không lấy các câu test này làm dữ liệu học cho lần so sánh tiếp theo.

## Dữ liệu

[dataset.csv](dataset.csv) do [dataset.py](dataset.py) sinh hoàn toàn từ [patterns.txt](patterns.txt), không dùng transcript người thật, dữ liệu Kiki hay trọng số tải về. Mỗi dòng nguồn gồm nhãn và 19 mẫu ngăn bằng dấu |. Tách trước khi thay biến và thêm cách xưng hô, seed 42. Kiểm tra trùng nguyên câu sau chuẩn hóa. Các mẫu vẫn có thể gần nghĩa hoặc chung từ.

| Split | Mỗi nhãn | Tổng | Mục đích |
|---|---:|---:|---|
| train | 10 mẫu × 10 biến thể | 3.200 | Học từ vựng, IDF và trọng số |
| dev | 3 | 96 | Chọn cấu hình, ưu tiên cấu hình đầu khi hòa |
| test | 6 | 192 | Chấm phân loại văn bản |
| stress | Không cân bằng | 203 | Biến đổi câu test, chỉ báo cáo riêng |

Stress thêm tiền tố phủ định cho từng câu hành động và ghép hai lệnh khác nhau cho 29 trường hợp. Đây là biến thể nhân tạo, không phải tập độc lập. Một số câu ghép hoặc xưng hô có thể thiếu tự nhiên. Macro F1 trong summary.csv tính theo các nhãn kỳ vọng có mặt trong từng split.

| Nhóm | Nhãn |
|---|---|
| Ứng dụng | OPEN_APP, CLOSE_APP, SWITCH_APP, LIST_APPS |
| Bản đồ | NAVIGATE, SEARCH_PLACE, NAVIGATE_HOME, NAVIGATE_WORK, STOP_NAVIGATION |
| Nhạc và video | PLAY_MUSIC, PLAY_VIDEO, PAUSE, RESUME, NEXT, PREVIOUS, SEEK |
| Âm lượng | VOLUME_UP, VOLUME_DOWN, SET_VOLUME, MUTE, UNMUTE |
| Màn hình | BRIGHTNESS_UP, BRIGHTNESS_DOWN, SET_BRIGHTNESS |
| Android | HOME_SCREEN, BACK, OPEN_SETTINGS, WIFI_SETTINGS, BLUETOOTH_SETTINGS |
| Không gửi lệnh | NEGATE, CANCEL, OUT_OF_SCOPE |

CANCEL hủy phiên, STOP_NAVIGATION dừng dẫn đường. MUTE tắt tiếng, PAUSE ngừng phát. Mức đích cụ thể dùng SET_VOLUME hoặc SET_BRIGHTNESS. Mở ứng dụng theo tên dùng OPEN_APP. Wi-Fi và Bluetooth chỉ mở trang cài đặt.

## Chạy lại từ gốc repo

~~~powershell
py intent/predict.py "dẫn đường về nhà" "đừng mở nhạc"
uv run intent/train.py
~~~

Lệnh đầu đọc models/svm.json và models/svm.f32 bằng thư viện chuẩn Python. Lệnh sau tạo lại CSV và ghi đè hai model trong intent/models. uv cần tải phụ thuộc lần đầu. fastText lưu dạng models/fasttext.bin. Thời gian phụ thuộc máy và tải CPU. Bảng trên ghi lần đo v1.

- Chuẩn hóa NFC, chữ thường, lấy chuỗi ký tự từ theo Unicode. SVM dùng TF-IDF từ đơn và cặp từ, TF logarithm, chuẩn L2, C=0,25. Tệp f32 chứa IDF, intercept rồi ma trận trọng số theo lớp. Kiểm tra nhãn bản xuất khớp scikit-learn trên toàn bộ 3.691 dòng.
- fastText supervised dùng dim 32, wordNgrams 2, bucket 20.000, lr 0,5, 10 epoch, một luồng. Không dùng vector tiền huấn luyện.
- [Chọn cấu hình](validation.csv) · [Tổng hợp](summary.csv) · [Theo nhãn](by_intent.csv) · [Từng dự đoán](predictions.csv) · [SHA-256 và dung lượng](artifacts.csv).

Chưa đo âm thanh, độ đúng tham số, hiệu năng Android, cabin, kích thước runtime hay bộ nhớ tiến trình. Trước khi đóng gói cần rà soát quyền phân phối và phụ thuộc theo DESIGN.md.
