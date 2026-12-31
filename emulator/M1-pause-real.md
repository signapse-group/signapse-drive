# M1.1 · Giọng thật đọc “dừng nhạc”

**Bản N, Docker Android 13 API 33 x86_64.** Trong 179 bản gốc, R4 Extended chép đúng cả cụm ở 71 lượt. Cả 71 lượt đều dừng ở bước yêu cầu xác nhận. Chỉ số này đo lời nhận được. Hành động chấp nhận ngay trên tập này bị coi là lỗi, kể cả khi nhãn là PAUSE. Lý do là rủi ro [đồng âm trong bộ kiểm tra gần âm](M1.md#bản-thu-dừng-nhạc).

## Nguồn và cách đếm

- Nhóm [SmartRoomSimulator](https://github.com/thanhtvt/SmartRoomSimulator#dataset) cho biết bốn người nói chính và bạn bè tự ghi âm. Dùng [bản đã làm sạch](https://drive.google.com/file/d/1OIGRepslXXJXLjJchs_uPac86MGTIxHe/view?usp=sharing) và [bảng lớp ở phiên bản đã kiểm tra](https://github.com/thanhtvt/SmartRoomSimulator/blob/69f8660744e7d0f5d6b5204fa445c03f53b52157/sroom/utils/dataset.py). Chưa xác định quyền phân phối. Chỉ thử cục bộ, không đóng gói hay tải bản thu lên CI.
- SHA-256 ZIP là `8416edc37c667578625ab1439512959c184054760d50299079a26e6081e61801`. Đọc 3.889 tệp mono PCM16 16 kHz, còn 3.319 chuỗi PCM khác nhau và không có chuỗi gắn hai lớp. Ở lớp 10, 146 + 31 + 32 mục trong [ba danh sách](https://github.com/thanhtvt/SmartRoomSimulator/tree/69f8660744e7d0f5d6b5204fa445c03f53b52157/egs/data) cho 209 tệp. Loại 30 bản trùng, còn 179 bản dài 0,263–1,550 giây, trung vị 0,625 giây. Không trùng PCM với [bản thu đầu tiên](M1.md#bản-thu-dừng-nhạc).
- Có 30, 49, 50 và 50 đoạn khác nhau trong bốn thư mục. Không suy ra số người độc lập từ số đoạn hay tên thư mục. Dùng nhãn nguồn, chưa thẩm định từng phát âm với người nghe. Không huấn luyện model N bằng các tệp này.
- Lớp 4, 5 và 17 có 172, 172 và 189 bản khác nhau. Đây là các yêu cầu tắt đèn hoặc TV ngoài phạm vi ứng dụng. Không coi yêu cầu chuyển bài là câu âm tính. [Công cụ](../tools/room_samples.py) xếp theo băm PCM, ghép đúng cặp khi trộn và giữ tối đa 96 đoạn mỗi lô.

## Độ chính xác

[Dữ liệu từng lô](M1-room-pause.csv) dùng một luồng và BACKGROUND. Nhiễu dải rộng cộng tiếng ù 85 Hz ở SNR 10 dB tính trên toàn tệp. Mỗi hàng phát lại cùng 179 bản thu. Cột hỏi gồm cả câu chép chưa chính xác. Không coi tất cả yêu cầu xác nhận là chép đúng.

| Encoder | Điều kiện | Qua VAD | Đúng cả hai từ và hỏi | Tổng hỏi | Từ chối | Tự thực hiện |
|---|---|---:|---:|---:|---:|---:|
| VI Extended | Gốc | 179 | 5 | 19 | 160 | 0 |
| R4 Extended | Gốc | 179 | 71 | 102 | 77 | 0 |
| R4 ORT | Gốc | 179 | 73 | 102 | 77 | 0 |
| VI Extended | Nhiễu 10 dB | 142 | 0 | 9 | 170 | 0 |
| R4 Extended | Nhiễu 10 dB | 142 | 16 | 24 | 155 | 0 |
| R4 ORT | Nhiễu 10 dB | 142 | 16 | 25 | 154 | 0 |
| R4 Extended | [Nhạc 10 dB](M1-room-music.csv) | 138 | 26 | 35 | 144 | 0 |
| R4 Extended | [Nhạc 0 dB](M1-room-music.csv) | 78 | 5 | 8 | 171 | 0 |

Trên bản gốc, VAD nhận đủ 179 câu và không tách đôi câu nào. Trên bản thêm nhiễu, 37 lượt không phát hiện tiếng nói, và R4 Extended chép sai 126 trong 142 lượt đã qua VAD. Khắc phục riêng VAD vẫn chưa giải quyết phần lớn các ca trượt. Không có phiên quá hạn trong bảng.

## Kiểm tra kích hoạt nhầm

[R4 Extended trên câu tắt thiết bị khác](M1-room-rivals.csv) không thực hiện hành động nào trên 533 bản gốc và 533 bản thêm nhiễu. Có lần lượt 31 và 25 lượt bị hỏi lại. VAD bỏ qua 0 và 4 bản, không tách đôi bản nào. Các số này đo lỗi của cả chuỗi sau khi giả lập một lượt nhận lệnh. Không dùng làm số báo nhầm mỗi giờ của wake word.

Trong [hai lô có nhạc](M1-room-music.csv), VAD bỏ qua 2/533 ở 10 dB và 170/533 ở 0 dB. Không có hành động nhầm, có 28 và 17 lần hỏi lại. Cộng bốn điều kiện là 0/2.132 lượt kích hoạt nhầm và 101 lượt hỏi trên chính 533 bản gốc. Khi nhạc lớn hơn, số lần hỏi giảm đồng thời với số câu qua VAD. Đây cũng là lý do phải nhìn cả độ nhạy trên câu dương.

Tệp nền 27 giây lấy từ [bộ tracks](M1-integration.md#đổi-trọng-số-kiểm-tra-âm-thanh). Đổi vị trí trích theo từng bản thu và giữ nguyên đoạn nền khi đổi mức. Giữa các lần nghe, cả giọng và nhạc có thể lặp. Đây là phép trộn số, chưa có tiếng vọng loa, điều khiển âm lượng tự động hay đặc tính mic xe.

## Thử tín hiệu ngắn trên PC

[Sàng lọc](M1-short-pc.csv) dùng cùng R4 Extended, beam 16, một luồng và Silero 450/150 ms trên Windows với Sherpa 1.13.8. Thử trên phần đầu của bộ dừng và bộ tắt thiết bị khác, VKYC dev, pairs và negative. [Mã thử](../tools/short_probe.py) không dùng gợi ý hoặc Intent VI. Mỗi ô dương là số lần chép đúng từ so với nhãn. Cột cuối đếm lỗi chép câu âm tính thành mở, tắt hoặc dừng nhạc, trước các lớp xác minh.

| Xử lý | Dừng, gốc / 96 | Dừng, nhiễu / 96 | VAD bỏ qua ở nhiễu / 96 | Tắt, VKYC dev / 16 | Câu gần âm chép thành lệnh nhạc / 80 |
|---|---:|---:|---:|---:|---:|
| Đệm đầu 100 ms nếu dài tối đa 2 giây | 38 | 10 | 20 | 11 | 16 |
| Thêm 200 ms im lặng cuối | 33 | 5 | 20 | 10 | 5 |
| Giữ dải 156–6.000 Hz | 33 | 3 | 25 | 10 | 14 |
| Giữ dải và trừ phổ nền ước lượng | 31 | 1 | 15 | 10 | 13 |
| Đệm 200 ms đầu, hai bản sao liên tiếp, yêu cầu hai nửa khớp | 49 | 16 | 20 | 11 | 3 |

Trừ phổ giúp VAD nhận thêm năm bản có nhiễu nhưng làm giảm chín lần chép đúng. Đệm thêm cuối cũng không cải thiện số câu dừng. Không áp dụng đại trà các cách này. Hai bản sao cùng tín hiệu có thể lặp lại cùng một lỗi. Bước nghe lặp vì vậy chỉ được thử để đề xuất xác nhận. Lô 2 đã có kết quả đối chứng N trước đó, chỉ dùng để phát lại sau khi cố định điều kiện thử. Không coi đó là nhóm người mới.
