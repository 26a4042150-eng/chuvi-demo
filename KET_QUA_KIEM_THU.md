# Kiểm thử ChủVí eKYC 2.0 — 19/10/2026

## Tự động

29 kiểm thử đạt cho parser, quy tắc và luồng phiên. Phủ các trường hợp: chưa đồng ý không gọi công cụ ảnh; thiếu mặt sau hoặc hai ảnh giống nhau bị chặn; thiếu OCR/đối chiếu không được bỏ qua; đổi giấy tờ xóa mọi kết quả phụ thuộc; đổi chân dung giữ OCR nhưng xóa chân dung/so khớp/cảnh báo; tệp ảnh bị thay đổi phải xử lý lại; PAD lỗi/không thuận lợi hay mặt không khớp không được coi là đạt; cảnh báo dẫn dụ vẫn ưu tiên dù mặt khớp; dữ liệu phiên tách biệt; HTML OCR được escape; báo cáo không có thông tin định danh, đường dẫn hoặc hash.

## Mô hình thật trên dữ liệu giả lập

- Phiếu eKYC mặt trước mới (có ảnh NASA và nhãn song ngữ) + mặt sau giả lập: OCR đọc đủ ba trường giả lập.
- MiniFASNet chạy thật trên ảnh NASA có sẵn: một khuôn mặt, pad_signal=false, điểm mô hình khoảng 0.4792. Đây là tín hiệu mô hình trên ảnh mẫu, không phải xác suất gian lận và không đo hiệu quả PAD trên tập đa dạng.
- Facenet512 so khớp khuôn mặt trên phiếu mẫu với chân dung mẫu: matched=true, cosine distance khoảng 0.050856, ngưỡng mặc định 0.3. Hai ảnh cùng xuất phát từ một ảnh NASA gốc; không suy ra độ chính xác nhận dạng thực tế.
- Kịch bản hứa trả tiền + giao tài khoản + người lạ: kết quả CẦN HỖ TRỢ VỀ QUYỀN CHỦ ĐỘNG, ekyc_approved=false, bank_account_opened=false.

## Kiểm tra giao diện

Khởi tạo Gradio thành công. Đã kiểm tra bước đồng ý, nút không cho đi tiếp khi thiếu OCR và bộ mẫu hai mặt. Các bước mô hình được chạy riêng để người dùng xem từng kết quả. Giao diện không hứa thời gian cố định; mô hình CPU nạp lần đầu vẫn có thể mất vài phút.

## Không được suy rộng

Chưa benchmark căn cước thật của người dùng, nhiều loại thiết bị/ánh sáng, các danh tính khác nhau, hoặc các kiểu tấn công giả mạo/deepfake. Chưa có chứng nhận PAD, xác thực NFC, dữ liệu dân cư, dịch vụ ngân hàng hay video/camera tin cậy. Mặt sau chỉ được nhận ảnh và kiểm tra ảnh cơ bản. Luồng đầy đủ về các màn hình thực hành không đồng nghĩa hệ thống eKYC ngân hàng đầy đủ.

## Lịch sử thời gian bản 1.1

Một lượt đầu qua Gradio trên máy này mất khoảng 200 giây, lượt đã nạp mô hình khoảng 40 giây trên bộ mẫu cũ. Những số đó không phải cam kết hoặc benchmark của 2.0. Bản 2.0 tách bước, tránh chạy lại OCR khi chỉ thay câu hỏi và hiển thị thời gian mỗi công đoạn.

Kiểm tra trực tiếp giao diện 2.0: chặn Bắt đầu khi chưa tích đồng ý; chặn chuyển Đối chiếu khi chưa OCR; nạp đủ hai phiếu mẫu; OCR trên giao diện đọc đúng ba trường (lượt đo 31.64 giây, không cam kết tốc độ); chuyển sang xác nhận thông tin và bước chân dung. Phiếu mẫu có thể được dùng để trình diễn mà không cần ảnh căn cước thật.

## Quy tắc % mới

Bổ sung kiểm thử chuyển đổi khoảng cách 0.1915 → điểm tương đồng quy ước 80.85%; khoảng cách 0.2499 → 75.01% được tiếp tục; 0.25 → 75.00% và 0.2501 → 74.99% bị chặn. Giá trị được làm tròn 2 chữ số trước khi so ngưỡng, nên hiển thị 75.00% không thể âm thầm được cho qua. Từ chối NaN, vô cực và khoảng cách không hợp lệ. Kiểm tra cả điều hướng sang bước 6 lẫn gửi tổng hợp trực tiếp để không bỏ qua điều kiện. Tổng hiện tại: 32 kiểm thử.

Đây là thay đổi quy tắc của bản thực hành, không phải hiệu chuẩn độ chính xác hoặc ngưỡng của CVS. Các số đo mẫu trước đây là lịch sử kiểm tra mô hình, không phải xác suất danh tính đúng.

## Điều hướng menu

Bổ sung hai kiểm thử: mọi màn hình chỉ bật các mục menu có chỉ số nhỏ hơn bước hiện tại; quay lại giữ kết quả đã có nhưng không cho menu nhảy tới bước phía sau, kể cả đã từng xem bước đó. Tổng hiện tại: 34 kiểm thử.
