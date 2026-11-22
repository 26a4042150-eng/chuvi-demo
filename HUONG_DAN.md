# Hướng dẫn ChủVí eKYC 2.0

> Hướng dẫn này mô tả giao diện Gradio cũ. Từ 22/11/2026, `CHAY_DEMO.bat` và `python app.py` chạy bản có đăng nhập, SQLite và xử lý hồ sơ ở cổng 7861. Xem [README.md](README.md) để dùng bản mới, tạo nhân viên và xem quyền/trạng thái. Phần lưu phiên, email và số bước dưới đây chỉ dùng tham khảo bản cũ.

## Mục tiêu

ChủVí — Đề xuất giải pháp ứng dụng eKYC kết hợp cảnh báo nguy cơ bị dẫn dụ khi mở tài khoản ngân hàng trực tuyến.

ChủVí minh họa luồng định danh và hỗ trợ quyền chủ động. Giao diện lấy cảm hứng từ cách CVS tách dịch vụ giấy tờ, khuôn mặt và liveness; không sao chép logo hoặc sử dụng API/mô hình thương mại của CVS.

## Cài và chạy

- Cài Python 3.12 64-bit và Python Launcher trên Windows.
- Mở toàn bộ thư mục trong VS Code. Ctrl+Shift+B chạy tác vụ có sẵn. Hoặc nhấp CHAY_DEMO.bat.
- Nếu dùng môi trường Python tự cài: `python -m pip install -r requirements.txt -c requirements-lock.txt`, sau đó `python app.py`.
- Cổng mặc định 7860; chỉ chạy một bản. Nếu muốn đổi, đặt CHUVI_PORT trước khi chạy.
- Lần đầu tạo môi trường, tải EasyOCR, Facenet512, hai trọng số MiniFASNet; cần mạng và dung lượng. Nạp Torch/TensorFlow lần đầu có thể mất vài phút trên máy này. Các bước được chạy riêng, không lặp OCR khi chỉ đổi câu hỏi.
- Máy đang dùng trong cuộc trò chuyện đã có môi trường và mô hình ở thư mục work; tệp chạy tận dụng chúng. Khi chia sẻ máy khác, môi trường được tạo lại, không gửi .venv hay mô hình qua GitHub.

## Thực hành theo 7 bước

### 1. Đồng ý & bắt đầu

Xác nhận có quyền sử dụng ảnh và đồng ý xử lý cục bộ. Chưa đồng ý không chạy công cụ ảnh. Có hướng dẫn hỗ trợ ở mọi màn hình; không bắt buộc hoàn tất định danh nếu đang bị dẫn dụ.

### 2. Giấy tờ tùy thân

Cung cấp ảnh mặt trước, mặt sau khác nhau. Chụp đủ góc, chữ rõ, đúng chiều, tránh lóa. Có xoay 0/90/180/270 độ, cắt phối cảnh hình học, một lượt OCR mặc định và một lượt tăng tương phản tùy chọn. Kiểm tra ảnh xem trước; tắt tự cắt nếu mất chữ.

EasyOCR vi/en CPU chỉ trích xuất họ tên, ngày sinh, số định danh 12 chữ số từ mặt trước. Không tự sửa chữ thành số hay đoán dữ liệu thiếu. Mặt sau chỉ được nhận và kiểm tra ảnh cơ bản, chưa OCR, nhận dạng đúng loại/mặt, chống sửa ghép hoặc xác nhận hai mặt cùng một thẻ. Không xem đủ ảnh là đã xác thực giấy tờ.

Bấm **Dùng phiếu mẫu hai mặt** để thử. Đây là phiếu lớp học có tên giả, không có quốc huy/chip/QR/cơ quan cấp thật; chân dung lấy từ ảnh NASA đi kèm skimage.data.astronaut. Không dùng ảnh mẫu đo độ chính xác căn cước.

### 3. Đối chiếu thông tin

Chỉ tới được bước này khi có đủ ba trường OCR. Người dùng kiểm tra với ảnh gốc rồi xác nhận. Nếu sai, quay lại chụp/xử lý lại. Xác nhận của người dùng không biến thông tin thành dữ liệu xác thực bởi cơ quan có thẩm quyền.

### 4. Chân dung & người thật

Chụp bằng camera hoặc tải ảnh được phép dùng, một khuôn mặt chính diện, đủ sáng. DeepFace + OpenCV kiểm tra một mặt, MiniFASNet tạo tín hiệu chống giả mạo ảnh tĩnh. Điểm mô hình không phải xác suất người thật và chưa hiệu chuẩn cho nhóm khách hàng cụ thể.

Ảnh mẫu là ảnh có sẵn, được kỳ vọng phải kiểm tra bổ sung. Một ảnh tĩnh hoặc một ảnh từ webcam không đủ chứng minh người dùng đang có mặt. Bản này chưa có video thử thách quay đầu ngẫu nhiên, nguồn camera tin cậy hoặc PAD đạt chứng nhận. Lỗi tải/chạy mô hình được ghi nhận chưa có kết quả, không tự cho đạt. Có thể đi sang bước so khớp để xem trạng thái, nhưng nếu không so khớp được hoặc điểm chưa trên 60% thì phải thử lại, không được sang bước 6.

### 5. So khớp khuôn mặt

Đối chiếu khuôn mặt trên chính ảnh mặt trước với ảnh chân dung đã kiểm tra ở bước 4. Facenet512 vẫn tính khoảng cách cosine. ChủVí hiện quy đổi thành điểm tương đồng %: clip(100 × (1 − khoảng cách), 0, 100), làm tròn 2 chữ số. Đây là quy ước hiển thị và ra quyết định của bản mẫu, không phải xác suất xác minh đúng hay điểm của CVS. Chỉ điểm trên 60,00% mới báo khớp và mở bước tiếp theo; đúng 60,00% hoặc thấp hơn bắt chụp lại/so khớp lại. Ngưỡng mới thay thế ngưỡng khoảng cách 0.3 trước đây. Nếu thiếu/nhiều mặt hoặc công cụ lỗi thì yêu cầu thử lại.

### 6. Cảnh báo ChủVí

Năm câu hỏi Q1–Q5 theo mục 4.2.1: giao tài khoản/thẻ, nhận tiền công, cung cấp mật khẩu/OTP/SIM, làm nhiệm vụ qua tuyển dụng online/Telegram và được người lạ hướng dẫn trực tiếp. Điểm Có tương ứng 3–2–3–2–2; Không là 0. Thấp: 0; Trung bình: 1–3 khi Q1/Q3 đều Không; Cao: từ 4 hoặc Q1/Q3 Có. Bắt buộc trả lời đủ Có/Không. Trang tổng hợp hiển thị điểm, mức, lý do và khuyến nghị; chưa có popup xác nhận hoặc chuyển nhân viên. Không dùng khuôn mặt để đo cảm xúc, nói dối hay ép buộc. Không kết luận người dùng gian lận.

### 7. Tổng hợp hồ sơ

- Có tín hiệu dẫn dụ: ưu tiên hỗ trợ quyền chủ động, dù khuôn mặt khớp.
- PAD không thuận lợi/lỗi hoặc mặt không khớp/lỗi: cần kiểm tra định danh bổ sung.
- Tín hiệu cục bộ đều thuận lợi: hoàn thành luồng minh họa, chờ xác minh bổ sung.
- Không trạng thái nào là phê duyệt eKYC hoặc mở tài khoản thật. NFC, giấy tờ thật, dữ liệu dân cư/ngân hàng và liveness đạt chuẩn luôn hiển thị chưa tích hợp/chưa xác nhận.

Báo cáo cho thuyết trình chỉ chứa trạng thái, thời gian và lý do cảnh báo. Không có họ tên, ngày sinh, số định danh, ảnh, đường dẫn hay hash ảnh.

## Phụ thuộc và lưu trữ

Đổi ảnh giấy tờ/cách xử lý xóa OCR và mọi kết quả phía sau. Đổi ảnh chân dung xóa kiểm tra chân dung, so khớp và cảnh báo. Đổi câu trả lời xóa kết quả cảnh báo/tổng hợp. Quay lại không tự chạy lại công cụ nếu đầu vào không đổi. Các phiên có trạng thái riêng.

Trạng thái phiên ở RAM, có thời hạn 1 giờ khi dùng Gradio; không tự tạo hồ sơ trên đĩa. Gradio vẫn tạo tệp tạm ảnh, cấu hình dọn hết hạn mỗi 10 phút khi đang chạy. Bắt đầu hồ sơ mới xóa giao diện/trạng thái, không hứa xóa ngay mọi tệp tạm. Có thể đặt GRADIO_TEMP_DIR, dừng app rồi xóa đúng thư mục tạm đã thiết lập khi thực hành xong. Không bật public share cho ảnh nhạy cảm.

## Nguồn chính thức để nhóm trích dẫn

- CVS OCR CCCD: https://docs.computervision.com.vn/v3/ocr/cmnd-cccd-passport-blx/
- CVS Face Matching: https://docs.computervision.com.vn/v3/face-matching/
- CVS Liveness: https://docs.computervision.com.vn/v2/liveness-verify/
- DeepFace và anti_spoofing: https://github.com/serengil/deepface
- Trọng số MiniFASNet: https://github.com/minivision-ai/Silent-Face-Anti-Spoofing
- EasyOCR: https://www.jaided.ai/easyocr/documentation/

Nếu tích hợp CVS thật cần tài khoản/quyền API và đồng ý riêng trước khi gửi ảnh sang nhà cung cấp. Bản này chưa gửi ảnh tới dịch vụ bên ngoài. Tham khảo tài liệu không đồng nghĩa đạt chất lượng hay chứng nhận của CVS.


## Điều hướng trên thanh menu

Có thể chọn bước đang xem và mọi bước đã mở để xem lại thông tin. Ví dụ đã tới bước 3 thì chọn được 1, 2, 3; không mở được 4–7. Quay lại giữ nguyên dữ liệu. Vòng tròn xanh có dấu tích biểu thị bước hoàn thành, đỏ biểu thị bước đang thực hiện chưa hoàn thành, xám là bước chưa mở. Đổi ảnh/thông tin sẽ xóa kết quả phụ thuộc và khóa lại các bước cần xử lý lại.

Bước đã hoàn thành luôn giữ vòng tròn xanh khi xem lại; nền sáng đánh dấu màn hình đang xem.

## Chuẩn bị OCR và tốc độ

Chờ thông báo địa chỉ web sau khi mô hình nạp và chạy thử bằng phiếu giả lập. Mỗi ảnh mới vẫn được OCR thật, không dùng kết quả mẫu thay thế. Mục tiêu 5–10 giây áp dụng cho chế độ một lượt khi đã sẵn sàng, không cam kết cho mọi ảnh/máy. Ảnh quá nhỏ, mờ hoặc xoay sai cần chụp/chỉnh lại. Chế độ “Thử kỹ hơn” có thể chạy hai lượt và lâu hơn.


## Cập nhật OCR hai mặt
Đọc OCR mặt trước và mặt sau. Kiểm tra dấu hiệu văn bản của căn cước ở đúng mặt; ảnh không đủ dấu hiệu hoặc có số định danh mâu thuẫn bị giữ tại bước giấy tờ. Mặt sau hiển thị văn bản OCR và ngày cấp/hết hạn nếu đọc được. Kiểm tra theo quy tắc chưa xác thực giấy tờ thật/giả, chưa bảo đảm hai ảnh cùng thẻ. Ảnh mờ hoặc xoay sai có thể bị từ chối. Phiếu mẫu cũ không phải căn cước sẽ bị từ chối. Các mô tả cũ chỉ nhận ảnh mặt sau là lịch sử trước cập nhật này.


## Luồng hiện tại sau khi gộp chân dung và so khớp
Giao diện gồm 6 bước: Đồng ý → Giấy tờ → Đối chiếu → Chân dung & so khớp → Cảnh báo ChủVí → Kết quả. Ở bước 4, chụp hoặc tải chân dung rồi bấm So khớp khuôn mặt một lần để chạy kiểm tra chân dung và so khớp. Chỉ điểm trên 60% mới được sang câu hỏi. Các mô tả 7 bước trước đó là lịch sử phiên bản cũ.
