# TinyASR VI tinh chỉnh và R4 V8 trên PC

31/12/2026 · [Bảng đối chiếu 153 nhóm và lô](M1-v8-tinyasr-fit.csv) · [Đối chứng gốc](M1-v8-stock-pc.md) · [Phương pháp chấm, runtime và giấy phép](M1-v8-tinyasr-pc.md)

**Giữ R4 V8 làm đối chứng cho ứng dụng.** TinyASR sau tinh chỉnh chép đúng nhiều hơn 119 lệnh, nhưng có thêm 233 mẫu âm tính bị chép thành lệnh nhạc. Cần giảm lỗi này trước khi cân nhắc dùng cho điều khiển. Chưa chạy Intent VI, kiểm âm, KWS hay điều phối ứng dụng.

## Kết quả

| Chỉ số | TinyASR gốc | TinyASR tinh chỉnh | R4 gốc | R4 V8 tinh chỉnh |
|---|---:|---:|---:|---:|
| Khớp toàn câu trên 4.959 lượt | 2.666 | 3.698 | 3.141 | 3.513 |
| Khớp trên 1.269 lệnh | 459 | 1.009 | 684 | 890 |
| WER trên 3.394 từ của lệnh | 51,56% | 26,16% | 35,71% | 26,84% |
| Lệnh có kết quả rỗng | 244 | 160 | 0 | 0 |
| Khớp mở/tắt nhạc trên 941 lệnh | 357 | 894 | 558 | 754 |
| Khớp 328 lệnh còn lại | 102 | 115 | 126 | 136 |
| Chép mẫu âm tính thành mở/tắt trên 3.655 lượt | 4 | 274 | 27 | 41 |

TinyASR dùng API file beam 4, có Silero VAD. R4 dùng beam 16 trên WAV trực tiếp. Cả hai giữ nguyên cấu hình trước và sau tinh chỉnh. R4 gốc beam 4 cũng có trong CSV. Chênh lệch là của các cấu hình đang thử. Bộ hồi quy có nhiều biến thể cùng nguồn và 74,2% lệnh là mở/tắt nhạc.

| Nhóm | N | TinyASR tinh chỉnh | R4 V8 |
|---|---:|---:|---:|
| Mở nhạc | 440 | 425 | 369 |
| Tắt nhạc | 501 | 469 | 385 |
| Nhạc khác | 96 | 27 | 39 |
| Điều hướng | 139 | 60 | 70 |
| Ứng dụng | 75 | 11 | 9 |
| Âm lượng | 18 | 17 | 18 |
| FILE | 1.189 | 976 | 854 |
| WAKE gồm từ gọi | 80 | 33 | 36 |
| Gốc theo nhãn V8 | 736 | 576 | 529 |
| Nhiễu 10 dB | 341 | 254 | 195 |
| Nhạc nền 10 dB | 96 | 89 | 87 |
| Nhạc nền 0 dB | 96 | 90 | 79 |

Các nhóm giao nhau. Trong 1.269 lệnh, chỉ TinyASR tinh chỉnh khớp 166 câu, chỉ R4 V8 khớp 47, cả hai khớp 843, cùng sai 213. Trên 322 lượt Android từng ghi lỗi từ, TinyASR tinh chỉnh khớp 145, R4 V8 khớp 9 khi chấm cả WAV. Không suy từ số này ra số hành động được phục hồi.

**Kiểm tra âm tính.** TinyASR tinh chỉnh chép thành mở nhạc 113 lần và tắt nhạc 161 lần. Trong 247 mẫu âm tính có từ phủ định theo bộ lọc, 5 lượt thành mở nhạc, R4 V8 có 0. Một lệnh ứng dụng cũng thành mở nhạc. Không đảo trực tiếp hai lệnh mở/tắt trên 941 lượt. Yêu cầu hai model đồng thuận vẫn giữ 40/41 lỗi chép nhầm của R4 và chỉ giữ 734/754 câu mở/tắt R4 chép đúng. Đây là lỗi ở văn bản, chưa phải số hành động sai. 148/160 lệnh TinyASR trả rỗng thuộc nhóm ngoài mở/tắt.

## Huấn luyện cục bộ

- Tái sử dụng [corpus và contrasts của R4](../tools/m1_r4/adapt.py) theo [V6](../tools/m1_r4/v6.py). VKYC gồm 366 bản thu từ 35 mã người nói để học và 89 bản từ 3 mã khác để chọn trọng số, loại 176 mã của bộ R. Tạo hai cách căn chỉnh, đệm đầu 100 ms nếu câu tối đa 2 giây và phiên bản đệm 200 ms cho mọi câu. Thêm 144 lượt tổng hợp Piper từ cùng 36 câu cạnh tranh và 4 tốc độ. Khi tái tạo có 119 chuỗi PCM16 khác nhau, giữ nguyên số lượt của công thức R4. Không khẳng định các WAV tổng hợp giống từng byte với lượt R4 trước. Kiểm SHA-256 PCM16 trên cả 4.959 lượt V8 không thấy bản trùng nguyên vẹn với 366, 89 hoặc 144 lượt trên. Kiểm tra này không loại được các phiên bản biến đổi hay trùng trong tiền huấn luyện.
- TinyASR tại commit c2e03f26442ab2e4b9e14c3919a85eede2f86d84. Giữ nguyên encoder, decoder, nhánh thời lượng, bias, thang lượng tử và VAD. Chỉ cập nhật ba hàng INT8 625, 1822, 1688 của joiner.output_linear.weight. Token hóa theo mảnh khớp dài nhất, dùng trạng thái decoder theo nhãn. DLL nghiên cứu chỉ xuất đặc trưng. Lượt thăm dò theo căn chỉnh RNN-T của R4 không được dùng chấm V8. Bản chọn dùng forward-backward theo token và thời lượng 0–4 của TinyASR, không cho blank thời lượng 0, kiểm gradient bằng sai phân hữu hạn.
- Cập nhật 32 vòng toàn tập, Adam với gradient xuyên qua phép làm tròn, bước 0,0025, beta 0,85 và 0,97. Hai cách đệm có trọng số 0,5 mỗi cách, nhóm cạnh tranh 0,55, hệ số gradient L2 0,15. Chọn theo giá trị lớn hơn giữa hai loss phát triển, yêu cầu cả hai và loss cạnh tranh không kém bản gốc. Chọn vòng 32 trước khi chạy V8. Loss lần lượt giảm từ 2,709 / 2,591 / 20,106 còn 1,742 / 1,692 / 14,672. Nhóm cạnh tranh tham gia học nên không phải kiểm tra độc lập. Cách tối ưu khác R4, chưa so ngân sách huấn luyện tương đương.
- Kiểm 1.515 byte thay đổi trong đúng ba hàng sau giải nén. Model ngoài Git tại %LOCALAPPDATA%/BS12-Tools/drive-lab/tiny-v8/fit1/vi-tdt.tzf.gz, SHA-256 887e95d94c0797a2269ea2ea148ebb9969a6e94684c8a1acb4ff675d1a23dce5. Mã cục bộ trong fit1 gồm features.py, tdt.c, tdt_train.py và chosen.json. Dùng replaytdt.py cùng DLL gốc để chạy lại TinyASR tinh chỉnh. Ghép kết quả cũ của ba đối chứng theo lô và ID, kiểm đầu vào đủ 66 ZIP, đối chiếu các cột chung trên 153 dòng. Bốn tiến trình chạy từng phần trên PC, không đo tốc độ hay bộ nhớ BS12.
- CSV dùng tinyFit cho TinyASR tinh chỉnh, tiny cho TinyASR gốc, v8beam cho R4 V8, base4 và base16 cho R4 gốc. Cột OnlyVs đếm số câu chỉ bên trái khớp. Đề xuất kiểm soát lỗi trên mẫu âm tính độc lập khi chọn trọng số, sau đó chạy cùng Intent VI và kiểm âm trên người nói mới trước khi tích hợp.
