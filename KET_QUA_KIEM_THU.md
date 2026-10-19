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

## Kiểm tra bản 1.1 (19/10/2026)

- 19 kiểm thử tự động đạt: thêm nhãn song ngữ, ngày không tồn tại, không tự sửa số định danh, ghép dòng/lọc nhiễu, xoay/giới hạn kích thước, tự cắt hình chữ nhật, OCR rỗng, xuất OCR trước khuôn mặt, chỉ OCR không chạy mặt.
- EasyOCR thật: phiếu mẫu cũ đọc đúng 3/3 trường; phiếu giả lập có nền và nhãn song ngữ kiểu CCCD đọc đúng 3/3 trường. Đây không phải giấy tờ thật hay đánh giá độ chính xác tổng thể.
- Một lần đo trên máy: bản cũ OCR phiếu mẫu (gồm nạp mô hình) 62.62 giây; bản mới 47.93 giây. Phiếu có nền chạy tiếp trong cùng tiến trình 16.57 giây. Khác biệt này chỉ là số đo tham khảo, không phải benchmark kiểm soát hay cam kết tốc độ.
- DeepFace thật trên hai biến thể ảnh NASA: khớp, khoảng cách 0.002036, ngưỡng 0.3; lần khởi động mô hình đo được 41.33 giây. Kết quả tương ứng kiểm tra cũ; chưa đánh giá khả năng phân biệt danh tính trên tập đa dạng.
- Chưa kiểm tra ảnh căn cước gốc của người dùng; ảnh đính kèm chỉ là ảnh chụp màn hình kết quả OCR. Không suy ra bản mới đã đọc đúng CCCD thật hoặc chống giả mạo.

### Đo thực tế qua giao diện Gradio sau khi khởi động lại

- Lượt đầu chạy đầy đủ trên bộ mẫu: 199.87 giây; riêng OCR 102.55 giây, trong đó nạp OCR 75.04 giây. Việc khởi động TensorFlow/Facenet cũng chậm. Các số đo qua giao diện cho thấy không thể dùng kết quả chạy script để hứa tốc độ nhanh.
- Lượt thứ hai cùng bộ mẫu: tổng 40.38 giây, OCR 34.06 giây, nạp mô hình OCR 0.00 giây. Đã kiểm tra nút được mở lại và cảnh báo R1/R2/R3 vẫn xuất hiện.
- Bản cục bộ vẫn chậm trên máy hiện tại; chưa giải quyết triệt để độ trễ, chưa đạt độ chính xác/tốc độ như dịch vụ OCR chuyên biệt. Cần thử lại ảnh gốc của người dùng trong máy để đánh giá khả năng đọc thực tế.
