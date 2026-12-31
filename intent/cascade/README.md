# M1.2 · Cascade và Hybrid v3

**Giữ Hybrid v3 làm lựa chọn chính để thử trên BS12.** Cascade giảm thời gian CPU trung vị của cả tiến trình khoảng 21 µs mỗi câu và nạp ban đầu nhanh hơn. Sau khi SVM đã nạp, Cascade không cho thấy lợi thế về RAM hay p95. Chênh lệch nhỏ và biến động giữa các lượt lớn, chưa đủ để chuyển kiến trúc mặc định. Đây là kết quả Lab trên Docker-Android 13 API 33 x86_64, chưa đo ARM64.

## Độ chính xác

Cùng trọng số v3, không huấn luyện lại. Cascade xử lý trực tiếp 12/512 câu, chỉ dùng fastText cho 383 và dùng cả hai cho 117. Bỏ qua SVM ở 77,15% câu. Trên 285 ca âm tính, có 121 lần gọi SVM (42,46%). Tỷ lệ gọi phụ thuộc loại câu.

| Kết quả | Hybrid v3 | Cascade |
|---|---:|---:|
| Nhãn đúng trước lọc, 512 câu | 496 (96,88%) | 496 (96,88%) |
| Bộ xác nhận v3, 96 câu | 91 (94,79%) | 91 (94,79%) |
| Giữ đúng nhãn trong 464 lệnh hợp lệ | 333 (71,77%) | 333 (71,77%) |
| Hoãn trong 464 lệnh hợp lệ | 131 | 131 |
| Lọt câu phải chặn ngoài dev | 0/285 | 0/285 |
| Đúng cả nhãn và tham số được đánh dấu | 45/46 | 45/46 |

Kết quả trùng nhãn, quyết định và tham số trên 845 dòng, kể cả 96 dev. Mỗi bên vẫn giữ sai 3 nhãn trên dev. 512 câu và bộ xác nhận đều là mẫu tổng hợp dùng lại từ v3. Không suy rộng thành tỷ lệ xử lý đúng trên xe. Số câu có đáp án tham số còn ít.

## Chi phí trên giả lập

Trung vị 6 lượt cho mỗi kiến trúc. Mỗi lượt chạy trong tiến trình mới, làm nóng và đo 6.144 lệnh. So sánh từng cặp có cùng thứ tự câu.

| Chỉ số | Hybrid v3 | Cascade | Số cặp Cascade thấp hơn |
|---|---:|---:|---:|
| Khởi tạo model | 47,52 ms | 19,46 ms | 6/6 |
| p50 khi ấm | 0,158 ms | 0,132 ms | 5/6 |
| p95 khi ấm | 0,718 ms | 0,839 ms | 3/6 |
| p99 khi ấm | 5,610 ms | 6,053 ms | 3/6 |
| CPU luồng suy luận mỗi câu | 212,33 µs | 190,89 µs | 4/6 |
| CPU toàn tiến trình mỗi câu | 257,57 µs | 236,41 µs | 4/6 |
| PSS tăng ngay sau khởi tạo | 6,58 MiB | 5,28 MiB | 6/6 |
| PSS tiến trình sau lượt đo và yêu cầu GC | 70,41 MiB | 76,50 MiB | 1/6 |
| RSS đỉnh tiến trình | 136,03 MiB | 141,04 MiB | 1/6 |

Cascade nạp SVM theo nhu cầu và giữ lại. Câu đầu tiên đi qua nhánh này mất trung vị 35,65 ms tính cả xử lý câu. Không cộng các trung vị thành thời gian khởi động. PSS tính cả môi trường đo, mã máy ảo và cấp phát tạm. Hai kiến trúc cùng cần 3.849.724 byte trọng số và từ điển. Không quy kết toàn bộ chênh lệch PSS cho trọng số hay rò rỉ bộ nhớ.

ADB BS12 chưa xác minh được. Trong lần thử đầu, tiến trình giả lập dừng. Đã khởi động lại container, phục hồi quyền KVM trong container và chạy lại AVD hiện có. Loại lượt bị ngắt, toàn bộ 12 lượt hợp lệ chạy sau khởi động lại. Không đo ASR, mic thật, CPU khi chờ hay tải đồng thời Maps/Spotify. Cần lặp lại trên BS12 trước khi chốt.

[Quy trình](PROTOCOL.md) · [Mã Cascade](Cascade.kt) · [Kết quả theo tập](metrics.csv) · [Tổng hợp hiệu năng](summary.csv) · [12 lượt đo](runs.csv) · [Sai khác từng câu](changes.csv)
