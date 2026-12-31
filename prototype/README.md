# Signapse Drive · Prototype BS12

Mở index.html bằng Chrome hoặc Edge. Dùng F11 để xem toàn màn hình. Giao diện giữ tỷ lệ 1280 × 720 và tự co giãn theo cửa sổ. Tất cả tài nguyên nằm trong thư mục này.

- Trợ lý có công tắc tổng, câu đánh thức, phím vô lăng và nút thử lệnh.
- Micro nổi cho phép ẩn hiện, đổi kích thước, độ trong suốt và đặt lại vị trí. Kéo micro trên bản đồ hoặc trình phát để chọn vị trí khác.
- Ứng dụng mặc định cho phép chọn bản đồ, nhạc và video. Video chỉ có lựa chọn ứng dụng.
- Quyền và hệ thống mô phỏng quyền micro, quyền hiển thị và khởi động cùng box. Phiên bản hiển thị là của bản mẫu web.
- Chọn Thử chạy nền, chọn lệnh mô phỏng rồi chọn Google Maps hoặc Spotify. Trên ứng dụng đang mở, chỉ mic nổi thuộc Signapse Drive. Chạm mic để chạy lệnh đã chọn, chạm lần nữa khi đang nghe hoặc xử lý để hủy. Mic đổi biểu tượng theo trạng thái. Esc hoặc nút quay lại đưa bạn về màn hình quản lý.
- Kéo mic đến vị trí khác và mở lại bản mẫu để kiểm tra vị trí đã lưu. Tắt quyền hiển thị để thử gọi bằng W (câu đánh thức) hoặc V (phím vô lăng) khi mic ẩn. Tắt công tắc tổng để dừng cả ba cách gọi.
- Cài đặt và vị trí mic được lưu trong localStorage của trình duyệt. Không lưu lệnh hay âm thanh.

Đây là mô phỏng độc lập. Bản đồ, vị trí, lộ trình, thời gian, tên bài và trạng thái phát là dữ liệu minh họa. Không thu âm, phát âm thanh, gọi ứng dụng, kết nối xe hoặc thay đổi quyền Android. Không dùng để dẫn đường.

## Chuyển giao Android

Dùng hai SVG Signapse theo nền. Màu nhấn đêm #12D6B1, ngày #00D1A0, chữ đậm #061D2C, chữ sáng #EAFDF8. Dùng màu đậm hơn cho chữ xanh trên nền sáng. Duy trì vùng chạm tối thiểu 48 dp trên thiết bị. Giữ sóng âm tĩnh. Panel chọn lệnh chỉ phục vụ thử nghiệm trên web. Trên Android chỉ vẽ cửa sổ mic nhỏ, lưu vị trí tương đối theo inset, cập nhật khi trạng thái thay đổi.

Biểu tượng Lucide 1.96.0 trong icons.js đi kèm Lucide-LICENSE.txt. Logo lấy từ signapse-ui/public/images. Xem DESIGN.md tại thư mục gốc để biết các giới hạn của bản native.

