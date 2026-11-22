# Bàn giao hai task của Tín — 23/11/2026

## 1. Phạm vi và thứ tự làm

| Task | Đầu ra | Phụ thuộc giao diện của Vanh? |
|---|---|---|
| Dòng 10: Đăng nhập, hai phân hệ, phân quyền và lưu hồ sơ | API đăng nhập; khách chỉ xem hồ sơ của mình; nhân viên nhận và xử lý hồ sơ; lưu SQLite và tiếp tục nháp | Không. Đã có màn hình cơ bản để dùng thử; Vanh có thể thay giao diện và giữ API |
| Dòng 11: Lập kịch bản kiểm thử và chuẩn bị dữ liệu mẫu | Bảng bên dưới, dữ liệu JSON, ảnh mẫu và các kiểm thử tự động trong repo | Không. Có thể chốt kịch bản/dữ liệu trước; nghiệm thu giao diện cuối cùng sau khi Vanh ghép xong |

Thứ tự: kiểm tra dữ liệu/quyền → chạy kiểm thử API → bàn giao kịch bản và dữ liệu → Vanh ghép giao diện → chạy lại các thao tác trên giao diện cuối. Hoàn thành task chuẩn bị kiểm thử không đồng nghĩa đã nghiệm thu mọi chức năng mở rộng.

## 2. Chuẩn bị dữ liệu

- Tạo hai tài khoản khách khác nhau và hai nhân viên trong **môi trường thử riêng**. Tự đặt mật khẩu; không dùng dữ liệu khách thật. Dùng hai trình duyệt hoặc cửa sổ ẩn danh để tách phiên.
- Khi thử thủ công, đặt `CHUVI_DATA_DIR` sang một thư mục thử riêng và `CHUVI_PORT=7862` trước khi chạy `python portal.py`. Tạo nhân viên bằng `python portal.py --create-staff ten_nhan_vien` với cùng `CHUVI_DATA_DIR`. Không dùng cổng nếu đã có ứng dụng khác chạy.
- `samples/kich_ban_mau.json` chứa câu trả lời và kết quả mong đợi cho trường hợp thông thường, được hứa trả tiền, giao tài khoản, lộ OTP, thiếu câu trả lời; kèm văn bản OCR giả lập đủ/thiếu thông tin.
- `samples/front_ekyc_demo.png`, `back_ekyc_demo.png` là phiếu thực hành, **không phải căn cước**. Bộ kiểm tra loại giấy tờ hiện tại có thể từ chối; dùng để thử thông báo/chặn sai loại, không coi là đầu vào bảo đảm qua mọi bước.
- `samples/chan_dung_mau.png`, `selfie_mau.png` là ảnh mẫu cùng nguồn NASA; không dùng để chứng minh liveness hoặc độ chính xác nhận diện.
- Kiểm thử luồng đầy đủ trong `test_portal.py` tạo ảnh và giả lập kết quả OCR/so khớp trong thư mục tạm. Không bật giả lập này trong ứng dụng thật, không ghi hồ sơ giả vào dữ liệu hiện tại.

JSON dùng bộ 5 câu hỏi hiện có: Q1 giao tài khoản; Q2 được trả tiền; Q3 giao mật khẩu/OTP/SIM; Q4 tuyển dụng online/làm nhiệm vụ; Q5 làm theo người lạ. Khi nhận bộ câu hỏi mới của Hồng, cập nhật dữ liệu và kết quả mong đợi trước khi kiểm thử bản tích hợp.

## 3. Kịch bản và điều kiện đạt

| Mã | Thao tác / dữ liệu | Kết quả cần đạt | Cách kiểm tra hiện có |
|---|---|---|---|
| TK01 | Đăng ký khách, đăng nhập đúng/sai mật khẩu, đăng xuất | Đúng mới vào được; đăng xuất mất quyền; không tự chọn vai trò nhân viên | `test_portal.py` |
| TK02 | Khách A chưa có hồ sơ đăng nhập | Danh sách trống, có hướng dẫn và nút Tạo hồ sơ | Trình duyệt |
| TK03 | Bấm Tạo hồ sơ rồi quay lại danh sách | Trang riêng 5 bước, có nháp của A và có thể làm tiếp | Trình duyệt |
| TK04 | Khách B mở mã/đường dẫn hồ sơ của A | Không xem/sửa được; danh sách B không chứa hồ sơ A | API + trình duyệt |
| TK05 | Khách gọi thao tác nhân viên; nhân viên tạo hồ sơ khách | Máy chủ từ chối, kể cả gọi API trực tiếp | `test_portal.py` |
| TK06 | Lưu bước Đồng ý, đăng nhập lại hoặc mở lại cơ sở dữ liệu | Nháp và bước đã lưu còn nguyên; mật khẩu không lưu dạng đọc được | API + trình duyệt |
| TK07 | Chưa đồng ý, thiếu ảnh, hai ảnh giống nhau hoặc không phải giấy tờ phù hợp | Chặn xử lý/chuyển bước tương ứng; không tự điền thông tin thiếu | Bộ test workflow/document |
| TK08 | OCR thiếu tên/ngày sinh/số định danh; dùng mẫu OCR02 | Không xác nhận đối chiếu hoặc sang chân dung | Bộ test workflow/document + trình duyệt |
| TK09 | OCR đầy đủ nhưng chưa tích xác nhận; sau đó đổi ảnh | Chặn đi tiếp; đổi ảnh phải xử lý và xác nhận lại | API + trình duyệt |
| TK10 | Mẫu R01: cả 5 câu Không | Điểm 0, Thấp; không tuyên bố an toàn tuyệt đối hay phê duyệt tài khoản | `test_core.py` + JSON |
| TK11 | Mẫu R02: chỉ Q2 Có | Điểm 2, Trung bình, giải thích việc được hứa trả tiền | `test_core.py` + JSON |
| TK12 | Mẫu R03/R04/R05: giao tài khoản, OTP hoặc nhiều dấu hiệu | Cao; lý do tương ứng và hướng dẫn liên hệ ngân hàng | `test_core.py` + JSON |
| TK13 | Mẫu R06: bỏ một câu trả lời | Không chấm thành rủi ro Thấp; yêu cầu trả lời đủ | `test_core.py` + JSON |
| TK14 | Gửi khi thiếu bước hoặc chưa xác nhận cảnh báo | Máy chủ từ chối; chỉ gửi khi đủ điều kiện | `test_portal.py` |
| TK15 | Gửi hồ sơ; hai nhân viên cùng nhận | Chỉ một người nhận thành công; người khác không xem nội dung đã giao | `test_portal.py` |
| TK16 | Nhân viên yêu cầu bổ sung → khách sửa → nộp lại | Cần bổ sung → Đã gửi; tăng phiên bản, giữ bản nộp trước | `test_portal.py` |
| TK17 | Nhân viên nhận lại, ghi phản hồi và kết thúc | Khách thấy kết quả/thông báo/lịch sử; hồ sơ đã kết thúc không sửa tiếp | `test_portal.py` |
| TK18 | Khách B đọc thông báo của A | Máy chủ từ chối; chỉ A đánh dấu đã đọc được | `test_portal.py` |
| TK19 | Gửi thao tác dùng phiên bản cũ; rút hồ sơ | Báo xung đột khi dữ liệu cũ; hồ sơ đã rút không sửa tiếp | `test_portal.py` |
| TK20 | Tải lại trang, Back/Forward, bấm tạo liên tiếp, điện thoại | Đúng hồ sơ, không tạo trùng do bấm liên tiếp; không tràn ngang | Trình duyệt |

Các dòng “Trình duyệt” cần được chạy lại khi Vanh thay giao diện. Không đánh dấu đạt cho giao diện chưa được tích hợp. Khi ghi kết quả, dùng các cột: mã kịch bản, ngày, người chạy, bản commit, thực tế, Đạt/Không đạt/Chưa chạy, ảnh minh chứng hoặc lỗi.

## 4. Bàn giao cho Vanh

- `GET /api/me`: thông tin người dùng/vai trò và CSRF; không phân quyền chỉ bằng ẩn nút.
- `GET /api/profiles`: danh sách được phép xem; `POST /api/profiles`: tạo nháp cho khách.
- `GET /api/profiles/{id}`: chi tiết hồ sơ theo quyền; `POST /api/profiles/{id}/action`: thao tác kèm `revision` hiện tại.
- Các hành động nhân viên: `receive`, `request_info`, `close`; các hành động khách gồm `consent`, `review`, `risk`, `submit`, `withdraw`, `back`. Xem tham số cụ thể trong `portal.py` và `test_portal.py`.
- Gửi cookie phiên và header `X-CSRF-Token` cho thao tác thay đổi dữ liệu. Xử lý 401 bằng đăng nhập lại, 403/404 bằng thông báo không có quyền/không tìm thấy, 409 bằng tải lại hồ sơ trước khi thao tác.
- Giữ các trạng thái: `draft`, `submitted`, `in_review`, `needs_info`, `closed`, `withdrawn`. Không thêm cột/trạng thái hoặc đổi hợp đồng API mà chưa đồng bộ phần máy chủ.
- Chat trực tiếp, dashboard, thanh toán và bộ câu hỏi mới là các hạng mục riêng, chưa nằm trong kết luận hoàn thành hai task này.

## 5. Chạy kiểm thử

Tại thư mục dự án với môi trường đã cài thư viện:

```powershell
python -m unittest test_portal -v
python -m unittest discover -s . -p "test_*.py" -q
```

Kiểm thử API tự tạo tài khoản và SQLite trong thư mục tạm rồi dọn sau khi xong. Kết quả chạy được ghi trong `KET_QUA_KIEM_THU.md`. Không dùng kết quả giả lập để khẳng định mô hình OCR/sinh trắc học chính xác trong thực tế.
