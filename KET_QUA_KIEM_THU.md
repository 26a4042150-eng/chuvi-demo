# Kiểm thử ChủVí

## Lần chạy kiểm tra lại sau khi tạo tài khoản demo

- Toàn bộ `unittest discover`: **102/102 đạt**, 31,661 giây, mã thoát 0. Bao gồm kiểm tra đủ 128 tổ hợp của bộ 7 câu, phân quyền, nộp/bổ sung/nộp lại, thông báo, dữ liệu sau khởi động lại và tương thích bản nộp cũ.
- `tools/check_portal_ui.py`: **PASS** trên Chrome; không có lỗi JavaScript. Kiểm tra T1–T4, mức Trung bình/Cao, tải lại, escape HTML, xác nhận trước khi nộp, màn hình điện thoại, tiếp nhận và yêu cầu bổ sung. Dữ liệu kiểm thử nằm trong SQLite tạm riêng.
- `pip check`: không có yêu cầu thư viện bị xung đột. `git diff --check`: mã thoát 0; chỉ thông báo chuẩn hóa LF/CRLF của Git trên Windows.
- Vẫn có `ResourceWarning: unclosed event loop` trong bộ kiểm thử Gradio cũ; không làm thất bại kiểm thử. OCR/so khớp trong kiểm thử luồng được giả lập, nên lần chạy này không xác nhận độ chính xác mô hình trên ảnh thực tế.
- Đối chiếu lại các API, kho hồ sơ và giao diện hiện tại: chưa có chat theo hồ sơ, dashboard thống kê, thanh toán sandbox hay kiểm tra mã băm toàn vẹn bản nộp. Mã băm mật khẩu/phiên đăng nhập và kiểm tra ảnh đầu vào hiện có không thay thế chức năng toàn vẹn hồ sơ.
- Kết luận phần mềm: **dòng 2, 10, 11, 12, 13 đạt trong phạm vi đã triển khai; dòng 21 và 25 mới hoàn thành một phần**, chưa đủ điều kiện đánh dấu hoàn thành toàn bộ. Các phần viết báo cáo/dự toán (dòng 22, 27) chưa được nghiệm thu trong lần kiểm tra code này.

## Tích hợp bộ câu hỏi theo hoàn cảnh — 28/11/2026

- Nguồn yêu cầu: tài liệu [BTL_CNDVTC, tab bộ câu hỏi cảnh báo của Hồng](https://docs.google.com/document/d/1560MG8fAMv-VBNGEEJYNKVqkuwDWqcliy6bq9aWKtcw/edit?tab=t.bcan9f5zls2h). Portal dùng bộ `ChuVi-context-1.0`: 7 câu, 3 nhóm, tự luận T1–T4 theo điều kiện. Phần tự luận không chấm điểm; tối đa 500 ký tự/ô, kèm nhắc bảo mật.
- `.venv/runtime/python.exe -m unittest discover -s . -p "test_*.py" -q`: **102 kiểm thử đạt**, 30,478 giây, mã thoát 0. Còn `ResourceWarning: unclosed event loop` từ bộ Gradio cũ; không có kiểm thử thất bại. Bộ quy tắc kiểm tra đủ **128 tổ hợp**: 1 Thấp, 4 Trung bình, 123 Cao; 112 tổ hợp có dấu hiệu trực tiếp, 11 Cao do tích lũy.
- Đã kiểm tra bằng HTTP/SQLite: thiếu/sai câu trả lời, phiên bản cũ, tự luận không phù hợp/quá dài; chặn nộp chưa xác nhận; lưu nguyên văn xác nhận kèm mức, phiên bản quy tắc, thời điểm và người xác nhận; lưu tự luận riêng theo từng lần nộp; phân quyền; nộp lại giữ nguyên bản trước; chặn revision cũ; ưu tiên hàng đợi mức Cao; xác nhận và ghi nhận hủy yêu cầu mức Cao. Nháp 5 câu phải trả lời lại trước khi nộp; bản đã nộp trước nâng cấp vẫn đọc được.
- `.venv/runtime/python.exe tools/check_portal_ui.py`: **PASS** trên Chrome chạy tự động. Đã kiểm tra điều kiện hiện/ẩn và xóa ô tự luận, kết quả Trung bình/Cao, tải lại dữ liệu, hiển thị văn bản chứa thẻ script an toàn, khóa nút trước xác nhận, gửi hồ sơ, nhân viên tiếp nhận và yêu cầu bổ sung. Không có lỗi JavaScript; màn hình 390px không tràn ngang. Đã xem ảnh chụp màn hình điện thoại và trang nhân viên trong `.venv/ui-check/`.
- `pip check`: không có xung đột yêu cầu thư viện. Import EasyOCR và DeepFace thành công sau khi nạp cấu hình thư mục mô hình của ứng dụng. Môi trường Python portable nằm trong `.venv/runtime`; hai tệp BAT đã nhận diện môi trường này. Trọng số mô hình còn có thể cần tải trong lần sử dụng đầu tiên.
- Kiểm thử luồng dùng kết quả OCR/so khớp giả lập và dữ liệu tạm riêng; **không phải phép đo độ chính xác mô hình**. Không sửa hồ sơ người dùng, không gửi email và không thực hiện giao dịch thật. Báo cáo JSON tải xuống không chứa nội dung tự luận.

| Công việc phần mềm của Tín | Kết quả trong repo |
|---|---|
| Dòng 2: rà soát dữ liệu, quyền và trạng thái | Đã đối chiếu và kiểm thử lại |
| Dòng 10: tài khoản, hai phân hệ, phân quyền, lưu hồ sơ | Có sẵn; kiểm thử hồi quy đạt |
| Dòng 11: kịch bản và dữ liệu mẫu | Bổ sung HC01–HC17 và 7 mẫu JSON mới |
| Dòng 12: câu hỏi mới, giải thích và xác nhận | Đã tích hợp vào API, giao diện, hồ sơ và bản nộp |
| Dòng 13: gửi yêu cầu, trạng thái, thông báo | Đã nối bộ câu hỏi mới vào luồng hiện có; kiểm thử đạt |
| Dòng 21: tích hợp toàn bộ chức năng | Đã chạy luồng hiện có; chưa thể nghiệm thu toàn bộ khi thiếu chat, dashboard, thanh toán sandbox, mã băm toàn vẹn |
| Dòng 25: kiểm thử hệ thống và tổng hợp kết quả | Đã ghi kết quả cho mã hiện có; cần kiểm thử bổ sung khi các mô-đun còn thiếu được bàn giao |

Các dòng viết Chương II/III không thuộc yêu cầu thực hiện trong phần mềm. Chưa cập nhật trạng thái trên Google Sheet hoặc sửa báo cáo Google Docs.

## Rà soát hai task của Tín — 23/11/2026

- Chạy lại `python -m unittest discover -s . -p "test_*.py" -q`: **92 kiểm thử đạt**, 142,026 giây, mã thoát 0. Có cảnh báo `ResourceWarning: unclosed event loop` từ bộ kiểm thử giao diện cũ; không có kiểm thử thất bại.
- Đối chiếu 6 mẫu câu trả lời và 2 mẫu văn bản OCR trong `samples/kich_ban_mau.json` bằng `evaluate_rules` và `parse_fields`: **8/8 đúng kết quả mong đợi**, gồm trường hợp phải từ chối dữ liệu thiếu.
- Đã bổ sung `KICH_BAN_KIEM_THU.md`: 20 kịch bản, hướng dẫn dữ liệu thử riêng và hợp đồng API để bàn giao cho người làm giao diện. Không thay code chạy ứng dụng hoặc dữ liệu người dùng trong lần rà soát này.
- Phạm vi hoàn thành: chức năng nền của dòng 10 và việc chuẩn bị kịch bản/dữ liệu của dòng 11. Giao diện ngân hàng cuối cùng và bộ câu hỏi theo hoàn cảnh chưa được tích hợp trong đợt này; phải chạy lại kịch bản liên quan khi nhận bản đó. Không dùng kết quả giả lập để đánh giá độ chính xác OCR/sinh trắc học.

## Tách danh sách và trang tạo hồ sơ — 22/11/2026

- Ba nhóm kiểm tra trình duyệt Edge đều đạt: điều hướng danh sách/trang hồ sơ, OCR và xác nhận, đăng nhập/phân quyền. Dùng tài khoản và cơ sở dữ liệu kiểm thử riêng.
- Đã kiểm tra: đăng nhập về danh sách của chính khách; thông báo khi chưa có hồ sơ; lỗi tạo hồ sơ; bấm tạo liên tiếp chỉ tạo một bản; trang riêng có 5 bước; tải lại giữ đúng hồ sơ; nút quay lại/tiến tới của trình duyệt; mở tiếp nháp; giữ biểu mẫu khi danh sách tự cập nhật; phản hồi tải chậm không mở lại hồ sơ đã rời; chặn đường dẫn hồ sơ người khác; luồng nhân viên tiếp nhận và yêu cầu bổ sung.
- Đã xem ảnh chụp trang trống, trang tạo hồ sơ và giao diện điện thoại 390px. Không có lỗi JavaScript hoặc tràn chiều ngang. Trang đang chạy ở cổng 7861 đã phục vụ giao diện mới; phần máy chủ và dữ liệu hồ sơ hiện có không thay đổi trong đợt này.

## Gộp OCR và xác nhận trong bước Giấy tờ — 22/11/2026

- `python -m unittest test_portal -v`: **11 kiểm thử API đạt**, gồm kiểm tra mới: xử lý bộ ảnh khác phải xóa xác nhận/kết quả phụ thuộc; máy chủ chặn chân dung, cảnh báo và nộp hồ sơ cho đến khi xác nhận lại.
- Đã chạy kiểm tra trên Edge với OCR giả lập và cơ sở dữ liệu riêng: giao diện có 5 bước; OCR và xác nhận cùng ở bước 2; chọn ảnh mới khóa xác nhận; OCR thiếu thông tin không có nút tiếp tục; tải lại vẫn giữ kết quả đã lưu; quay lại từ Chân dung về đúng Giấy tờ, rồi về Đồng ý.
- Đã xem ảnh giao diện ở màn hình rộng và điện thoại 390px; không tràn chiều ngang, không có lỗi JavaScript. Trang đang chạy ở cổng 7861 đã phục vụ mã giao diện mới. Mô hình OCR và dữ liệu hồ sơ thực tế không được sửa trong đợt này.

## Bản phân quyền và quản lý hồ sơ — 22/11/2026

- **91 kiểm thử tự động đạt** (81 kiểm thử cũ + 10 mới), chạy bằng `python -m unittest discover -s . -p "test_*.py" -q`; thời gian 204,256 giây. Bộ Gradio cũ còn phát cảnh báo vòng lặp asyncio chưa đóng khi kết thúc; không có kiểm thử thất bại.
- Kiểm thử mới dùng HTTP/SQLite thật trong thư mục tạm: đăng ký/đăng nhập/đăng xuất, CSRF, hạn chế thử mật khẩu, chặn tự cấp quyền nhân viên, quyền sở hữu hồ sơ, ngăn bỏ bước, yêu cầu xác nhận cảnh báo, tiếp nhận đồng thời, phiên bản nộp lại, bổ sung/trả kết quả, thông báo riêng và dữ liệu còn sau khởi động lại.
- Đã kiểm tra trực tiếp bằng trình duyệt Edge tự động: đăng ký khách, đăng nhập hai vai trò ở hai phiên riêng, mở đúng phân hệ, lưu bước khi tải lại, chặn khách dùng thao tác nhân viên, chặn nhân viên xem nháp chưa nộp, đăng xuất hết quyền và chiều rộng điện thoại 390px. Không có lỗi JavaScript. Đã xem ảnh chụp hai phân hệ.
- Các phép kiểm thử luồng mới thay OCR/chân dung/so khớp bằng dữ liệu kiểm thử; không dùng chúng để kết luận độ chính xác sinh trắc học. Không gửi email thật, không mở tài khoản ngân hàng thật.

## Kết quả lịch sử — 19/10/2026

Phần dưới ghi nhận phiên kiểm thử cũ, không phải kết quả đo lại ngày 22/11. Ngưỡng/cách hiển thị cũ được nêu ở đây chỉ có giá trị lịch sử; xem `core.py` và README cho cấu hình hiện hành.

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

Cập nhật kiểm thử điều hướng theo bước cao nhất đã mở: chuyển qua lại 1–2–3 khi đã tới 3, chặn 4–7; giữ dữ liệu khi xem lại; khóa lại bước phụ thuộc khi đổi đầu vào; kiểm tra biểu tượng trạng thái. Tổng hiện tại: 37 kiểm thử đạt. Kiểm thử mô hình sử dụng dữ liệu giả lập, không đánh giá độ chính xác sinh trắc học.

Kiểm thử hồi quy: quay từ bước 2 về bước 1 vẫn giữ dấu tích xanh của bước 1, bước 2 đỏ và bước 3 bị khóa.

## Đo tốc độ OCR ngày 20/10/2026

Đo thật trên CPU của máy hiện tại, không dùng dữ liệu cá nhân. EasyOCR giữ nguyên trọng số; tìm vùng chữ ở canvas 768 px, nhận dạng từ ảnh chuẩn hóa gốc. Mô hình đã nạp và làm nóng trước khi đo. Kết quả OCR không được cache.

| Dữ liệu giả lập | Lượt | Thời gian OCR | Số trường đúng |
|---|---:|---:|---:|
| front_ekyc_demo.png | 1 | 9,62 giây | 3/3 |
| front_ekyc_demo.png | 2 | 7,93 giây | 3/3 |
| front_ekyc_demo.png | 3 | 6,91 giây | 3/3 |
| phieu_du_lieu_mau.png | 1 | 9,26 giây | 3/3 |

Nạp và làm nóng trong phép đo mất 26,76 giây, chưa tính thời gian khởi động tiến trình/import thư viện. Không cộng thời gian chuẩn bị này vào các lượt OCR đã sẵn sàng. Trước tối ưu, một lượt canvas 1280 trên mẫu đầu mất 12,97 giây. Không phải so sánh kiểm soát hoàn toàn vì tải CPU thay đổi. Mục tiêu 5–10 giây chưa được xác nhận trên căn cước thật hay ảnh khó; chế độ thử kỹ hơn có thể vượt 10 giây. Chưa đánh giá tác động độ chính xác trên tập dữ liệu độc lập.

Kiểm tra qua giao diện Gradio sau khi khởi động sẵn mô hình: phiếu front_ekyc_demo.png đọc đúng 3/3 trường, thời gian OCR hiển thị 9,93 giây. 37 kiểm thử tự động đạt.


## OCR hai mặt và ảnh xem trước — 25/10/2026
Đọc theo lô các vùng chữ có độ dài gần nhau; một lượt phát hiện chữ mỗi mặt, chỉ dò chiều khi cần. Bộ phiếu giả lập hai mặt sau khi nạp mô hình: 7,37 giây và 9,30 giây cho hai mặt, đọc đủ 3/3 trường mặt trước. Bộ mẫu này không phải căn cước và vẫn bị bộ kiểm tra loại giấy tờ từ chối. Chưa đo trên căn cước thật; không cam kết mọi ảnh dưới 10 giây. 47 kiểm thử đạt. Khung Ảnh sau khi xử lý hiển thị hai mặt cạnh nhau.
