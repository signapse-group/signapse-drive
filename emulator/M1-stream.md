# M1.3 · Phát lại luồng đánh thức trên Docker

Ngày 29/12/2026, Android 13 API 33 x86_64, TE1A.240213.009. [Kết quả 24 lô](M1-stream.csv) ghi SHA-256 APK, bộ mẫu và phiên bản nền của mã nguồn có thay đổi cục bộ. Mỗi lô khởi động một tiến trình mới. Đây là bài sàng lọc trên tệp, chưa thử nghe nền, micro, vọng loa hoặc độ trễ trên BS12.

## Kết quả

| Tập | Số lượt ASR xác minh | Phát hiện đúng | Báo nhầm |
|---|---:|---:|---:|
| Phát triển, yên | 99 | 99/100 | — |
| Phát triển, nhiễu 10 dB | 98 | 98/100 | — |
| Phát triển, nhạc không lời 10 dB | 98 | 98/100 | — |
| Kiểm tra riêng, yên | 100 | 99/100 | — |
| Kiểm tra riêng, nhiễu 10 dB | 100 | 99/100 | — |
| 128 câu gần âm và 32 câu nhắc từ khóa giữa câu | 97 | — | 0/160 |
| 50 lượt TTS xen kẽ 50 lượt gọi | 49 | 49/50 | 0/50 khi TTS phát |
| Chỉ nhạc nền, 400 giây lặp một đoạn 24 giây | 0 | — | 0 |
| 16 lô giọng thật, mỗi lô 30 phút | 263 | — | **0/8 giờ** |

Số lần báo nhầm được tính sau xác minh. Có trung bình 32,875 ứng viên/giờ cần kiểm tra trên giọng người. Không tính các lần gọi ASR này thành báo nhầm của trợ lý. Ngược lại, chỉ nhìn kết quả 0/8 giờ sẽ bỏ sót chi phí nạp model. Với 0 lần trên 8 giờ, cận trên một phía 95% theo mô hình Poisson là khoảng 0,37 lần/giờ. Mốc 0 quan sát được chỉ có ý nghĩa trên bộ thử này.

## Điều kiện và giới hạn

- [FLEURS tiếng Việt](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/vi_vn), Google, CC BY 4.0. Dùng phần train sau khi lọc nhãn có cụm đánh thức, kiểm độ dài, chuyển WAV float sang mono PCM16 16 kHz, loại trùng theo SHA-256 nội dung. Đọc tới bản ghi thứ 2.630 để đủ 28.800 giây, cắt phần thừa ở cuối. Các khối 30 phút không chồng âm thanh. Đây là lời đọc, thiếu hội thoại cabin và radio.
- Hai bộ dương dùng cùng giọng Piper VAIS1000. Mỗi bộ gồm 10 cụm câu, 10 tốc độ, mỗi cụm đặt ngẫu nhiên trong cửa sổ 4 giây. Bộ kiểm tra dùng tốc độ, phần lệnh và seed khác, tạo sau khi cố định ngưỡng. Bộ dò không nhận vị trí cửa sổ. Mỗi cửa sổ ghi nhận tối đa một lần trúng, đồng thời đếm tổng số lần xác minh. Không suy rộng sang người nói khác.
- Nhiễu gồm tiếng ù 85 Hz và nhiễu trắng. SNR 10 dB tính theo toàn cửa sổ. Nhạc là một đoạn không lời 24 giây tạo riêng bằng Sound cho phép thử, WAV 48 kHz, hạ tần về 16 kHz. Không cộng số giờ nhạc lặp vào FLEURS. Không đưa âm thanh, mẫu giọng hay nhãn riêng vào Git.
- Cờ TTS đến từ lịch phát mô phỏng, khóa bộ dò lúc phát và 250 ms sau khi ngừng, xóa bộ đệm và ứng viên dang dở. Chưa thử tín hiệu audio focus hay độ trễ loa thật. Bài này cũng không đo khả năng người dùng ngắt lời TTS.

## Cách dò và chi phí

So phổ 24 dải, cửa sổ 20 ms dịch 10 ms. Dùng DTW tìm chuỗi con với hai mẫu Piper có sẵn, một từ khóa đứng riêng và 40 khung đầu của câu nối lệnh. Ngưỡng đầu 0,25 và 0,16 nhận 93/100 yên và 82/100 nhiễu. Bản đo dùng 0,32 và 0,225. Sau ứng viên, chờ thêm 350 ms, lấy tối đa 800 ms âm trước điểm bắt đầu trong bộ đệm 2,6 giây. Chỉ nhận khi ASR trả đúng ba từ đầu có dấu. Chờ 1 giây trước khi xét ứng viên khác.

Dùng Zipformer VI Extended, greedy một luồng. Chỉ nạp khi có ứng viên và nhả sau 60 giây không dùng tính theo thời gian nguồn. Mỗi lần nạp đều kiểm lại checksum. Trên 8 giờ âm tính có 157 lần nạp, tổng thời gian nạp 233,614 giây. PSS trung vị trước nạp 36,7 MiB, ngay sau nhả ở cuối mỗi lô 112,5 MiB. Các số này chưa bao gồm đỉnh khi ASR xác minh.

Tổng CPU tiến trình 376,445 giây, tương ứng 1,31% một lõi nếu chia cho thời lượng nguồn. Trung vị theo lô là 1,30%, cao nhất 1,78%. Phát lại tăng tốc mất tổng cộng 379,718 giây trong vòng lặp xử lý. Các khoảng nạp chặn luồng phát lại. Chưa chứng minh có thể thu liên tục không mất mẫu khi model nạp chậm. Đường thu thật cần tách luồng suy luận và có cơ chế hủy khi tràn bộ đệm.

## Giữ ASR bao lâu

[Đo lại bốn lô đầu](M1-retention.csv) trên cùng bản Lab bổ sung bộ đếm số khung có ASR trong bộ nhớ. Mỗi cấu hình gặp 72 ứng viên, 0 lần xác minh nhầm. Không cộng các lượt lặp vào 8 giờ ở trên. Chạy hết 60 giây rồi tới 180 giây, chưa loại trừ ảnh hưởng thứ tự và tải máy.

| Giữ sau lần gọi cuối | Số lần nạp | Tổng thời gian nạp | Tổng CPU | Có ASR trong RAM theo thời lượng âm | PSS lớn nhất sau xác minh |
|---|---:|---:|---:|---:|---:|
| 60 giây | 47 | 66,05 s | 102,08 s | 46,6% | 206,3 MiB |
| 180 giây | 17 | 24,28 s | 59,39 s | 86,2% | 207,3 MiB |

Ở vòng này chọn 60 giây thay cho 180 giây để giảm thời gian chiếm RAM. Cả hai đều vượt 180 MiB khi ASR vừa xác minh xong. Phải kiểm tra lại áp lực bộ nhớ lúc nghe nền và mức thu hồi trên box trước khi quyết định cho ứng dụng thật.

### Rút ngắn thời gian giữ sau ứng viên bị từ chối

[Lặp lại trên bản J](M1-retention-j.csv) sau khi thêm kiểm tra âm cuối. [Bảng gộp](M1-retention-summary.csv) dùng đúng bốn tệp ban đầu, tổng 7.200 giây mỗi cấu hình, 72 ứng viên và 0 báo nhầm. Không tăng số giờ kiểm tra độc lập. Lượt 5 giây chạy trước lượt 60 giây. Lượng CPU và thời gian nạp cũng chịu ảnh hưởng của máy chủ.

| Giữ sau từ chối | Số lần nạp | Có ASR trong RAM | CPU theo một lõi | Nạp lâu nhất | PSS lớn nhất sau xác minh | PSS trung vị ngay sau nhả |
|---|---:|---:|---:|---:|---:|---:|
| 5 giây | 68 | 4,86% | 3,28% | 7,869 giây | 196,6 MiB | 111,4 MiB |
| 60 giây | 47 | 46,56% | 1,98% | 5,933 giây | 206,5 MiB | 112,9 MiB |

Giữ ngắn giúp giảm thời lượng nạp model trong RAM nhưng vẫn không đạt ngưỡng 180 MiB ở các điểm đo ngay sau khi chạy ASR. Bộ đếm thời lượng chỉ phản ánh việc còn giữ đối tượng recognizer. Sau khi nhả, bộ cấp phát native vẫn có thể giữ các trang nhớ. Sau một lần gọi hợp lệ, giữ ít nhất 60 giây để không phải nạp lại ngay cho phần lệnh. Chưa dùng số liệu này để quyết định thời gian giữ trên ARM64.

## Âm cuối dễ nhầm

Hai đường thử khác nhau. Đường WAKE nhận từng WAV có biên, kiểm tra từ gọi và có thể chấm phần lệnh nối theo. Đường STREAM đọc liên tục, tự dò vị trí và chỉ đếm phát hiện, không chạy Intent VI.

**WAKE.** [Bản đầu](M1-regression-before.csv) nhận nhầm ba lần ở wakeaudit, không gây hành động. Bản tiếp theo yêu cầu hai lần ASR cùng trả đủ ba từ đầu có dấu. Khi gọi riêng, phải so thêm mẫu đơn với ngưỡng 0,25. [Kiểm tra thêm](M1-wake-before.csv) vẫn thấy một lỗi trên wakecontrast. DTW cho phép kết thúc sớm có thể bỏ qua âm cuối khác biệt. Bản sửa dùng DTW bắt buộc đi hết cả hai đoạn khi gọi riêng, chuẩn hóa theo trung bình độ dài hai chuỗi. Dùng chín mẫu tổng hợp riêng của ba âm “ơi”, “ới”, “ư” ở ba tốc độ. Mẫu đúng phải gần hơn tất cả mẫu đối chứng. Hòa điểm cũng bị chặn. Câu nối lệnh vẫn dùng phát hiện tiền tố và đối chiếu phần lệnh giữa hai lần giải mã.

| [Bản sửa](M1-wake-chain.csv) | Nhận từ gọi | Báo nhầm | Đúng cả lệnh và tham số |
|---|---:|---:|---:|
| wakecheck | 16/16 | 0/32 | 8/12 |
| wakeaudit | 16/16 | 0/32 | 4/8 |
| wakefinal | 16/16 | 0/32 | 8/12 |
| wakejoined | 15/16 | 0/32 | 8/12 |
| wakecontrast | 16/16 | 0/32 | Không có lệnh |
| wakeblind | 16/16 | 0/32 | 8/8 |
| Tổng | **95/96** | **0/192** | **36/52** |

Một ca wakejoined chưa vượt bộ dò đầu, ASR chưa chạy. Bốn lệnh nhạc hai từ bị chặn vì model kiểm tra nhạc chỉ được huấn luyện cho lệnh đọc riêng. Chỉ wakeblind được tạo sau khi cố định bản sửa. Tất cả vẫn dùng giọng Piper cũ.

**STREAM.** [Phép thử 640 giây](M1-stress.csv) dùng 80 câu gần âm rồi chính 80 câu đó ở SNR 10 dB. Trong đó 64 tệp đến từ wakejoined và wakecontrast. Không cộng chúng thành mẫu độc lập với WAKE. Cả hai APK đều phát hiện 140 ứng viên. Trước sửa có ba lần báo nhầm, đều ở cửa sổ ASR mới nghe được ba từ. Nay nếu đúng ba từ, giữ nguyên điểm bắt đầu, đợi thêm 200 ms âm thanh thật rồi kiểm tra lại một lần. Không đủ dữ liệu ở cuối tệp, tràn cửa sổ hoặc gặp TTS thì bỏ ứng viên. Lần sau phải có đúng tiền tố. Câu đã nhận được thêm từ sau tiền tố không phát sinh lần giải mã này.

Sau sửa, cả ba ứng viên đều bị chặn, còn **0/160** lần đánh thức nhầm. Giữ ASR 5 giây sau ứng viên âm tính. Tổng CPU từ 53,598 lên 58,972 giây và số lần nạp từ 17 lên 21. Không quy toàn bộ phần tăng cho việc giải mã thêm vì thời gian giữ sau ứng viên đã xác nhận dài hơn sau ứng viên bị loại. Đây là tập phát hiện lỗi, đã dùng để chọn cách sửa.

### Kiểm tra giọng khác

Thử chéo [ba cấu hình eSpeak](M1-transfer.csv) Bắc, Trung và Nam với mẫu Piper ban đầu. Mỗi cấu hình có 16 lượt gọi và 32 lượt âm tính. Cả **48/48 câu dương** có một đoạn tiếng nói theo VAD, nhưng 0 câu vượt DTW. Kết quả 0/96 báo nhầm do đó không nói lên chất lượng nhận từ gọi. Các cấu hình eSpeak đều là tổng hợp, không dùng để kết luận về vùng miền.

Đổi riêng hai mẫu ban đầu, mẫu nói liền và chín mẫu so âm cuối sang eSpeak Bắc. Đối chiếu từng byte của cả 144 bản ghi chấm điểm trước và sau. [Đo lại](M1-registered.csv) cho thấy 16/16 câu dương Bắc và 16/16 câu dương Trung đến được ASR, miền Nam vẫn 0/16. Không câu nào được R4 xác minh đúng ba từ đầu. Các số này minh họa giới hạn của cả hai tầng. Không nới luật xác minh để bù cho việc đổi giọng.

**Phát lại trên bản J.** [24 lô](M1-stream-j.csv) và [bảng gộp](M1-stream-j-summary.csv) dùng cùng nguồn với vòng đầu. Giữ 5 giây sau từ chối, 60 giây sau khi chấp nhận. Có 0/8 giờ báo nhầm trên FLEURS, 263 ứng viên, 248 lượt nạp và tổng CPU 623,227 giây. ASR còn giữ trong 4,43% thời lượng nguồn. Hai bộ kiểm tra tách riêng đều 99/100. Các bộ phát triển yên, nhiễu và nhạc lần lượt 98, 98 và 97 trên 100. TTS có 0/50 báo nhầm và nhận 48/50 lượt xen giữa. Bộ gần âm cũ có 0/160 và nhạc riêng có 0/400 giây.

## Khi tiếng nền mạnh

Nguồn [thử 0 dB](M1-loud.csv) ghép tín hiệu và nền cùng công suất trung bình trên cửa sổ 4 giây. Đây không phải tỷ số tính riêng trong đoạn có lời. Cùng một bản nhạc 24 giây lặp lại. Bộ kiểm tra thứ hai dùng các đoạn từ clean2, đổi seed và dịch mốc trích nhạc. Tất cả vẫn là một giọng Piper.

| APK | Nhiễu và tiếng ù / 100 | Nhạc nền / 100 | [Đánh thức nhầm trong stress](M1-stress.csv) / 160 |
|---|---:|---:|---:|
| J, một mức âm | 13 | 76 | 0 |
| K, thêm mức giảm và kiểm tra đầu câu | 79 | 79 | 0 |
| L, đổi riêng ngưỡng của mức giảm | 95 | 90 | 0 |
| L, bộ 0 dB kiểm tra riêng | **89** | **89** | Không lặp stress |

Từ K, tái sử dụng phép tính công suất từng dải cho hai đường DTW. Đường đầu giữ nguyên, đường sau nhân công suất với 0,1 trước khi lấy log. ASR nhận âm thanh gốc. Chỉ gọi ASR khi đủ bằng chứng về đầu câu. Nếu có ít nhất 600 ms trước mốc khởi đầu, so công suất 500 ms kết thúc trước mốc 100 ms với cửa sổ 100 ms mạnh nhất sau mốc. Nếu nền đã mạnh bằng ít nhất một phần tư đỉnh thì loại ứng viên. Khi thiếu ngữ cảnh, bỏ qua phép loại này. Tín hiệu nền lớn có thể làm bỏ lỡ cả câu thật.

Ở K, hai đường dùng cùng ngưỡng 0,32 và 0,225. Chọn ngưỡng 0,37 và 0,275 cho riêng đường giảm mức của L trên bộ phát triển. Khi kiểm tra ở 0 dB, 96 ứng viên nhiễu đến ASR và 89 lượt được xác nhận. Với nhạc có 97 ứng viên, 6 bị loại trước ASR và 89 được xác nhận. Cả hai kết quả dưới mục tiêu 90/100. Không dùng bộ này để chọn lại ngưỡng.

## Đo lại đủ 8 giờ với bộ lọc đầu câu

[24 lô trên bản L](M1-stream-l.csv) có cùng mã băm nguồn với [bản J](M1-stream-j.csv). Mỗi lượt dùng VI Extended greedy một luồng, 5 giây sau từ chối, tối thiểu 60 giây sau khi chấp nhận. Các chỉ số tài nguyên trong [bảng so sánh](M1-stream-comparison.csv) chỉ tính trên 16 lô FLEURS. Dùng lại cùng 8 giờ đầu vào, không cộng các lượt thành 16 giờ độc lập.

| Đo trên 28.800 giây lời đọc | J | L |
|---|---:|---:|
| Ứng viên DTW | 263 | 602 |
| Loại trước ASR | 0 | 427 |
| Cần xác minh bằng ASR | 263 | 175 |
| Đánh thức nhầm | 0 | 0 |
| Nạp ASR | 248 | 163 |
| Tổng thời gian nạp | 453,2 giây | 248,1 giây |
| Giữ ASR theo thời lượng nguồn | 4,43% | 2,94% |
| CPU quy đổi một lõi, toàn tập | 2,16% | 1,35% |
| CPU quy đổi một lõi, trung vị theo lô | 1,83% | 1,26% |
| PSS lớn nhất sau xác minh | 199,9 MiB | 199,1 MiB |
| PSS trung vị sau nhả | 111,9 MiB | 111,5 MiB |

Số lượt nạp giảm 85/248, tương đương 34,3%. Tải máy Windows thay đổi nên không quy toàn bộ chênh lệch CPU hoặc thời gian nạp cho thuật toán. Trên bản L, lần nạp chậm nhất của 16 lô mất 4.547 ms gồm 3.678 ms CPU luồng và 868 ms chờ lịch chạy. Android báo 0 KiB đọc vật lý trong khoảng đó. Mỗi lô chỉ lưu phân rã cho lần nạp lâu nhất, tính cả kiểm tra tệp.

Trên L, các bộ dương phát triển yên, nhiễu và nhạc 10 dB lần lượt đạt 98, 99 và 95 trên 100. Hai bộ dương kiểm tra yên và nhiễu đều 99/100. TTS có 0/50 tự gọi, 48/50 người dùng mô phỏng được nhận. Không có báo nhầm trong 400 giây chỉ nhạc, 160 lượt gần âm và từ khóa giữa câu hay 160 lượt stress. Hai bộ sau có chứa biến thể giọng tổng hợp. Khi có nhạc 10 dB, L mất hai lượt gọi so với J. Ở 0 dB, hai bộ kiểm tra riêng đều còn thiếu một lượt để đạt 90/100.

**Quyết định** giữ bộ dò này làm đối chứng. Xem [kiểm tra trên bản thu VN-SLU](M1-vnslu.md) về giới hạn chuyển giọng. Cần bộ dương giọng thật trong xe có đồng ý và KWS tiếng Việt chuyên dụng trước khi bật nghe nền. Nếu không tìm được model tương thích, dành riêng công việc huấn luyện, gồm giọng vùng miền, đọc liền, từ gần âm, hội thoại, tiếng vọng TTS và nhiễu trong xe. Thử trên người nói chưa dùng để chọn ngưỡng và trên ARM64. Không dùng điểm trên một giọng tổng hợp để chốt M4.
