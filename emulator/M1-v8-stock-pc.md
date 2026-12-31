# R4 gốc và TinyASR gốc trên bộ V8

Ngày 31/12/2026, PC Windows x64. [CSV theo lô](M1-v8-stock-pc.csv) · [Thử nghiệm trước với R4 tinh chỉnh](M1-v8-tinyasr-pc.md) · [Danh sách 66 lô](M1-v8-android.csv)

**Ở beam 4, R4 gốc khớp thêm 224/1.269 lệnh so với TinyASR gốc.** Trong 224 câu chênh lệch ròng, 202 đến từ hai lệnh mở/tắt nhạc. Khớp ở đây là khớp toàn câu sau chuẩn hóa. Không đo thực thi qua Intent VI.

| Cấu hình | Khớp trên 4.959 | Khớp trên 1.269 lệnh | WER lệnh | Rỗng trên lệnh | Âm tính chép thành mở/tắt |
|---|---:|---:|---:|---:|---:|
| TinyASR file beam 4 | 2.666 | 459 (36,2%) | 51,56% | 244 | 3 + 1 |
| R4 gốc greedy | 3.105 | 670 (52,8%) | 36,77% | 13 | 28 + 1 |
| R4 gốc beam 4 | 3.140 | 683 (53,8%) | 36,06% | 0 | 26 + 1 |
| R4 gốc beam 16 | 3.141 | 684 (53,9%) | 35,71% | 0 | 26 + 1 |
| R4 V8 beam 16 đã tinh chỉnh | 3.513 | 890 (70,1%) | 26,84% | 0 | 38 + 3 |

## So sánh ở beam 4

| Nhóm | N | R4 gốc | TinyASR |
|---|---:|---:|---:|
| FILE | 1.189 | 647 | 426 |
| WAKE, tính cả từ gọi | 80 | 36 | 33 |
| Mở nhạc | 440 | 297 | 187 |
| Tắt nhạc | 501 | 262 | 170 |
| Nhạc khác | 96 | 31 | 24 |
| Điều hướng | 139 | 70 | 61 |
| Ứng dụng | 75 | 5 | 0 |
| Âm lượng | 18 | 18 | 17 |
| Gốc theo phân loại V8 | 736 | 415 | 288 |
| Nhiễu 10 dB | 341 | 153 | 92 |
| Nhạc nền 10 dB | 96 | 61 | 45 |
| Nhạc nền 0 dB | 96 | 54 | 34 |

Theo cặp, 417 câu cùng đúng, 266 chỉ R4 đúng, 42 chỉ TinyASR đúng, 544 cùng sai. Bỏ hai lệnh nhạc ngắn, R4 đạt 124/328 (37,8%), TinyASR 102/328 (31,1%). Trên 1.025 lệnh TinyASR trả về văn bản, R4 khớp 654 và TinyASR 459. Trên 3.655 mẫu âm tính, TinyASR ít chép nhầm thành đúng hai cụm lệnh hơn nhưng cũng trả rỗng 267 lần, R4 beam 4 rỗng 10 lần. Chưa đo tỷ lệ thực thi nhầm. Không ghi nhận đảo mở thành tắt hay ngược lại theo phép khớp nguyên câu trên 941 lệnh.

## Tách ảnh hưởng tinh chỉnh

Giữ beam 16 và joiner gốc, đổi encoder gốc sang Extended ONNX trên 1.269 lệnh. Kết quả khớp cùng 684 câu, cùng 1.212 lỗi từ. Sau đó so với kết quả dùng cùng Extended và joiner V6 của V8. Có 206 câu mới khớp và không mất câu nào từng khớp. Trong đó 128 câu tắt, 68 câu mở, 6 câu nhạc khác và 4 câu mở ứng dụng. Phần tăng này chiếm 206/431 câu chênh lệch ở lần so với TinyASR trước. Chưa có thử nghiệm tinh chỉnh tương đương cho TinyASR.

## Cách chạy và giới hạn

- Chạy mới ba cấu hình R4 gốc, dùng trực tiếp bốn tệp trong cabin-r4 đối chiếu [SHA-256](../app/src/main/assets/r4.sha256), encoder 0b5d6249 và joiner 757c0432. Sherpa-ONNX 1.13.8, greedy_search hoặc modified_beam_search với max_active_paths 4 và 16. Một luồng mỗi engine, nhiều tiến trình, không so thời gian hay bộ nhớ. Chạy riêng thêm 1.269 lệnh với Extended và joiner gốc.
- Dùng lại kết quả TinyASR VI chưa tinh chỉnh và R4 V8 từ [lượt trước](M1-v8-tinyasr-pc.md), cùng mã phiên bản, checksum và cách chuẩn hóa như báo cáo đó. Đối chiếu SHA-256 từng ZIP với V8 và bộ nhãn R. Ghép đủ theo fixture và caseId, kiểm nhóm, route, điều kiện, thời lượng và số từ. Kiểm lại đủ 153 hàng tổng hợp TinyASR và R4 V8. Không đưa audio hay transcript vào Git.
- Cùng WAV 16 kHz mono, không gợi ý hay đệm. TinyASR dùng API file có Silero VAD, R4 nhận trực tiếp toàn WAV. Beam 4 chỉ là cùng giá trị tham số, không đảm bảo hai thuật toán có chi phí hay xử lý âm thanh giống nhau. Chưa tách tác động của VAD. Không suy ra năng lực tiếng Việt nói chung, hiệu năng BS12 hoặc kết quả sau fine-tune từ bộ hồi quy nhiều câu lặp này.
- CSV dùng baseG, base4 và base16 cho R4 gốc, tiny cho TinyASR, v8beam cho R4 V8, ext16 cho đối chứng encoder. Cột OnlyVs đếm câu chỉ phía trước khớp. Các cột đối chứng để trống ở nhóm có mẫu ngoài 1.269 lệnh. Các tập con có giao nhau.
