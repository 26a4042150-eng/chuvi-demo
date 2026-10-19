# ChủVí — Demo OCR, so khớp khuôn mặt và cảnh báo

Bản mẫu học tập cho đề tài Công nghệ dịch vụ tài chính. Không phải sản phẩm ngân hàng, không mở tài khoản thật và không chứng nhận eKYC đạt chuẩn.

## Chạy trên Windows

1. Cài Python **3.12 bản 64-bit**, có Python Launcher (`py`).
2. Giải nén toàn bộ thư mục vào nơi có quyền ghi; không chạy bên trong tệp ZIP.
3. Nhấp đôi **CHAY_DEMO.bat**. Lần đầu chương trình tạo môi trường riêng và tải thư viện. Giữ mạng ổn định và vài GB dung lượng trống; có thể mất nhiều phút.
4. Trình duyệt tự mở địa chỉ cục bộ được in trong cửa sổ. Nếu không tự mở, truy cập địa chỉ đó, thường là http://127.0.0.1:7860.
5. Lần đầu bấm chạy, EasyOCR và DeepFace tải các mô hình cần thiết. Chờ hoàn tất, không nhấp liên tục. Những lần sau tái sử dụng mô hình đã tải.
6. Dừng bằng Ctrl+C ở cửa sổ chạy. Không bật public share khi dùng ảnh cá nhân.

Nếu đã có môi trường Python: `python -m pip install -r requirements.txt -c requirements-lock.txt`, sau đó `python app.py`. Tệp khóa ghi các phiên bản đã kiểm thử. Trên máy đang dùng của cuộc trò chuyện này, tệp chạy tự tận dụng môi trường đã chuẩn bị để tránh cài lại.

## Công nghệ

- Python + Gradio: giao diện, camera, câu hỏi và kết quả.
- EasyOCR (`vi`, `en`, CPU): đọc tiếng Việt, không cần khóa API. Mô hình tải từ nguồn của thư viện ở lần đầu.
- Bộ tách trường theo nhãn và biểu thức: họ tên, ngày sinh, số định danh 12 chữ số. Không tự đoán trường thiếu hay sửa số định danh. Định dạng giấy tờ khác nhau có thể đọc thiếu, cần ghi nhận như giới hạn.
- DeepFace 0.0.93 / Facenet512 / OpenCV: đối chiếu hai ảnh khuôn mặt. Ngưỡng là ngưỡng mặc định của thư viện, chưa hiệu chuẩn cho giấy tờ Việt Nam. Khoảng cách không phải tỷ lệ phần trăm chắc chắn.
- Quy tắc R1–R5: cảnh báo giải thích được theo câu trả lời tự khai. Không dùng AI suy đoán cảm xúc, nói dối hoặc cưỡng ép.

## Demo theo 3 tình huống

### A. Thử OCR với dữ liệu giả lập

Tải `samples/phieu_du_lieu_mau.png`. Đây là phiếu văn bản mẫu, không phải căn cước và không có khuôn mặt. Chọn đồng ý xử lý, chọn câu trả lời phù hợp rồi chạy. Xem văn bản OCR, trường trích xuất và nhận xét. Vì chưa có ảnh khuôn mặt, kết quả tổng hợp phải là CHƯA ĐỦ KẾT QUẢ.

Để thử toàn bộ luồng, bấm **Dùng bộ ảnh mẫu để thử chức năng**, xác nhận quyền sử dụng và chọn câu trả lời rồi chạy. Hai ảnh chân dung mẫu là hai phiên bản từ cùng ảnh NASA công khai đi kèm `skimage.data.astronaut`, không phải hai lần chụp độc lập. Chúng chỉ dùng kiểm tra chức năng, không phải bằng chứng về độ chính xác sinh trắc học. Phiếu OCR vẫn là dữ liệu giả lập; kết quả đối chiếu được ghi rõ là ảnh chân dung riêng.

### B. So khớp hai ảnh

Chuẩn bị hai ảnh của cùng một người đã đồng ý, rồi một cặp khác người. Tải ảnh chân dung đối chiếu riêng ở mục tùy chọn và ảnh selfie. Hệ thống ghi rõ nguồn đối chiếu riêng; không tuyên bố người đó thuộc giấy tờ mẫu. Nếu muốn đối chiếu khuôn mặt trên giấy tờ, để trống ảnh riêng và sử dụng ảnh giấy tờ được phép dùng. Ảnh phải chỉ có một khuôn mặt rõ. Ảnh chân dung trên thẻ quá nhỏ, lóa hoặc cũ có thể thất bại.

### C. Điểm khác biệt ChủVí

Ngay cả khi OCR đọc đủ và hai ảnh được mô hình đánh giá khớp, chọn câu trả lời: được hứa trả tiền và dự định giao tài khoản. Hệ thống hiển thị CẦN HỖ TRỢ cùng R1/R2. Đây là cảnh báo từ câu trả lời, không phải kết luận phát hiện được lừa đảo. Đổi câu trả lời sẽ xóa kết quả cũ; cần chạy lại.

Nếu chưa có ảnh hoặc mô hình chưa tải được, vẫn có thể chạy phần câu hỏi sau khi xác nhận đồng ý. Màn hình phải báo trung thực phần nào chưa chạy.

## Quy tắc

| Mã | Điều kiện | Kết quả |
|---|---|---|
| R1 | Có người hứa trả tiền/tặng quà để mở tài khoản | Cần hỗ trợ |
| R2 | Dự định giao mật khẩu, OTP hoặc quyền sử dụng | Nên dừng và trao đổi nhân viên |
| R3 | Làm theo yêu cầu người lạ | Cần hỗ trợ |
| R4 | Chưa hiểu/chưa tự quyết mục đích | Cần giải thích thêm |
| R5 | Có câu trả lời chưa rõ hoặc thiếu | Chưa được bỏ qua, cần hỗ trợ |

Không gán điểm rủi ro phần trăm vì chưa có dữ liệu hiệu chuẩn. Người gian lận có thể trả lời sai. Chỉ chuyển kiểm tra, không tự từ chối dịch vụ hoặc gắn nhãn phạm tội.

## Giới hạn và lưu trữ

- Chưa có liveness/chống ảnh chụp lại, phát hiện deepfake, xác thực chip NFC, kiểm tra căn cước thật hoặc đối chiếu dữ liệu dân cư. So khớp hai ảnh chỉ minh họa một thành phần của eKYC.
- OCR đọc đúng không có nghĩa thông tin hoặc giấy tờ là thật. Kết quả khớp không chứng minh sự tự nguyện.
- Ứng dụng không tự lưu hồ sơ khách hàng vào Excel/cơ sở dữ liệu, không gửi ảnh tới API xử lý bên ngoài. Tải mô hình lần đầu vẫn cần mạng. Không dùng public share cho ảnh nhạy cảm.
- Gradio tạo tệp tạm cho ảnh. Chương trình cấu hình dọn tệp hết hạn mỗi 10 phút khi chạy. Nút Xóa làm sạch giao diện và kết quả, không hứa xóa ngay mọi tệp tạm trên đĩa. Để dùng một thư mục dễ quản lý, đặt `GRADIO_TEMP_DIR` trước khi chạy; dừng ứng dụng rồi xóa đúng thư mục tạm do mình thiết lập khi kết thúc.
- Tab báo cáo chỉ chứa trạng thái, lý do cảnh báo và số đo khuôn mặt, không chứa tên, ngày sinh, số định danh đầy đủ hay ảnh. Vẫn xem đây là dữ liệu phiên cần bảo vệ.

## Lỗi thường gặp

- **Không tìm thấy Python:** cài Python 3.12 và Python Launcher, rồi mở lại cửa sổ.
- **Không tải được thư viện/mô hình:** kiểm tra mạng, tường lửa, dung lượng. Tải thử trước buổi trình bày. Không chuyển lỗi thành kết quả đạt.
- **OCR thiếu trường:** xem bảng văn bản gốc, dùng ảnh nét, chữ ngang và nhãn rõ. Phiếu mẫu dùng số giả lập 999123456789 chỉ cho thử phần mềm; không phải hồ sơ thật.
- **Không tìm thấy khuôn mặt:** chụp lại ảnh chỉ một người, đủ sáng, mặt nhìn thẳng. Không hạ kiểm tra để ép kết quả khớp.
- **Khớp nhầm/không khớp:** ghi nhận vào bảng kiểm thử; không tự quảng cáo chính xác tuyệt đối.
- **Hết RAM:** đóng ứng dụng khác, chạy lần lượt; không huấn luyện mô hình.
- **Cổng bận:** dừng phiên demo cũ. Gradio có thể chọn cổng tiếp theo, xem địa chỉ in trong cửa sổ.

## Kiểm thử

Chạy `python -m unittest discover -p "test_*.py" -v` trong thư mục này. Kiểm thử quy tắc và parser không cần mô hình; kiểm thử giao diện dùng kết quả mô phỏng chỉ để kiểm tra logic và được tách rõ khỏi đánh giá mô hình thật.

Khi viết báo cáo, ghi riêng: tỷ lệ trường OCR đúng trên bộ mẫu, các cặp ảnh so khớp đúng/sai, thời gian xử lý và các tình huống quy tắc. Không suy rộng thành hiệu quả chống gian lận thật. Chuẩn bị video dự phòng.

## Nguồn và phần đóng góp

- https://github.com/JaidedAI/EasyOCR — OCR, Apache-2.0.
- https://github.com/serengil/deepface — so khớp, MIT cho thư viện; cần kiểm tra riêng giấy phép mô hình khi dùng thương mại.
- https://github.com/gradio-app/gradio — giao diện, Apache-2.0.
- Ảnh mẫu: `skimage.data.astronaut`, ảnh NASA trong phạm vi công cộng theo mô tả của scikit-image; bản selfie mẫu chỉ giảm nhẹ độ sáng từ cùng ảnh. Nguồn: https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut .
- Phần riêng của bản mẫu: luồng ChủVí, quy tắc minh bạch, trạng thái kết quả và báo cáo, parser, bộ kiểm thử. Không tuyên bố tự xây dựng mô hình nhận dạng.

Các thư viện giữ giấy phép và điều kiện của tác giả; đây không phải bản cấp phép lại các mô hình đi kèm.

## Bản 1.1 — cải thiện ảnh chụp CCCD (19/10/2026)

- Mặc định giới hạn cạnh dài ảnh OCR ở 1280 px; cân bằng tốc độ và khả năng đọc chữ. Không phóng ảnh mờ để hứa hẹn phục hồi dữ liệu.
- Tự đề xuất cắt/căn phối cảnh qua viền tứ giác. Đây là thuật toán hình học, có thể cắt nhầm đồ vật hình chữ nhật. Luôn kiểm tra ảnh xem trước và tắt tự cắt nếu mất chữ.
- Có chọn xoay 0/90/180/270 độ. Không tự đoán chiều giấy tờ. Chụp sát mặt trước, chữ đủ lớn, đủ góc, tránh phản quang.
- Ghép dòng theo vị trí, lọc ký tự nhiễu và dòng điểm thấp; nhận nhãn song ngữ Số/No., Họ và tên/Full name, Ngày sinh/Date of birth. Không tự sửa chữ thành số trong số định danh; kiểm tra tính hợp lệ ngày.
- Chế độ mặc định một lượt. Chỉ bật tăng tương phản khi thiếu trường; tối đa thêm một lượt. Không ghép thông tin mâu thuẫn giữa hai lượt.
- OCR được trả về trước phần khuôn mặt. Có chế độ chỉ OCR để kiểm tra nhanh; chế độ này không tuyên bố đã xác minh danh tính.
- Phát hiện/căn mặt một lần mỗi ảnh, giữ yêu cầu đúng một khuôn mặt. Hiển thị thời gian OCR, nạp mô hình, khuôn mặt và tổng thời gian.
- Chỉ bật một bản demo cùng lúc. Cổng mặc định cố định 7860 để tránh vô tình mở bản cũ ở cổng khác. Dừng bản cũ bằng Ctrl+C trước khi chạy lại. Muốn đổi cổng, đặt CHUVI_PORT.

### Tham khảo Computer Vision Vietnam (CVS)

Tài liệu chính thức về OCR CCCD: https://docs.computervision.com.vn/v3/ocr/cmnd-cccd-passport-blx/
Tài liệu Face Matching: https://docs.computervision.com.vn/v3/face-matching/
Tài liệu EasyOCR: https://www.jaided.ai/easyocr/documentation/

CVS mô tả API chuyên biệt cho giấy tờ, ảnh cắt/căn chỉnh, trường dữ liệu và mã cảnh báo; khuyến nghị ảnh HD 1280x720. ChủVí chỉ tham khảo cách tổ chức luồng và kiểm tra đầu vào, KHÔNG dùng mô hình, API hoặc điểm đánh giá của CVS. Bản hiện tại vẫn là EasyOCR + DeepFace chạy CPU cục bộ. Không thể cam kết ngang chất lượng dịch vụ chuyên dụng.

Nếu sau này tích hợp CVS cần tài khoản/quyền API và thống nhất việc truyền ảnh tới nhà cung cấp. Bản này chưa thực hiện truyền ảnh và không chứa khóa API. Chưa có benchmark trên tập căn cước thật của người dùng; ảnh chụp màn hình kết quả lỗi không thay thế ảnh đầu vào để kiểm tra chính xác.
