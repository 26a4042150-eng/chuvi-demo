# ChủVí — eKYC và cảnh báo nguy cơ bị dẫn dụ

**Chủ đề:** ChủVí — Đề xuất giải pháp ứng dụng eKYC kết hợp cảnh báo nguy cơ bị dẫn dụ khi mở tài khoản ngân hàng trực tuyến.

Bản thực hành Python + Gradio 2.0. OCR nằm trong bước giấy tờ của luồng eKYC, không còn là một công cụ riêng trên màn hình chính. Giao diện thanh bước bên trái, nhập ảnh và xem kết quả bên phải; tham khảo cách tổ chức dịch vụ CVS, dùng thiết kế và tên ChủVí riêng.

## Luồng 7 bước

| Bước | Công việc | Phạm vi hiện tại |
|---|---|---|
| 1 | Quyền sử dụng ảnh, đồng ý xử lý | Có chặn xử lý khi chưa đồng ý |
| 2 | Nhận hai mặt giấy tờ, kiểm tra ảnh, OCR mặt trước | Có cắt/căn/xoay, đọc 3 trường; mặt sau mới nhận ảnh, chưa xác thực |
| 3 | Người dùng đối chiếu thông tin | Bắt buộc đủ 3 trường và xác nhận; sai phải quay lại |
| 4 | Thu chân dung và kiểm tra người thật | Có phát hiện một khuôn mặt và passive PAD ảnh tĩnh thử nghiệm; chưa chứng minh live presence |
| 5 | So khớp mặt giấy tờ với chân dung | Có DeepFace Facenet512, không dùng ảnh đối chiếu riêng thay giấy tờ |
| 6 | Hỏi quyền chủ động, cảnh báo bị dẫn dụ | Quy tắc R1–R5 từ câu trả lời tự khai |
| 7 | Tổng hợp hồ sơ | Tách kết quả từng bước, kiểm tra còn thiếu và hướng hỗ trợ; không phê duyệt eKYC/ngân hàng |

## Chạy trên Windows

1. Cài Python 3.12 bản 64-bit và Python Launcher.
2. Clone/tải toàn bộ mã nguồn. Mở thư mục trong VS Code.
3. Nhấn **Ctrl+Shift+B** hoặc chạy **CHAY_DEMO.bat**.
4. Mở http://127.0.0.1:7860, dừng bằng Ctrl+C. Chỉ chạy một máy chủ.

Lần đầu tải thư viện và mô hình cần mạng và vài GB dung lượng. Nạp mô hình CPU có thể mất vài phút. Hai mô hình MiniFASNet nhỏ sẽ được tải thêm cho bước 4. Chưa cam kết tốc độ hoặc độ chính xác trên căn cước thực tế.

Xem [hướng dẫn](HUONG_DAN.md) và [kiểm thử](KET_QUA_KIEM_THU.md).

## Cùng làm trong nhóm

Mỗi thành viên tạo nhánh riêng, commit/push và mở Pull Request về main để nhóm trưởng kiểm tra. Không đưa ảnh căn cước thật, ảnh cá nhân, mật khẩu, API key, thư mục .models hoặc .venv lên GitHub. Chỉ dùng bộ mẫu được phép chia sẻ.

## Giới hạn

Chưa xác thực giấy tờ thật/giả, chip NFC, dữ liệu dân cư, nguồn camera đáng tin cậy hay liveness/video chống deepfake đạt chuẩn. Passive PAD có thể nhận sai. Ngay cả khi mọi tín hiệu cục bộ thuận lợi, hồ sơ vẫn chờ xác minh bổ sung. Đây là bản thực hành, không phải hệ thống mở tài khoản ngân hàng.

## Cập nhật điều kiện so khớp

Điểm tương đồng được quy đổi từ khoảng cách cosine thành % (không phải xác suất xác minh đúng). Chỉ điểm trên 75,00% mới báo khớp; từ 75,00% trở xuống yêu cầu chụp lại và chặn bước tiếp theo. Xem công thức và giới hạn trong HUONG_DAN.md.

Menu bên trái cho phép quay lại các bước trước bước hiện tại. Không dùng menu để nhảy tới bước phía sau; đi tiếp bằng nút và điều kiện trong từng bước.
