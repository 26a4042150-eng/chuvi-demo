# ChủVí — eKYC và cảnh báo nguy cơ bị dẫn dụ

Bản minh họa Python + Gradio, không phê duyệt eKYC hoặc mở tài khoản ngân hàng.

## Sáu bước
1. Đồng ý xử lý dữ liệu.
2. Nhận hai mặt giấy tờ và OCR.
3. Người dùng đối chiếu thông tin.
4. Chụp webcam, phân tích chân dung và so khớp khuôn mặt.
5. Năm câu hỏi cảnh báo: trọng số 3–2–3–2–2. Q1/Q3 Có hoặc tổng từ 4 là Cao; 2 là Trung bình; 0 là Thấp.
6. Báo cáo dữ liệu, kết quả xử lý và phân tích cảnh báo; nộp hoặc lưu nháp.

Quản lý hồ sơ gồm danh sách đã nộp và bản nháp có nút nộp. Điểm khuôn mặt hiển thị là điểm quy đổi, không phải xác suất chính xác. Chưa xác thực NFC, dữ liệu dân cư hay liveness đạt chuẩn.

## Chạy
Python 3.12, chạy CHAY_DEMO.bat để cài thư viện và mở ứng dụng. Lần đầu cần mạng để tải mô hình.

## Gửi email tự động
Sau khi cài thư viện, chạy `.venv\Scripts\python.exe start_with_email.py`. Cửa sổ riêng nhận Mật khẩu ứng dụng Google; mã chỉ giữ trong bộ nhớ của phiên chạy. Mặc định gửi và nhận tại 26a4042150@hvnh.edu.vn. Không đưa mật khẩu vào code/GitHub. Có thể cấu hình phía máy chủ qua CHUVI_MAIL_SENDER và CHUVI_MAIL_APP_PASSWORD khi chạy app.py.

Ứng dụng gửi trực tiếp qua Gmail SMTP. Trạng thái sent nghĩa là SMTP chấp nhận, chưa bảo đảm thư đã nằm trong hộp thư đến. Nếu thiếu quyền gửi, bản nháp được giữ lại. Khi khởi động lại cần nhập mã lại.

## Kiểm thử
`python -m unittest discover -s . -p "test_*.py" -q`

Các kiểm thử SMTP dùng giả lập; kiểm tra gửi thật cần tài khoản được cấp quyền. Chỉ chia sẻ dữ liệu mẫu công khai trong samples; không commit hồ sơ người dùng, ảnh căn cước, mật khẩu hoặc mô hình tải về.
