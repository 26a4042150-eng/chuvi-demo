# ChủVí — eKYC và cảnh báo nguy cơ bị dẫn dụ

Bản minh họa Python có hai phân hệ khách hàng/nhân viên; không phê duyệt eKYC hoặc mở tài khoản ngân hàng thật.

## Bản mở rộng của Tín — 22/11/2026

- Đăng ký khách hàng, đăng nhập và phân quyền ở máy chủ.
- Lưu tài khoản, hồ sơ đang làm và kết quả vào SQLite; đăng nhập lại để tiếp tục.
- Giữ các hàm OCR, kiểm tra chân dung, so khớp, chấm cảnh báo hiện có; gộp đối chiếu vào bước Giấy tờ để còn năm bước trên giao diện.
- Khách xác nhận đã đọc cảnh báo rồi gửi yêu cầu xem xét trong hệ thống.
- Nhân viên nhận hồ sơ, yêu cầu bổ sung hoặc gửi kết quả; khách theo dõi trạng thái và thông báo.
- Lưu phiên bản từng lần nộp cùng thời điểm xác nhận, lịch sử xử lý và phản hồi.

Màn hình chính mới dùng FastAPI và HTML/JavaScript để mọi truy cập hồ sơ đều đi qua kiểm tra quyền. `workflow.py`, `engines.py`, các bộ kiểm thử và giao diện Gradio cũ trong `build_app()` vẫn được giữ để đối chiếu.

## Năm bước
1. Đồng ý xử lý dữ liệu.
2. Nhận hai mặt giấy tờ, chạy OCR, hiển thị thông tin ngay bên dưới để khách đối chiếu và tích xác nhận. Nếu đổi ảnh, phải xử lý lại trước khi xác nhận.
3. Chụp webcam, phân tích chân dung và so khớp khuôn mặt.
4. Bảy câu hỏi cảnh báo theo hoàn cảnh H1.1–H3.3, trọng số 2–2–2–3–3–3–2, tối đa 17 điểm. Có ở H2.2/H3.1/H3.2 hoặc tổng từ 4 là Cao; 2 là Trung bình; 0 là Thấp. Các ô tự luận T1–T4 hiện theo hoàn cảnh, tối đa 500 ký tự/ô, không bắt buộc và không chấm điểm.
5. Báo cáo dữ liệu, kết quả xử lý và phân tích cảnh báo; nộp hoặc lưu nháp.

Khách chỉ được sang Chân dung sau khi xác nhận thông tin. Quay lại từ Chân dung sẽ mở lại Giấy tờ cùng kết quả OCR đã lưu. Hồ sơ đang làm từ bản sáu bước vẫn tiếp tục được; trạng thái nội bộ được giữ tương thích với dữ liệu cũ.

Điểm khuôn mặt hiển thị là điểm quy đổi, không phải xác suất chính xác. Ngưỡng và phép quy đổi được giữ. Portal sử dụng bộ câu hỏi theo hoàn cảnh trong `risk_rules.py`; bản Gradio cũ vẫn dùng 5 câu hỏi để đối chiếu. Chưa xác thực NFC, dữ liệu dân cư hay liveness đạt chuẩn.

## Bộ câu hỏi theo hoàn cảnh — 28/11/2026

- Nguồn: [BTL_CNDVTC, Hồng → bộ câu hỏi cảnh báo](https://docs.google.com/document/d/1560MG8fAMv-VBNGEEJYNKVqkuwDWqcliy6bq9aWKtcw/edit?tab=t.bcan9f5zls2h). Mã phiên bản: `ChuVi-context-1.0`.
- `GET /api/questionnaire` cung cấp nội dung, mã câu, nhóm, trọng số, tự luận và nhắc bảo mật. Khi gửi hành động `risk`, truyền `questionnaire_version`, mảng `answers` đúng thứ tự catalog và `essays` dạng `{ "T2": "..." }`. Máy chủ tự tính toàn bộ điểm/mức; từ chối thiếu câu, phiên bản sai, tự luận quá dài hoặc không đúng hoàn cảnh.
- T1 hiện khi cả 7 câu Không; T2 khi H1.1/H1.2 Có; T3 khi H2.1/H2.2 Có; T4 khi H3.1/H3.2/H3.3 Có. Nhiều hoàn cảnh hiện đồng thời T2–T4 và ẩn T1. Khi một ô bị ẩn, nội dung cũ của ô đó được bỏ.
- Mỗi mức có giải thích và câu xác nhận riêng. Nút nộp bị khóa đến khi tích xác nhận. Mức Cao có thêm lựa chọn hủy yêu cầu; hủy cũng lưu xác nhận. Không tự mở tài khoản hoặc tự kết luận gian lận.
- Bản nộp lưu phiên bản câu hỏi, từng câu trả lời/điểm, các mô tả tự luận, thời điểm/người xác nhận và nguyên văn nội dung đã xác nhận. Nhân viên được giao xem được thông tin này. Hàng đợi chỉ lộ mức cảnh báo cùng metadata hồ sơ, ưu tiên Cao rồi Trung bình rồi Thấp.
- Nháp cũ 5 câu phải làm lại bước Cảnh báo trước khi nộp; các bản đã nộp cũ vẫn được giữ. Báo cáo kiểm tra JSON tải về không chứa tự luận; tự luận chỉ có trong chi tiết hồ sơ có phân quyền.
- Chat, dashboard, thanh toán sandbox và kiểm tra mã băm toàn vẹn lúc nộp vẫn cần mô-đun bàn giao của Vanh/Tùng; chưa nghiệm thu tích hợp các phần đó.

## Chạy
1. Chạy `CHAY_DEMO.bat` hoặc Ctrl+Shift+B trong VS Code. Trang mới mở tại **http://127.0.0.1:7861** (có thể đổi bằng `CHUVI_PORT`).
2. Chọn **Đăng ký khách hàng**, tự đặt tên đăng nhập và mật khẩu ít nhất 10 ký tự.
3. Để thử phân hệ ngân hàng: chạy `TAO_NHAN_VIEN.bat`, tự nhập mật khẩu hai lần. Tên đăng nhập được tạo là **nhanvien**. Không có mật khẩu mặc định.
4. Dùng cửa sổ ẩn danh/trình duyệt khác đăng nhập nhân viên để thử hai vai trò đồng thời. Hai tab cùng trình duyệt dùng chung phiên đăng nhập.

Sau khi đăng nhập, khách vào **Hồ sơ của tôi**, chỉ thấy danh sách hồ sơ của mình. **Tạo hồ sơ** mở phiên nhập gồm 5 bước, chưa đưa vào danh sách. Khi quay lại danh sách, bấm Back của trình duyệt hoặc đăng xuất, hộp thoại có ba lựa chọn: **Lưu nháp**, **Hủy hồ sơ**, **Tiếp tục nhập**. Lưu nháp giữ các bước đã xử lý và câu hỏi/tự luận đang nhập để mở lại; hủy xóa hồ sơ chưa nộp cùng ảnh đã tải lên. Ảnh mới chọn nhưng chưa xử lý cần chọn lại. Rút yêu cầu đã nộp giữ lại lịch sử; xóa trong danh sách là thao tác riêng bên dưới.

Trong danh sách khách hàng, bấm **Chọn** để hiện ô chọn hình tròn ở từng hồ sơ. Có thể chọn nhiều hồ sơ ở mọi trạng thái (tối đa 100/lần); nút **Xóa (số lượng)** chỉ hiện khi đã chọn ít nhất một hồ sơ. **Bỏ chọn** thoát chế độ chọn. Trước khi xóa, hộp thoại liệt kê mã/trạng thái các hồ sơ và yêu cầu xác nhận. Xóa vĩnh viễn hồ sơ, ảnh, bản nộp, lịch sử và thông báo liên quan; hồ sơ đang xử lý cũng được gỡ khỏi hàng đợi của nhân viên. Chỉ chủ hồ sơ được xóa. Nếu một hồ sơ không thuộc tài khoản hoặc đã thay đổi revision, cả lượt xóa bị từ chối, không xóa một phần. Danh sách tự cập nhật vẫn giữ các lựa chọn chưa thay đổi.

Các nháp đã có trước nâng cấp vẫn được giữ. Phiên nhập mới được lưu tạm phục vụ xử lý ảnh nhưng không hiện trong danh sách đến khi người dùng chọn lưu hoặc nộp. Khi đóng tab/tải lại trang đang nhập, trình duyệt hiện cảnh báo rời trang tiêu chuẩn; không tự chọn Lưu nháp. Danh sách hồ sơ và thông báo tự cập nhật mỗi 10 giây. Thông tin đầu trang dùng tên đăng nhập thay cho tên hiển thị nếu tên hiển thị trùng vai trò.

Phần **Cảnh báo** mở đầu bằng bốn lưu ý an toàn. Khách hàng tích **Tôi đã đọc và hiểu các lưu ý an toàn trên**, rồi bấm **Tiếp tục** để mở bộ bảy câu hỏi Có/Không. Xác nhận lưu theo hồ sơ, kèm phiên bản nội dung, thời điểm và người xác nhận; tải lại không phải tích lại. API cũng kiểm tra xác nhận trước khi đánh giá và gửi hồ sơ. Bản nộp lưu nội dung đã xác nhận để đối chiếu. Câu hỏi có tiến độ trả lời, báo lỗi tại câu còn thiếu và tự luận theo hoàn cảnh; kết quả trình bày mức cảnh báo, dấu hiệu và khuyến nghị. Quy tắc chấm điểm `ChuVi-context-1.0` giữ nguyên.

Nếu ChủVí đã chạy, bấm Ctrl+Shift+B lần nữa sẽ mở lại trang đó, không tạo thêm máy chủ. Nếu cổng bị ứng dụng khác chiếm, chương trình báo để chọn cổng khác và không dừng ứng dụng đó.

Môi trường Python 3.12 có sẵn trên máy này được tệp BAT tận dụng. Máy mới cần cài thư viện theo `requirements.txt` và `requirements-lock.txt`. Nếu chạy thủ công: `python portal.py --open-browser`; tạo nhân viên với tên khác bằng `python portal.py --create-staff ten_nhan_vien`.

Ảnh được xử lý cục bộ bằng mô hình cũ. Lần đầu nạp mô hình có thể lâu; nếu thiếu trọng số cần mạng để tải. Cấp quyền camera khi đến bước chân dung. Không thay kết quả mô hình bằng kết quả giả khi chạy ứng dụng.

## Thông tin cần lưu

| Bảng | Nội dung |
|---|---|
| users | Tên đăng nhập, tên hiển thị, vai trò, mật khẩu băm với muối riêng |
| sessions | Mã phiên băm, người đăng nhập, CSRF, hạn 8 giờ |
| profiles | Chủ hồ sơ, nhân viên phụ trách, trạng thái, bước đang làm, dữ liệu OCR/chân dung/cảnh báo, kết quả xử lý |
| versions | Bản kết quả tại mỗi lần nộp, nội dung cảnh báo, thời điểm khách xác nhận |
| events | Người thực hiện, trạng thái, nội dung và thời điểm chuyển trạng thái |
| notifications | Người nhận, hồ sơ liên quan, nội dung, thời gian và dấu đã đọc |
| assets | Mã ảnh ngẫu nhiên, hồ sơ sở hữu, tên tệp nội bộ và thời gian |

Cơ sở dữ liệu ở `private_data/chuvi.sqlite3`, ảnh ở `private_data/uploads/`. Có thể đổi cả thư mục bằng `CHUVI_DATA_DIR`; phải dùng cùng cấu hình khi chạy ứng dụng và tạo nhân viên. Thư mục này được loại khỏi Git, không có đường dẫn tải công khai. SQLite và ảnh **chưa mã hóa khi lưu trên đĩa**; nên dùng dữ liệu thực hành. Số định danh được che bớt trên API/giao diện, bản OCR đầy đủ vẫn nằm trong dữ liệu nội bộ.

Bản nháp lưu sau mỗi bước xử lý thành công; các ô đang gõ chưa bấm xác nhận và ảnh chưa gửi không tự lưu. Hồ sơ JSON từ bản cũ không tự nhập vì chưa xác định được tài khoản sở hữu. Dữ liệu cũ vẫn giữ nguyên. Rút hồ sơ không xóa lịch sử hay ảnh; chưa có chức năng tự dọn dữ liệu.

## Quyền và trạng thái

| Thao tác | Khách hàng | Nhân viên |
|---|---|---|
| Xem/sửa nháp | Chỉ hồ sơ của mình; sửa khi Nháp/Cần bổ sung | Không xem nháp chưa nộp |
| Gửi hồ sơ | Phải đủ bước và xác nhận cảnh báo | Không nộp thay khách |
| Nhận hồ sơ | Không | Thấy mã hồ sơ trong hàng đợi, nhận rồi mới xem nội dung |
| Yêu cầu bổ sung/trả kết quả | Không | Chỉ hồ sơ được giao, ở Đang xem xét; bắt buộc ghi phản hồi |
| Thông báo | Chỉ thông báo của mình | Chỉ thông báo của mình |
| Cấp vai trò nhân viên | Không tự đăng ký vai trò này | Tạo riêng qua lệnh trên máy chủ |

Luồng: **Nháp → Đã gửi → Đang xem xét → Đã có kết quả**. Khi cần bổ sung: **Đang xem xét → Cần bổ sung → Đã gửi → Đang xem xét**. Khách có thể rút trước khi có kết quả; hồ sơ Đã rút/Đã có kết quả không sửa tiếp. Hai nhân viên cùng nhận sẽ chỉ có một người thành công; thao tác trên phiên bản cũ yêu cầu tải lại.

Thông báo và danh sách tự cập nhật mỗi 10 giây; bấm **Làm mới** để tải lại chi tiết đang mở. Nhân viên xem thông tin định danh đã che số, các kết quả kiểm tra và cảnh báo; chưa có trình xem ảnh gốc cho nhân viên.

## Kịch bản dùng thử

1. Khách tạo hồ sơ, thực hiện đủ năm bước, thử gửi khi chưa tích xác nhận cảnh báo để thấy hệ thống chặn; tích xác nhận rồi gửi.
2. Nhân viên nhận hồ sơ, đọc cảnh báo và nhập yêu cầu bổ sung. Khách làm mới để thấy nội dung yêu cầu.
3. Khách quay lại bước cần sửa, hoàn tất và nộp lại. Phiên bản nộp tăng; bản trước vẫn được giữ trong cơ sở dữ liệu.
4. Nhân viên nhận bản mới, ghi kết quả và bước tiếp theo. Khách nhận thông báo và xem lịch sử.
5. Thử tài khoản khách thứ hai để kiểm tra không thấy hồ sơ người khác; tắt/mở ứng dụng để kiểm tra dữ liệu vẫn còn.

## Chế độ email của bản Gradio cũ
`start_with_email.py` được giữ để đối chiếu bản cũ ở cổng 7860. Đây là giao diện Gradio cũ, không dùng tài khoản, phân quyền hay SQLite mới. Không dùng đường khởi chạy này khi thuyết trình phân hệ mở rộng. Không nhập mật khẩu Gmail để chạy bản mới: nộp hồ sơ và thông báo mới hoạt động hoàn toàn trong hệ thống.

Mã gửi SMTP cũ không được gọi khi nộp qua portal mới. Chưa tích hợp chat, dashboard, thanh toán sandbox hoặc mã băm phát hiện thay đổi nội dung hồ sơ trong phần công việc này.

## Kiểm thử
Kịch bản, dữ liệu đầu vào/kết quả mong đợi và hướng dẫn bàn giao giao diện: [KICH_BAN_KIEM_THU.md](KICH_BAN_KIEM_THU.md). Bộ 7 câu hiện tại: [samples/canh_bao_hoan_canh.json](samples/canh_bao_hoan_canh.json). Bộ 5 câu của bản Gradio cũ: [samples/kich_ban_mau.json](samples/kich_ban_mau.json). Kết quả chạy và giới hạn: [KET_QUA_KIEM_THU.md](KET_QUA_KIEM_THU.md).

`python -m unittest discover -s . -p "test_*.py" -q`

`test_portal.py` chạy HTTP và SQLite thật trên thư mục tạm; OCR, chân dung, so khớp và SMTP được thay bằng đối tượng kiểm thử. Nó kiểm tra đăng nhập, quyền, phiên bản, tiếp nhận đồng thời, yêu cầu bổ sung, thông báo và lưu sau khởi động lại; không chứng minh độ chính xác sinh trắc học. Các kiểm thử cũ tiếp tục được giữ. Không commit dữ liệu trong private_data, mật khẩu hoặc mô hình tải về.
