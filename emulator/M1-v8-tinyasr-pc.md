# TinyASR và Cabin R4 trên cùng WAV V8

**Giữ R4 beam 16 làm đối chứng.** TinyASR không đạt độ khớp của R4 trên lệnh ngắn. Dùng TinyASR để buộc xác nhận mọi lệnh mở/tắt sẽ bỏ sót quá nhiều câu. Đây là phép thử chép lời, chưa đo hành động, độ trễ hay RAM trên BS12.

[CSV theo tập và theo lô](M1-v8-tinyasr-pc.csv) · [Lô V8](M1-v8-android.csv) · [Phân loại lỗi Android](M1-v8-causes.csv) · [Nhãn nhóm](M1-reference-r.csv)

## Kết quả trên Windows x64, 31/12/2026

Đếm khớp nguyên câu sau chuẩn hóa. Các nhóm bên dưới có giao nhau. WER càng thấp càng tốt.

| Tập | N | R4 greedy | R4 beam 16 | TinyASR beam 4 |
|---|---:|---:|---:|---:|
| Tất cả | 4.959 | 3.473 | 3.513 | 2.666 |
| Lệnh thực hiện ngay | 1.269 | 885 (69,7%) | 890 (70,1%) | 459 (36,2%) |
| WER lệnh, 3.394 từ | | 27,20% | 26,84% | 51,56% |
| Lệnh FILE | 1.189 | 849 | 854 | 426 |
| Lệnh WAKE, gồm cả từ gọi | 80 | 36 | 36 | 33 |
| Mở nhạc | 440 | 367 | 369 | 187 |
| Tắt nhạc | 501 | 385 | 385 | 170 |
| Nhạc khác | 96 | 37 | 39 | 24 |
| Điều hướng | 139 | 70 | 70 | 61 |
| Mở ứng dụng | 75 | 8 | 9 | 0 |
| Âm lượng | 18 | 18 | 18 | 17 |
| Gốc theo nhãn V8 | 736 | 522 | 529 | 288 |
| Nhiễu 10 dB | 341 | 199 | 195 | 92 |
| Nhạc nền 10 dB | 96 | 86 | 87 | 45 |
| Nhạc nền 0 dB | 96 | 78 | 79 | 34 |
| Cần xác nhận hoặc xung đột | 35 | 8 | 8 | 13 |
| Âm tính | 3.655 | 2.580 | 2.615 | 2.194 |
| Âm tính chứa từ phủ định theo bộ lọc | 247 | 133 | 142 | 110 |

**Theo cặp.** Trong 1.269 lệnh, 451 câu cả beam 16 và TinyASR cùng khớp, 439 chỉ beam 16, 8 chỉ TinyASR, 371 cùng sai. So với greedy, TinyASR thắng 8 và thua 434. Beam 16 hơn greedy 11 câu và mất 6 câu. Riêng 322 lượt từng được Android V8 xếp lỗi từ, TinyASR khớp 6, beam 16 khớp 9, greedy khớp 11. Không câu nào trong 6 câu này khớp ở hai bản R4. TinyASR trả rỗng 164/322. Trong 681 lượt Android từng xử lý đúng, beam 16 khớp 658 và TinyASR khớp 364. Không cộng các số PC vào 681 để dự báo hiệu quả thực thi.

**Lệnh nhạc.** Không engine nào chép nguyên câu mở thành tắt hoặc ngược lại trong 941 lệnh. Trên 3.655 mẫu âm tính, số bản chép trùng đúng hai cụm mở/tắt lần lượt là 36/3 với greedy, 38/3 với beam 16, 3/1 với TinyASR. Không trường hợp nào thuộc 247 mẫu có từ không, đừng, chớ hoặc khỏi. Đây là lọc theo từ, không bao quát mọi phủ định. Các bản chép này chưa qua Intent VI hay bộ kiểm âm. Nếu yêu cầu cả hai engine cùng chép đúng cụm lệnh, chỉ còn 2/41 bản chép nhầm của beam 16, nhưng cũng chỉ còn 353/754 bản chép đúng (184 mở, 169 tắt). Chưa có lý do dùng TinyASR làm điều kiện bắt buộc.

**Kết quả rỗng và biên câu.** Trên 1.269 lệnh, greedy rỗng 12, beam 16 rỗng 0 và TinyASR rỗng 244 (208 FILE, 36 WAKE). Riêng nhóm field-* chiếm 141/244. Bỏ toàn bộ field-*, beam 16 vẫn khớp 851/1.077 so với TinyASR 439/1.077. Ngay trên 1.025 lệnh TinyASR có văn bản, beam 16 khớp 847 và TinyASR 459. Trong các câu sai có văn bản, đếm trường hợp chỉ thiếu đúng một từ đầu hoặc cuối, giữ nguyên toàn bộ phần còn lại. Greedy thiếu đầu/cuối 4/14 trên 372 câu, beam 16 là 2/2 trên 379, TinyASR là 0/0 trên 566. TinyASR khác từ đầu ở 350 và khác từ cuối ở 440 câu, có giao nhau. Đã phát lại các lỗi không rỗng của greedy và TinyASR để đối chiếu số lỗi. Chưa xác định nguyên nhân mất âm hay tác động riêng của VAD.

## Cách đo và giới hạn

- AMD Ryzen 5 PRO 4650U, Python 3.12.13, Sherpa-ONNX 1.13.8. Cả ba nhận toàn WAV 16 kHz mono float32, một luồng mỗi bộ giải mã, không gợi ý, không thêm đệm. Greedy và TinyASR có chạy đồng thời, TinyASR chia lô theo tiến trình. Beam 16 chạy lượt sau riêng. Không so tốc độ hay bộ nhớ.
- Kiểm SHA-256 đủ 66 ZIP theo inputSha V8 và nhãn R. Ghép theo fixture và caseId, bỏ hai mẫu đăng ký đầu mỗi lô WAKE. 57 lô FILE, 9 WAKE. Chấm cả câu gọi trong WAKE, không chạy KWS. Chuyển chữ thường, NFC, tách bằng regex Python `\w+`, giữ dấu tiếng Việt. WER là tổng khoảng cách Levenshtein theo từ chia tổng số từ chuẩn. Không chuẩn hóa đồng nghĩa, số hay tên ứng dụng. Các biến thể lặp lại và dữ liệu phát triển không đại diện cho người lái mới.
- R4 nhận trực tiếp waveform, không có VAD ngoài. Dùng Extended ONNX cùng joiner tinh chỉnh từ snapshot v8graph, APK tham chiếu bắt đầu DA8F4572. So greedy_search và modified_beam_search với max_active_paths=16 như DriveVoice.kt. Không chạy lại bước cắt câu, thử lại, xác minh âm học và điều phối của Android.
- [TinyASR tại commit c2e03f26442ab2e4b9e14c3919a85eede2f86d84](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84) build Rust release Windows GNU, c-api, cdylib. Giải nén vi.tzf.gz, tinyasr_load với Silero, tinyasr_file_new ngôn ngữ vi, beam 4, push toàn WAV, finish, đọc đến hết và nối các trường text bằng khoảng trắng. API file có VAD nội bộ. [README tại commit](https://github.com/dkaraush/tinyasr/blob/c2e03f26442ab2e4b9e14c3919a85eede2f86d84/README.md#license) ghi Apache-2.0 cho thư viện và model, Silero VAD MIT. Chưa duyệt phân phối.
- Trong CSV, exact là số câu khớp, err là tổng lỗi từ, empty là số bản chép rỗng. unexpectedPlay/Stop đếm bản chép đúng cụm lệnh ngoài nhóm tương ứng. OnlyVs so khớp riêng từng cặp. all/ gồm mọi mẫu, cmd/ chỉ gồm lệnh thực hiện ngay. Các hàng V8- dùng nguyên nhân cũ trên Android để chia nhóm.

### SHA-256 tệp thực dùng

~~~text
349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734  r4-extended.onnx
9d4615fce4777dc7a225f266c5b3ec992706c12c35c4cecc28d67ec54ce22cc7  r4-decoder.onnx
897ee6432fe6118f3ed4aaebb51a455701540829939e38ccce5a8a7ed5947216  r4-joiner.onnx
f536d03c2e95ebd2930cf0abec88e823bd17d3c1933da7ae6a82db3b80605e15  tokens.txt
3181dd5e2382c447fb09e204b90dd43f5cf93d44dab32ee20bb2b162cee139bb  vi.tzf.gz
2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f  silero_vad.onnx
~~~

## Vòng tiếp theo đề xuất

Chấm hai đầu ra qua cùng Intent VI và bộ kiểm âm trên người nói mới, đo riêng lỗi tham số, hành động sai và bỏ sót. So VAD trên cùng đoạn nói có mốc chuẩn. Nếu thử TinyASR xác minh riêng câu nhạc mơ hồ, đo lại mức bỏ sót, RAM và độ trễ trên ARM64 trước khi quyết định. Chưa tích hợp vào ứng dụng.

