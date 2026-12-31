# Signapse Drive Intent VI v2

Thử nghiệm phân loại văn bản tiếng Việt cho 32 ý định như [v1](../README.md). Chỉ chấm điểm, không gọi app hoặc điều khiển thiết bị. Không thay APK, dữ liệu hay model v1.

## Dữ liệu

[CSV 13.405 dòng](dataset.csv) gồm 12.800 câu học, 96 dev, 192 test cũ, 96 fresh, 203 stress, 18 risk. Mỗi nhãn học từ 100 câu v1 và 300 câu thêm. Giữ nguyên toàn bộ dev, test và stress v1. Thêm [192 mẫu gốc](extra.txt), từ khóa địa điểm, tên ứng dụng, số, biến thể xưng hô và phủ định ghép với nhiều loại hành động. 1.920 lượt tăng cường thử bỏ dấu một từ hoặc biến đổi tên ứng dụng, có thể giữ nguyên từ vốn không có dấu. Nhóm risk có trường hợp nhầm dừng/đừng/dùng, thiếu động từ và lệnh ghép. Risk dùng OUT_OF_SCOPE làm nhãn chung để kiểm tra không gửi lệnh, không dùng độ đúng 32 lớp ở nhóm này.

Đây là câu viết tổng hợp, không dùng transcript cá nhân. Các biến thể lỗi lấy cảm hứng từ ca M1, chưa đo phân phối lỗi ASR thật. Không có trùng nguyên văn sau chuẩn hóa. Các biến thể vẫn có chung từ và cấu trúc, có câu thiếu tự nhiên. Tập [fresh](fresh.txt) viết trước khi huấn luyện, chỉ có ba câu mỗi nhãn, gồm 14 câu đánh dấu tham số sau dấu bằng. Tác giả đã biết lỗi v1. Tập này không thay thế kiểm thử người nói độc lập. Stress dùng lại câu test có thêm phủ định hoặc ghép cặp.

## So sánh trên PC

Windows, Ryzen 5 PRO 4650U, Python 3.11. So sánh dự đoán thô trước bộ lọc. Chạy lại cả hai model v1. Thời gian gồm chuẩn hóa, dự đoán từng câu sau nạp, 10 lượt mỗi câu. SVM dùng Python và trọng số float32, fastText dùng thư viện C++ qua Python. Không suy ra tốc độ tương đối trên xe.

| Model | Test 192 | Macro F1 | Fresh 96 | Stress đề xuất sai /203 | Risk đề xuất sai /18 | Test p95 µs |
|---|---:|---:|---:|---:|---:|---:|
| SVM v1 | 146 | 0,759 | 71 | 108 | 13 | 60,90 |
| fastText v1 | 136 | 0,708 | 69 | 159 | 11 | 11,20 |
| SVM v2 | 164 | 0,854 | 74 | 32 | 8 | 63,60 |
| fastText v2 | 163 | 0,848 | 86 | 30 | 6 | 12,51 |

SVM v2 chiếm 963.513 byte, fastText v2 chiếm 2.651.278 byte. SVM tăng 18 câu trên test cũ nhưng chỉ tăng 3 trên fresh. fastText v2 dẫn trên fresh và có ít đề xuất sai hơn trên stress. Chưa có cơ sở chọn một model để điều khiển thật.

[Cấu hình dev](validation.csv) · [Tổng hợp](summary.csv) · [Theo ý định](by-intent.csv) · [Từng câu](predictions.csv) · [SHA-256](manifest.csv)

SVM dùng TF-IDF từ đơn và cặp từ như v1, chọn C=4. fastText dùng dim 32, wordNgrams 2, 30 epoch. Chọn theo số đúng trên dev, ưu tiên cấu hình đầu khi hòa. Chọn ngưỡng chênh lệch hai điểm SVM cao nhất bằng cách tối đa hóa số đúng trừ 5 lần số sai trong các lệnh được giữ trên dev. Hệ số 5 là lựa chọn thử nghiệm. Ngưỡng 0,4 không phải xác suất. Khi kiểm tra xuất model, nhãn Python float32 khớp scikit-learn trên 13.405 dòng.

## Chạy lại

Chạy từ gốc repo bằng PowerShell 7. Cần uv, Python, JDK 17, bộ thư viện Gradle 8.11.1 trong bộ nhớ đệm wrapper, SDK 35 và Docker-Android theo [hướng dẫn](../../emulator/README.md). Chạy train sẽ ghi lại dữ liệu và model v2. Các tệp có hậu tố -first là ảnh chụp kết quả trước lần sửa quy tắc cuối.

~~~powershell
py intent/v2/predict_v2.py "mở google maps" "đừng mở nhạc"
uv run intent/v2/train.py
./tools/emulator-start.ps1
./intent/v2/android.ps1
py intent/v2/audit.py
~~~

Lệnh predict chỉ in nhãn thô. [Kotlin](IntentVi.kt) tách suy luận, trích tham số và lọc. [Chương trình đo](Bench.kt) dùng danh sách app mô phỏng. [Script Android](android.ps1) biên dịch Kotlin, chuyển sang DEX và chạy bằng app_process trong giả lập. Không cài APK hay yêu cầu quyền mic. Không sử dụng script này để nhắm vào box thật.

## Kết quả Android

Docker-Android 13 API 33 x86_64. Không có ADB tại đường dẫn BS12 đã cấu hình, chưa xác minh được transport ARM64. Không chạy thử xe, không đo ASR, wake word hay tác vụ ứng dụng thật. fastText chỉ đo trên PC.

| Luồng Kotlin | Nạp một lần | p50 | p95 | Khớp nhãn thô Python |
|---|---:|---:|---:|---:|
| SVM v1 | 4,74 ms | 30,88 µs | 139,45 µs | 509/509 |
| SVM v2 kèm quy tắc và tách tham số | 20,80 ms | 61,21 µs | 250,65 µs | 509/509 |

Đo 1.920 lượt trên 192 câu sau kiểm tra nhãn. Nạp v1 rồi v2 trong cùng tiến trình. PSS toàn tiến trình lần lượt 58.716 và 64.188 KiB, không dùng hiệu số làm RAM riêng của model. Không so trực tiếp chi phí model từ hai luồng khác nhau. [Thời gian](android-time.csv) · [Dự đoán](android.csv).

### Quyết định sau lọc SVM v2

Lần đầu còn 3/248 câu không được phép chạy bị đề xuất thành hành động. Sau khi xem các lỗi, bổ sung đối chiếu danh sách app, yêu cầu từ khóa cài đặt và kiểm tra xung đột giữa lệnh điều chỉnh tương đối với mức số cụ thể. Kết quả cuối là hồi quy trên cùng bộ, chưa có xác nhận độc lập. Không áp dụng bộ lọc này cho fastText.

| Nhóm | Lệnh hợp lệ | Đúng nhãn được giữ | Sai nhãn được giữ | Từ chối/hỏi lại | Lọt câu phải chặn |
|---|---:|---:|---:|---:|---:|
| test | 174 | 104 | 10 | 60 | 0/18 |
| fresh | 87 | 53 | 3 | 31 | 0/9 |
| stress | 0 | — | — | — | 0/203 |
| risk | 0 | — | — | — | 0/18 |

Trên 261 câu điều khiển, giữ 170 câu, trong đó 157 đúng nhãn (92,35% trong số giữ, 60,15% trên toàn bộ lệnh hợp lệ). Còn 13 nhãn sai, có cả nhầm hướng tăng/giảm. Tách đúng cả nhãn và giá trị cho 10/14 câu gán tham số. Chưa chấm tham số của các câu khác. Các quy tắc có thể chặn nhầm “không lời” hay câu hỏi có “đâu”. Chưa đủ điều kiện thực thi tự động. Cần kiểm tra độc lập trên giọng thật và firmware BS12, bổ sung dữ liệu tham số và lệnh gần âm, đối chiếu fastText có cùng lớp kiểm tra.

[Lần đầu](policy-first.csv) · [Hồi quy](policy.csv) · [Chi tiết lần đầu](android-first.csv) · [Thời gian lần đầu](android-time-first.csv)
