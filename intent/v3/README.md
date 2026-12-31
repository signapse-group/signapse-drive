# Signapse Drive Intent VI v3

**Chọn hybrid để tiếp tục thử nghiệm trong Lab.** Trên 512 câu, hybrid đúng 496 nhãn (96,88%). Trên 96 câu xác nhận cuối, hybrid đúng 91 (94,79%), fastText v3 và mix cùng đúng 93 (96,88%). Chưa xác nhận mục tiêu trên 95% cho toàn chuỗi từ giọng nói đến hành động đúng tham số. Không có lệnh nào được gửi sang ứng dụng hoặc thiết bị.

## Thử nghiệm

[20.259 câu học](train.csv) gồm 12.800 câu v2 và 7.459 câu thêm từ [mẫu mới](more.txt) với biến thể xưng hô, tên, số và cách diễn đạt. Dùng cùng tập cho hai model, không dùng transcript thật. Loại trùng nguyên câu sau chuẩn hóa. Các câu vẫn có thể chung cấu trúc. Đây là dữ liệu tổng hợp do cùng một tác giả tạo.

- Giữ nguyên bộ 96 dev để chọn C, số epoch và hệ số kết hợp. Không tính dev vào kết quả. [SVM](models/svm.json) dùng TF-IDF từ đơn và cặp từ, C=4. [fastText](models/fasttext.bin) dùng softmax, dim 32, wordNgrams 2, 10 epoch. [Kết quả chọn cấu hình](validation.csv).
- 512 câu gồm test v2 (192), fresh v2 (96), [holdout](holdout.txt) (128) và [confirm](confirm.txt) (96). Mỗi ý định có 16 câu. Các lỗi cũ đã biết khi thiết kế v3. Đã xem cả holdout trước khi thêm hybrid và kiểm tra đảo chiều. Vì vậy 416 câu đầu là hồi quy. Viết confirm sau khi khóa logic hybrid, không chỉnh theo 96 câu này. Mỗi lớp chỉ có 3 câu xác nhận. Chênh lệch hai câu chưa đủ để khẳng định ưu thế trên xe.
- Thêm 237 ca chỉ kiểm tra chặn lệnh gồm 203 stress, 18 risk và 16 safety mới. Tách khỏi mẫu số tính độ chính xác. Stress có liên hệ với test. Không xem đây là bằng chứng an toàn ngoài bộ mẫu.

## So sánh trên cùng đầu vào

Cột nhãn đo trước bộ lọc. Sau lọc, câu bị chặn vẫn nằm trong mẫu số 464 lệnh hợp lệ để tính tỷ lệ đáp ứng. Với agree, bất đồng bị tính là sai nhãn. Số sai sau lọc bao gồm cả lệnh lọt từ 48 câu âm tính trong 512 câu. Không gộp 237 ca chặn riêng.

| Cấu hình | Nhãn đúng /512 | Xác nhận /96 | Giữ đúng /464 | Giữ sai | Hoãn lệnh hợp lệ |
|---|---:|---:|---:|---:|---:|
| SVM v2 | 429 | 80 | 292 | 17 | 155 |
| fastText v2 | 445 | 81 | 328 | 25 | 112 |
| SVM v3 | 474 | 89 | 324 | 8 | 132 |
| fastText v3 | 484 | 93 | 342 | 9 | 113 |
| Cùng nhãn (agree) | 463 | 89 | 328 | 6 | 130 |
| So biên điểm (mix) | 485 | 93 | 340 | 9 | 115 |
| Chuyển model (route) | 486 | 92 | 343 | 8 | 113 |
| Quy tắc + SVM | 490 | 88 | 317 | 1 | 146 |
| Quy tắc + fastText | 493 | 89 | 335 | 2 | 127 |
| Quy tắc + mix | 493 | 89 | 333 | 2 | 129 |
| Hybrid | **496** | 91 | 333 | **0** | 131 |

[Đầy đủ các chỉ số](summary.csv) · [Dự đoán Kotlin từng câu](android.csv) · [Lỗi nhãn và tham số](errors.csv) · [Thời gian Android](android-time.csv).

Hybrid chặn 285/285 ca cần chặn trong các tập ngoài dev. Trong 464 lệnh hợp lệ, giữ 333 đúng nhãn (71,77%), hoãn 131. Có 45/46 trường hợp gán tham số đúng cả nhãn và giá trị sau lọc. Không thể suy ra 333 hành động hoàn toàn chính xác vì phần lớn câu chưa gán tham số. Trên dev, hybrid vẫn giữ 3 nhãn sai. Cần thêm dữ liệu từ người nói độc lập, câu ghép và tiếng ồn cabin trước khi xét triển khai.

## Cách phối hợp

- Biên điểm là chênh lệch giữa hai nhãn đứng đầu của mỗi model. SVM dùng điểm quyết định, fastText dùng xác suất. Hai thang khác nhau. Mix nhân biên SVM với 0,25 được chọn trên dev. Khi khác nhãn, chọn bên lớn hơn và dùng hiệu hai biên làm điểm giữ lệnh. Khi trùng, dùng biên lớn hơn. Đây là kinh nghiệm thực nghiệm, không phải xác suất đã hiệu chỉnh.
- Route ưu tiên fastText, chỉ chuyển sang SVM khi bất đồng, biên fastText dưới 0,5 và SVM từ 0,4. Agree yêu cầu đồng thuận. Ba biến thể rules áp dụng cùng bộ quy tắc tiếng Việt có thứ tự, đưa điểm về 0 nếu quy tắc sửa nhãn.
- Hybrid giữ nhãn đồng thuận có biên fastText từ 0,6. Nếu khác, dùng gợi ý ngôn ngữ khi có, còn lại theo mix. Chặn khi bằng chứng mâu thuẫn, gồm tăng/giảm và khôi phục âm thanh. Mọi nhánh áp dụng [Policy v2](../v2/IntentVi.kt) với ngưỡng 0,4. Ngưỡng giống nhau chỉ để đối chiếu, chưa tối ưu riêng fastText. Các bộ lọc có thể chặn nhầm, ví dụ từ “không” trong “nhạc không lời”.
- Nếu ưu tiên ít từ chối và tốc độ, giữ fastText v3 làm đối chứng. Nếu ưu tiên hạn chế sai hành động, dùng hybrid trong Lab, hỏi lại khi không có quyết định. Chưa bật điều khiển.

## Chạy lại

Chạy PowerShell 7 tại gốc repo. Cần Python, uv, JDK 17, Gradle wrapper 8.11.1 đã tải trong cache, Android SDK 35 và [Docker-Android](../../emulator/README.md). Hai lệnh đầu ghi lại model v3 và tệp xuất. Giữ nguyên v2.

~~~powershell
uv run intent/v3/train.py
uv run intent/v3/export.py
./tools/emulator-start.ps1
./intent/v3/android.ps1
py intent/v3/audit.py
~~~

[IntentV3 trong Fusion.kt](Fusion.kt) dùng chung [IntentVi.kt](../v2/IntentVi.kt). Truyền thư mục models chứa svm.json, svm.f32, ft.json, ft.f32 và tập tên app chuẩn hóa vào IntentV3. Gọi evaluate(text) để nhận Candidate cùng Decision. Chỉ Decision có thông tin từ chối. Bốn tệp chạy offline có tổng 3.849.724 byte. Không cần đóng gói fasttext.bin cho Kotlin. [SHA-256](manifest.csv).

[Bench.kt](Bench.kt) chạy DEX qua app_process trên Docker-Android 13 API 33 x86_64, danh sách ứng dụng giả lập. So với Python trên 845 câu cho mỗi model của hai phiên bản, yêu cầu trùng nhãn và lệch biên fastText dưới 0,0001. Đo 5 lượt × 192 câu sau nạp, gồm chuẩn hóa và lọc. Các nhánh chạy tuần tự nên tải máy và JIT có thể ảnh hưởng. Không có transport BS12 đã xác minh, chưa đo ARM64, RAM riêng, thu âm, nhận dạng hay wake word. Không sửa APK.
