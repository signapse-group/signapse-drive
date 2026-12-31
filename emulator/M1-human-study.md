# M1 · Huấn luyện bằng giọng thật sau R

Mục tiêu là nhận thêm câu đúng của người nói ngoài tập học và giữ 0 hành động hoặc đánh thức nhầm trên từng bộ kiểm tra. Tài sản học, bản thu, mã người nói và kết quả từng câu ở ngoài Git. Chưa phê duyệt phân phối. Mọi phép đo trong trang này tách khỏi ứng dụng đang chạy và khỏi nghiệm thu trên BS12.

## Ba cách cải thiện ASR

1. **Đổi trọng số từ khi giải mã.** [Thử nghiệm](../tools/r4_context_probe.py) dùng R4 Extended trên PC, beam 16, cùng đệm đầu, không VAD hay Intent VI. Gợi ý cả cụm nhạc, cụm cạnh tranh và phủ định. Trên [hai lô off](M1-r-context.csv), số lần chép đúng tăng 43 → 48/64. Trên hai lô dừng, 72 → 82/179. Trên 352 lượt âm tính tổng hợp của pairs, pairs-noise, negative và challenge, số lần chép thành một trong ba cụm nhạc tăng 33 → 38. Có 9 ca sai mới, cho dù tổng chỉ tăng 5. Không dùng gợi ý để tự chấp nhận lệnh.
2. **Học có giám sát.** [Mã huấn luyện và số liệu PC](../tools/m1_r4/README.md) dùng 366 bản ghi VKYC của 35 mã, chọn epoch trên 89 bản ghi của 3 mã. Loại 176 mã của R. Cố định encoder, decoder và tokenizer. Tối ưu ba cột trọng số đầu ra của joiner và ba hệ số chệch rồi xuất lại trên lưới INT8 của R4. Không huấn luyện lại toàn bộ ASR. V1 chỉ học giọng thật. V2 thêm 144 câu tổng hợp cạnh tranh. V3 giảm một nửa mức thay đổi V2 rồi làm tròn.
3. **Kiểm tra âm thanh.** [Mạng kiểm tra mới](../tools/m1_music/README.md) có 10.136 lượt học và 7.951 lượt chấm lại trên PC. Trên 160 lệnh có nhạc nền 10 dB, số lần điểm âm học hỗ trợ đúng tăng 60 → 117. Nhưng tín hiệu nhầm trên 2.132 lượt tắt thiết bị khác tăng 279 → 421. Loại mạng này. Bản thử Android tiếp tục dùng hai bộ kiểm tra đã ghim của R.

**Điểm chặn.** Trong [lần thử Android V2](M1-r4-v2-android.csv), đúng ngay 44/64 lệnh tắt, nhưng [mã 27 và 49](M1-r4-v2-diff.csv) của challenge-noise dẫn đến hành động mô phỏng sai. Cả hai lượt đều qua VAD, hai lần giải mã đồng ý và bộ kiểm tra âm thanh không phủ quyết. Dừng V2. Những câu đã dùng phát hiện lỗi này chỉ còn là hồi quy. Không xem việc qua lại chúng là kiểm chứng trên dữ liệu mới.

## Kết quả V3 trên Docker

**Giữ V3 làm ứng viên cho chạm để nói. Không thay R trong ứng dụng.** Android 13 API 33 x86_64, R4 Extended một luồng, BACKGROUND cho lệnh và PREFIX cho từ gọi trên tệp rời. Joiner V3 có SHA-256 `31a2470836e4fe3b510fe745dac8380e7c19da3c62ddc1ff66973e9ff7f41887`. APK đo riêng có SHA-256 `068da605b6578447868a5941e75bc30540aee496d567ebdced9f4441ef41a6ad`. Không thay VAD, Hybrid v3 hoặc hai mạng kiểm tra lệnh nhạc so với R. Đã gỡ hai package đo riêng sau khi xác minh đúng mã băm. Không gỡ ứng dụng Drive.

| [Đối chiếu từng ca](M1-r4-v3-diff.csv) | R | V3 |
|---|---:|---:|
| Lệnh đúng ngay trên 1.304 lượt có đáp án hành động | 535 | 609 |
| Tắt nhạc trên 160 mã người nói, bản gốc test1–3, off1–2, unseen1–3 | 81 | 95 |
| Tắt nhạc trên 48 bản thêm nhiễu 10 dB của unseen | 16 | 23 |
| Mở nhạc, 96 bản gốc test và unseen | 63 | 65 |
| Mở nhạc, 48 bản thêm nhiễu | 31 | 32 |
| Hỏi thừa trên 1.269 lượt có thể làm ngay | 66 | 63 |
| Hỏi trên 3.655 lượt không cho phép hành động | 50 | 60 |
| Hỏi khi bắt buộc xác nhận, 26 lượt | 6 | 8 |

[66 lô](M1-r4-v3-android.csv) thêm 74 ca đúng, không mất ca đúng nào, không sai hành động, sai tham số, bỏ xác nhận, quá hạn hay đánh thức nhầm. So với R có 14/215 nhóm cảnh báo tăng hỏi thừa, so với L có 12. Không cộng hai lần chấm. Không coi 4.959 lượt là số người độc lập. Ở tầng PC trước xác minh, số lần chép nhầm câu tổng hợp thành lệnh nhạc tăng từ 35 lên 59/544. Không bỏ bộ lọc hoặc dùng ASR trực tiếp để thực thi.

- [Lần thu thứ tư](M1-r4-v3-fourth.csv) trên 32 người, tắt nhạc đúng 18/32 gốc, 6/32 khi nhạc 10 dB, 6/32 khi nhạc 0 dB. Có 0/384 hành động trên câu âm tính đi kèm.
- [Dừng nhạc](M1-r4-v3-room.csv) chép đúng và hỏi 81/179 bản gốc, 24/179 bản nhiễu, 36/179 khi có nhạc 10 dB và 8/179 ở 0 dB. Không tự thực hiện trên 716 lượt. 2.132 lượt tắt thiết bị khác có 0 hành động và 93 lần hỏi.
- [VN-SLU trên tệp rời](M1-r4-v3-vnslu.csv) giữ 27/56 khi yên, 20/56 có nhiễu, 0/200 báo nhầm trong phần kiểm tra. Tách khỏi thử nghiệm liên tục trên PC dưới đây. Chưa ghép V3 và bộ dò mới thành một hệ thống. Không dùng bài tải hai giờ của P làm số đo V3.

## Wake word

Mạng [tích chập thời gian](../tools/m1_wake/README.md) học 7.952 cửa sổ gồm tăng cường từ 56 câu gọi thật, câu cạnh tranh, âm tính và giọng tổng hợp. Trên bốn luồng VN-SLU chấm riêng, số nhận đúng tăng từ 24 lên 33/56 khi yên và 19 lên 25/56 khi nhiễu. R chạy Android, bản mới chạy PC. Các tệp đã khớp mã băm, chưa xác minh tách theo người. Không so trực tiếp tốc độ hai môi trường.

- [Lần đầu](../tools/m1_wake/dev.csv) có 5 báo nhầm trên nhóm phát triển. [Bản sửa](../tools/m1_wake/onset.csv) yêu cầu hai cửa sổ liền nhau đạt 0,97, đủ yên trước tiếng gọi và hai lần ASR xác minh với 1,5 giây âm trước.
- [Kiểm tra 33 luồng](../tools/m1_wake/check.csv) ghi 0 báo nhầm trên 8 giờ FLEURS, 200 lượt âm tính giọng thật, nhóm gần âm, stress, nhạc riêng và TTS. Chỉ 29 ứng viên FLEURS cần xác minh. Không đồng nhất số lần xác minh với số lần nạp model. Không thể đảm bảo 0 ngoài bộ thử.
- Độ nhạy giảm ở Piper clean2 từ 99 xuống 36/100 và lượt gọi xen TTS từ 48 xuống 0/50. [Rút ngắn âm trước xuống 800 ms](M1-wake-short-rejected.csv) cứu được một số câu nhưng phát sinh 1 báo nhầm ở stress. Loại biến thể ngắn. Chưa thay đường đánh thức của R hoặc ghép hai đường rồi cộng điểm.
- [Xuất ONNX](../tools/export_wake.py) từ tệp NPZ đã ghim. [Đối chiếu](M1-wake-onnx.csv) với ONNX Runtime CPU trên 31.936 cửa sổ giọng thật, sai lệch xác suất tối đa dưới 0,000003 và không đổi quyết định đề xuất. Tệp 74.869 byte nhận tensor công suất mel [N,64,24]. Vẫn cần tiền xử lý, khóa TTS, loại lặp và ASR kép. Không gọi hành động trực tiếp từ tensor đầu ra.

## Cách kiểm chứng

Chạy các script PC trong môi trường riêng ghi ở từng thư mục. Tệp dữ liệu ở ngoài checkout. Xuất model bằng Python có NumPy, ONNX và ONNX Runtime. Không ghi đè các lượt đã chạy.

~~~powershell
& $python tools/r4_context_probe.py $lab vkyc/dev pairs/eval negative/eval challenge/eval vkyc/off1 vkyc/off2 room/pause1 room/pause2 vkyc/unseen1 vkyc/unseen2 vkyc/unseen3 vkyc/noise1 vkyc/noise2 vkyc/noise3 pairs-noise/eval
& $python tools/export_wake.py $lab fc3cef66d8df9b2dc76a11016e723b38654b1d87bf4fb424973ec708ba265563
~~~

[Runner Android](../tools/m1-joiner.ps1) dành cho máy nghiên cứu Windows đã có Docker, Gradle cache, SDK, JDK và model R. Dùng thư mục build riêng, package riêng theo băm, chỉ có LabActivity, không cấp quyền micro. Cờ `-Build` cho lần đầu. Các lượt sau dùng cùng băm và `-Resume`. Khi ứng dụng cần Docker, nhả khóa giữa các lô. Không đặt kết quả vào hồ sơ chạy M2. [Bộ so](../tools/m1_gate.py) yêu cầu cùng APK cho hai đường, so 66 lô với cả [L](M1-baseline.csv) và [R](M1-reference-r.csv).
