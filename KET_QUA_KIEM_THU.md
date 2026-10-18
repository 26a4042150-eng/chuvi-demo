# Phạm vi kiểm thử bản demo ChủVí

## Đã kiểm tra

- 11 kiểm thử tự động cho parser, quy tắc, đồng ý xử lý ảnh, trạng thái khi công cụ lỗi, báo cáo không chứa thông tin định danh và khởi tạo giao diện.
- Kiểm tra phụ thuộc Python bằng `pip check`.
- Chạy EasyOCR thật trên phiếu dữ liệu giả lập: đọc đủ họ tên, ngày sinh và số giả lập 999123456789. Một số chữ khác trong văn bản thô vẫn đọc sai; không có tuyên bố chính xác tuyệt đối.
- Chạy DeepFace Facenet512 thật trên cùng ảnh mẫu NASA so với chính nó: kết quả khớp, khoảng cách 0.0, ngưỡng mặc định 0.3. Đây chỉ là kiểm tra đường chạy nhận dạng, không phải kiểm thử phân biệt các danh tính khác nhau.
- Mở giao diện Gradio trên trình duyệt cục bộ; kiểm tra nút ảnh mẫu và thao tác với các câu trả lời.
- Chạy toàn bộ luồng từ giao diện với phiếu giả lập và hai phiên bản ảnh NASA: OCR đủ ba trường, hai ảnh khớp với khoảng cách xấp xỉ 0.0020 (ngưỡng 0.3000), đồng thời tình huống giao tài khoản kích hoạt R1/R2/R3 và kết quả CẦN HỖ TRỢ. Đây vẫn chỉ là kiểm tra chức năng trên dữ liệu mẫu.

## Không được suy rộng

Chưa có tập dữ liệu đa dạng để đo tỷ lệ nhận nhầm/không nhận ra, chưa có đánh giá độc lập về chống gian lận, chưa có kiểm tra người thật hay dữ liệu dân cư. Hai ảnh chân dung đi kèm cùng xuất phát từ một ảnh gốc, một ảnh chỉ được giảm nhẹ độ sáng. Không dùng chúng làm bằng chứng độ chính xác eKYC. Quy tắc cảnh báo dựa trên tự khai, có thể bị người dùng trả lời sai.

## Đề nghị khi nhóm thực hành

Thử thêm ảnh được phép sử dụng của cùng người và khác người, ảnh thiếu sáng, giấy tờ mất góc và các câu trả lời chưa rõ. Ghi lại cả kết quả sai. Chỉ dùng dữ liệu giả lập hoặc có sự đồng ý; không đưa căn cước hoặc ảnh cá nhân vào kho mã nguồn công khai.
