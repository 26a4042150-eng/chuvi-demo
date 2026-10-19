# ChủVí

Demo học tập bằng Python + Gradio: OCR, so khớp khuôn mặt và cảnh báo nguy cơ bị dẫn dụ theo quy tắc.

## Chạy demo

- Windows: cài Python 3.12 (64-bit), tải hoặc clone repository, chạy `CHAY_DEMO.bat`.
- VS Code: mở thư mục dự án, nhấn Ctrl+Shift+B, chọn tác vụ ChuVi: Chay demo.
- Mở địa chỉ được Terminal in ra. Dừng bằng Ctrl+C.
- Lần đầu cần mạng để tải thư viện và mô hình.

Xem [hướng dẫn chi tiết](HUONG_DAN.md) và [kết quả kiểm thử](KET_QUA_KIEM_THU.md).

## Cộng tác

1. Clone repository về máy.
2. Trước khi sửa, cập nhật nhánh main và tạo nhánh riêng, ví dụ `feature/ocr`.
3. Sửa, kiểm tra, commit và push nhánh của mình.
4. Tạo Pull Request vào main để nhóm trưởng kiểm tra và ghép.

Không đưa ảnh căn cước, ảnh khách hàng, mật khẩu hay khóa API lên Git. Chỉ dùng dữ liệu mẫu được phép chia sẻ.

## Giới hạn

Đây là bản mẫu học tập, chưa có liveness hay xác thực giấy tờ thật/giả; không dùng để quyết định mở tài khoản thực tế. Cảnh báo dựa trên câu trả lời tự khai.

Bản 1.1: cắt/căn phối cảnh theo viền, chọn xoay, lọc nhiễu, nhãn song ngữ CCCD, xuất OCR trước phần mặt, hiển thị thời gian và chế độ chỉ OCR. Xem hướng dẫn để biết cách xử lý ảnh chụp và giới hạn; đây vẫn là mô hình cục bộ, chưa tích hợp API CVS.
