# Kiểm thử ChủVí

## QR mở trang thanh toán Sandbox — 06/12/2026

- QR chỉ tạo sau khi bắt đầu thanh toán. Mở form bằng mã QR (trình duyệt độc lập) không đổi trạng thái; xác nhận trên form chuyển hồ sơ sang Hoàn tất và khách tự nhận kết quả. Hủy hoặc hết hạn giữ trạng thái Chờ thanh toán.
- 3 kiểm thử API liên quan và `tools/check_payment_ui.py` đạt với mã QR được giải mã, form tài khoản thử nghiệm, phiên điện thoại 390px độc lập, không dùng thông tin đăng nhập khách hàng ở form. Chưa thực hiện giao dịch tiền thật.

## Sắp xếp và lọc ngày cập nhật hồ sơ nhân viên — 06/12/2026

- Danh sách nhân viên và CSV sắp xếp mới nhất trước, không phụ thuộc mức cảnh báo. Bộ lọc từ ngày/đến ngày dùng ngày theo UTC+7, bao gồm trọn ngày kết thúc và có thể kết hợp với tìm kiếm, trạng thái, cảnh báo.
- 5 kiểm thử API liên quan đạt; `tools/check_staff_dates_ui.py` PASS: thứ tự, khoảng ngày, yêu cầu xuất CSV, chặn khoảng ngày ngược, xóa bộ lọc và màn hình 390px. Dữ liệu kiểm thử riêng, không dùng hồ sơ thật.

## Thanh toán sau duyệt hồ sơ — 06/12/2026

- Khách gửi hồ sơ không cần thanh toán. Sau khi nhân viên duyệt, hồ sơ ở trạng thái Chờ thanh toán; khách thanh toán mô phỏng 10.000 VNĐ thành công thì chuyển Hoàn tất hồ sơ. Không dùng tiền thật.
- Không có cấu hình VNPay thì giao diện sử dụng mô phỏng nội bộ; khi có cấu hình Sandbox, chỉ sử dụng VNPay. Hồ sơ chưa duyệt, bị từ chối hoặc người không phải chủ hồ sơ không được thanh toán.
- Bộ Python: **141/141 đạt**, gồm 7 kiểm thử thanh toán và kiểm tra quyền, thất bại/hết hạn, thử lại, callback lặp. Lỗi DLL PyTorch trước đó đã được khắc phục bằng Visual C++ Redistributable chính thức.
- `tools/check_payment_ui.py`: PASS trong hai phiên trình duyệt độc lập, nhận trạng thái tự động, mô phỏng thất bại rồi thành công, giao diện 390px không tràn ngang, không lỗi JavaScript. Dữ liệu và công cụ sinh trắc học giả lập; HTTP và SQLite thật. Chưa kiểm thử trực tiếp với tài khoản VNPay Sandbox.
- Kịch bản giao diện nhân viên mở rộng chạy được đến phần xuất CSV (bao gồm yêu cầu bổ sung, chat, duyệt, thanh toán và từ chối); trình duyệt headless cũ chưa nhận được sự kiện tải tệp. Kiểm thử CSV qua API trong bộ Python vẫn đạt. Bổ sung tương thích timeout và UUID cho trình duyệt cũ.

## Giao diện nhân viên gọn hơn — 02/12/2026

- Thu gọn dashboard thành bốn thẻ số liệu có biểu tượng; đưa bộ lọc vào cùng khung danh sách. Bảng hồ sơ thể hiện mã/tên, trạng thái, cảnh báo, thời điểm và thao tác; chuyển sang thẻ trên điện thoại. Rút gọn tiêu đề, nút xuất CSV và phản hồi; chỉ hiện Xóa bộ lọc khi có điều kiện lọc.
- Chạy lại `tools/check_staff_ui.py`: **7/7 nhóm đạt**, không lỗi JavaScript; gửi/nhận/bổ sung/duyệt/từ chối, tìm kiếm, xuất CSV, chat và đổi vai trò hoạt động. Kiểm tra ảnh máy tính và màn hình 390px, không tràn ngang. Ảnh mới tại `output/kiem_thu_merge_vanh/`.

## Tích hợp chọn lọc Vanh (1, 2, 3, 5, 11) — 02/12/2026

- Bộ Python: **133/133 đạt**, 77,355 giây, mã thoát 0. Kiểm tra quyền dashboard/CSV theo hàng đợi và hồ sơ được giao, không lộ tên khách chưa tiếp nhận, bộ lọc không dấu, CSV tiếng Việt và chống công thức từ tên người dùng. Duyệt/từ chối yêu cầu đúng nhân viên, có phản hồi, đúng phiên bản; lưu lịch sử, thông báo và chặn sửa/rút/nộp lại hồ sơ đã kết thúc.
- `tools/check_staff_ui.py`: **7 nhóm kiểm tra đạt**, hai phiên Chrome độc lập, không lỗi JavaScript. Khách gửi → nhân viên nhận → yêu cầu bổ sung → khách nộp lại → nhân viên duyệt; có nhánh từ chối, chat thật, nút gọi, tìm kiếm/lọc/CSV, dashboard và màn hình 390px, đăng xuất/đổi vai trò không giữ thống kê.
- Ảnh và báo cáo tại `output/kiem_thu_merge_vanh/`. Dữ liệu kiểm thử nằm trong thư mục tạm; mô hình OCR/so khớp được giả lập, HTTP/SQLite/chat chạy thật. Không suy ra độ chính xác sinh trắc học từ kết quả kiểm thử luồng.
- Theo lựa chọn mục 11, ngưỡng hiện tại là **điểm gốc >50**, hiển thị **>60%**. Kiểm thử đúng ngưỡng 50, trên/dưới ngưỡng và làm tròn; điểm gốc 55 được đi tiếp sau khi người dùng bấm Tiếp tục. Không tự chuyển bước, không thay mô hình. Các ngưỡng 60/70/75 ghi ở mục lịch sử dưới đây không còn là cấu hình hiện hành.
- Cảnh báo `ResourceWarning: unclosed event loop` của kiểm thử Gradio cũ vẫn xuất hiện; bộ kiểm thử kết thúc thành công.

## Chọn, kéo thả và bỏ ảnh giấy tờ — 01/12/2026

- Thêm nút × cho từng ảnh, khung nhận một ảnh kéo thả và chọn bằng chuột/bàn phím. Thay một mặt có thể dùng lại mặt còn lại đã lưu; bỏ ảnh đã xử lý sẽ vô hiệu OCR, xác nhận thông tin, chân dung/so khớp và kết quả phụ thuộc trong bản đang sửa.
- `tools/check_document_selection_ui.py`: đạt 12 nhóm kiểm tra, không có lỗi JavaScript. Bao gồm preview tức thì, bỏ ảnh vừa chọn/đã lưu, trạng thái sau tải lại, giữ ảnh mới chọn ở mặt còn lại, sai định dạng/quá 8 MB/ảnh hỏng, nhiều tệp, khóa thay đổi trong lúc OCR, bàn phím và giao diện điện thoại. OCR được giả lập; trình duyệt, HTTP và lưu hồ sơ chạy thật. Ảnh/báo cáo tại `output/kiem_thu_chon_anh/`.
- `test_document_changes.py` kiểm tra xóa kết quả phụ thuộc, chặn xác nhận/nộp khi thiếu ảnh, dùng lại ảnh mặt còn lại, phân quyền, CSRF và xung đột phiên bản. Ảnh cũ trên đĩa vẫn theo cơ chế quản lý tài sản hiện có, không tự xóa tài sản của bản hồ sơ đã nộp.

## Gọi thoại và video — 01/12/2026

- Bộ kiểm thử Python: **128/128 đạt**, mã thoát 0. Sáu kiểm thử mới bao phủ quyền truy cập/CSRF, chỉ gọi sau khi nhân viên tiếp nhận, chuyển trạng thái, chống gửi tín hiệu trùng, giới hạn dữ liệu, nhận đồng thời trên nhiều cửa sổ, chặn cuộc gọi chồng chéo giữa các hồ sơ, hết hạn/heartbeat, đổi nhân viên và xóa hồ sơ.
- `tools/check_calls_ui.py`: **10 nhóm kiểm tra đạt**, không có lỗi JavaScript. Hai phiên Chrome đăng nhập độc lập dùng HTTP/SQLite và **kết nối WebRTC thật**, camera/micrô giả lập. Xác nhận `inbound-rtp.bytesReceived` âm thanh ở cả hai phía và `framesDecoded` video ở cả hai phía. Không thay thế RTCPeerConnection bằng mock.
- Đã kiểm tra gọi thoại khách → nhân viên, video nhân viên → khách, nhận khi đóng chat, bật/tắt micrô và camera, đóng chat vẫn giữ cuộc gọi, giao diện 390px, từ chối/hủy, quyền thiết bị bị từ chối, thiếu thiết bị, hủy trong lúc chờ quyền (stream trả về muộn vẫn được dừng), không trả lời, mất heartbeat và tải lại trang. Sau kết thúc, media tracks ở trạng thái `ended` và phần tử media không giữ stream.
- `tools/check_chat_ui.py`: đạt lại sau tích hợp nút gọi, gồm trao đổi thật hai chiều, FAQ theo bước, gửi hồ sơ đến hàng đợi nhân viên, nhận xử lý và tiếp tục chat.
- Ảnh giao diện và báo cáo: `output/kiem_thu_cuoc_goi/`. **Chưa kiểm thử âm thanh/camera vật lý, HTTPS/TURN hay hai mạng Internet khác nhau.** STUN mặc định; TURN cần cấu hình khi triển khai ngoài máy local.
- Cảnh báo `ResourceWarning: unclosed event loop` từ kiểm thử Gradio cũ vẫn còn; không làm thất bại bộ kiểm thử.

## Chat khách hàng – nhân viên và tiếp nhận hồ sơ — 01/12/2026

- Bổ sung icon nổi, báo số tin chưa đọc và 27 hướng dẫn tự động theo bước. Kiểm thử trình duyệt từng bước 0–5, chủ đề OCR cho cả tải ảnh/xác nhận thông tin, đổi chủ đề khi chuyển bước, giữ bản nháp tin nhắn, chọn câu hỏi không gửi tin thật, đưa câu hỏi vào ô chat không ghi đè nội dung và hướng dẫn theo dõi sau khi nộp: PASS. Đã xem ảnh trên máy tính/điện thoại; không có lỗi JavaScript. `tools/check_chat_ui.py` kiểm tra đồng thời chat thật giữa hai phiên.
- Bỏ phần thông tin hoàn cảnh khỏi trang kết quả khách hàng và bỏ nút tải JSON. Nội dung tự luận vẫn lưu trong bản nộp để nhân viên xem xét.
- Chat theo từng hồ sơ với tin nhắn HTTP/SQLite thật, hai phiên đăng nhập độc lập. Nhân viên có hàng đợi hỗ trợ bản nháp, riêng với hàng đợi hồ sơ đã gửi. Không tạo phản hồi tự động hoặc giả lập người trực. Dùng polling mỗi 2 giây, không phải WebSocket; tên người phụ trách không khẳng định người đó đang online.
- Kiểm tra quyền chủ hồ sơ/nhân viên phụ trách, tiếp nhận đồng thời chỉ một người thành công, không lộ giấy tờ nháp, chống giả người gửi/CSRF, phân trang, chống gửi trùng khi thử lại, lưu sau khởi tạo lại kho dữ liệu và xóa cuộc trò chuyện cùng hồ sơ.
- `tools/check_chat_ui.py`: PASS. Hai chiều nhận tin thật; giữ nội dung đang nhập, gửi lại sau lỗi, escape HTML, lịch sử sau tải lại, màn hình 390px. Hồ sơ gửi thành công xuất hiện ở nhân viên mà không bấm làm mới; nhận xử lý, xem bản nộp và chat tiếp thành công. Các mô hình eKYC chỉ được giả lập trong dữ liệu khởi tạo kiểm thử; chat không giả lập. Ảnh và kết quả ở `output/kiem_thu_chat/`.
- Bộ kiểm thử Python: **122/122 đạt**, mã thoát 0. Kiểm tra toàn luồng sau sửa: **10/10 đạt**. Đã sửa trường hợp cập nhật danh sách còn giữ khóa thao tác sau khi xử lý hồ sơ xong; kiểm tra Back/lưu nháp khi giữ chậm yêu cầu tải danh sách đạt. Cảnh báo vòng lặp asyncio của kiểm thử Gradio cũ vẫn còn.

## Lưu ý an toàn và giao diện cảnh báo — 30/11/2026

- Bổ sung bốn lưu ý trước bộ câu hỏi; phải xác nhận đã đọc mới được tiếp tục. Kiểm tra cả ở giao diện và API; lưu phiên bản nội dung, người xác nhận và thời điểm vào hồ sơ/bản nộp. Không tự xác nhận cho hồ sơ cũ.
- Bộ bảy câu hỏi dùng lựa chọn Không/Có, tiến độ trả lời, lỗi tại câu bị bỏ sót và điều hướng bàn phím. Giữ nguyên quy tắc chấm điểm và 128 tổ hợp của `ChuVi-context-1.0`; câu chữ rút gọn chỉ thuộc lớp hiển thị. Kết quả chia rõ mức cảnh báo, dấu hiệu, khuyến nghị và chi tiết mở rộng.
- `tools/check_portal_ui.py`: đạt trên máy tính/điện thoại, gồm chặn khi chưa xác nhận, báo đỏ/focus, tải lại giữ xác nhận, bỏ sót câu hỏi, tự luận theo điều kiện, lưu kết quả, escape HTML, nộp và nhân viên phản hồi. `tools/check_draft_ui.py`: đạt, bao gồm lưu câu trả lời chưa hoàn tất.
- `tools/check_main_flow_10.py`: **10/10 luồng đạt**, HTTP/SQLite thật, camera và OCR/so khớp giả lập. Không có lỗi JavaScript hay HTTP 5xx. Ảnh giao diện và kết quả nằm trong `output/kiem_thu_canh_bao/`.
- Kiểm tra tổng trước commit: **115/115 kiểm thử đạt**. Còn cảnh báo `ResourceWarning: unclosed event loop` của các kiểm thử Gradio cũ.
- Hồ sơ kiểm thử được đánh dấu bỏ qua camera chỉ mở được phần câu hỏi; không tạo kết quả so khớp và không được gửi khi chưa đạt điều kiện đối chiếu. Không có API cho khách tự bật cờ này.

## Giao diện giấy tờ, ảnh xem trước và kiểm tra nhập liệu — 30/11/2026

- Rút gọn câu chữ trong luồng tạo hồ sơ; nút điều hướng là Tiếp tục / Quay lại, thao tác nộp cuối là Gửi hồ sơ. Bỏ trạng thái nháp/ghi chú/lịch sử khỏi phần đang tạo. Các khung, trường nhập, thông báo và hộp thoại được bo góc thống nhất.
- Chọn tệp hiển thị ảnh ngay. Sau OCR, lưu và hiển thị ảnh đã căn chỉnh của cả hai mặt; tải lại trang vẫn xem được. Ảnh lưu trong thư mục riêng, chỉ phục vụ qua API có kiểm tra quyền hồ sơ và `Cache-Control: no-store`; khách khác/nhân viên chưa nhận hồ sơ bị từ chối. Xóa hồ sơ vẫn dọn cả ảnh xem trước.
- Kết quả đọc có khung nổi bật với họ tên, số định danh đầy đủ, ngày sinh và đặc điểm nhận dạng từ mặt sau. Không có mô tả nhận dạng thì hiển thị Không có. Bản nộp mới cũng lưu số đầy đủ và đặc điểm nhận dạng; bản nộp cũ giữ dữ liệu lịch sử vốn có. Báo cáo kiểm tra tải xuống vẫn không chứa thông tin định danh.
- Sửa OCR ảnh ngược: sau khi xoay đúng phải phát hiện lại vùng chữ, tránh tái sử dụng các vùng nhận diện thiếu khi chữ bị ngược. Giữ xử lý cắt viền/căn phối cảnh hiện có và cung cấp ảnh kết quả để người dùng đối chiếu.
- Kiểm tra OCR thật: hai mặt mẫu ở 0/90/180/270 độ có nền thừa đạt **8/8**; thêm hai ảnh nghiêng 13 độ đạt **2/2**. Các ảnh được cắt về khoảng 1200×800 px, đọc đúng số mẫu và ngày sinh. Tên mẫu NGUYỄN vẫn có thể được đọc thành NGUYÊN; người dùng cần đối chiếu kết quả. Đây không phải đo độ chính xác trên mọi căn cước thực tế.
- Trường bắt buộc còn thiếu được đánh dấu đỏ, có thông báo ngay cạnh và chuyển tiêu điểm tới trường thiếu đầu tiên. Khi nhập/chọn lại hợp lệ, lỗi được xóa. Áp dụng cho biểu mẫu đăng nhập/đăng ký, ảnh hai mặt, câu hỏi và các ô xác nhận trong luồng. Ô xác nhận chưa tích làm nút mờ nhưng vẫn có thể bấm để nhận nhắc nhở.
- `tools/check_document_ui.py`: PASS với OCR thật trên ảnh mẫu bị xoay/nền thừa; kiểm tra ảnh chọn/ảnh đã xử lý, tải lại, số đầy đủ, Không có, chọn ảnh mới vô hiệu xác nhận cũ, thiếu thông tin/focus và giao diện 390px. Chỉ mô hình khuôn mặt được giả lập để đi tiếp kiểm tra câu hỏi. Không có lỗi JavaScript. Ảnh chụp và JSON nằm trong `output/kiem_thu_giay_to/`.
- `unittest discover`: **113/113 đạt**, 55,533 giây; còn cảnh báo vòng lặp asyncio cũ. `tools/check_main_flow_10.py`: **10/10 lượt đạt** với mô hình giả lập và dữ liệu tạm. Đã xem ảnh desktop/mobile và khởi động lại máy chủ cổng 7861.

## Chụp tự so khớp, người dùng chủ động chuyển bước — 30/11/2026

Đây là hành vi hiện hành, thay thế việc tự chuyển bước trong lần sửa ngay trước đó: mở camera → chụp ảnh → tự chạy kiểm tra chân dung/so khớp → hiển thị kết quả ở bước 3 → người dùng bấm **Tiếp tục bước 4**. Nút tiếp tục chỉ bật khi đạt điều kiện; tải lại trang vẫn ở bước 3. API upload chân dung không gọi `open_risk` nữa; thao tác riêng `continue_risk` kiểm tra điều kiện và phiên bản hồ sơ trước khi chuyển bước.

- Tối ưu: nạp sẵn mô hình bằng ảnh mẫu công khai khi chạy máy chủ; tái sử dụng vùng mặt selfie đã phát hiện trong cùng một yêu cầu; không lưu/cache vùng ảnh trong hồ sơ hay giữa các yêu cầu. Ảnh camera được thu nhỏ cạnh dài tối đa 1280px trước khi gửi, phù hợp kích thước mô hình đang dùng. Giữ nguyên mô hình, ngưỡng và kiểm tra PAD; không huấn luyện lại.
- Đo mô hình thật trên cùng cặp ảnh mẫu: trước sửa 9,150 / 1,224 / 1,186 giây; sau sửa 7,272 / 0,989 / 0,962 giây (lượt đầu trong tiến trình mới rồi hai lượt đã nạp mô hình). Trung bình hai lượt đã nạp giảm khoảng 19%, từ 1,205 xuống 0,976 giây. Cả hai cách đều trả điểm thô 92,12%, PAD=false. Đây là phép đo nhỏ trên CPU máy hiện tại, không bao gồm toàn bộ độ trễ trình duyệt/HTTP và không bảo đảm thời gian cho mọi ảnh. Mô hình đã được nạp sẵn trên máy chủ đang chạy.
- `tools/check_portrait_ui.py`: 4 tình huống đạt; chụp tự gửi ảnh, lỗi/không khớp khóa nút tiếp tục, đạt vẫn ở bước 3 sau tải lại, chỉ bấm nút mới mở 7 câu hỏi.
- `tools/check_main_flow_10.py`: **10/10 lượt đạt** với thao tác tiếp tục chủ động. Các lượt giao diện dùng camera/mô hình giả lập, HTTP và SQLite thật trên dữ liệu tạm.
- `unittest discover`: **112/112 đạt**, 43,806 giây. Bao gồm kiểm tra không được tiếp tục khi chưa đạt và vùng mặt tái sử dụng không lọt vào trạng thái lưu. Cảnh báo vòng lặp asyncio cũ vẫn còn.

## Thông báo kết quả so khớp bước 3 — 30/11/2026

- Sửa thông báo thành công chung sau upload chân dung: tách rõ đạt điều kiện, không khớp và lỗi xử lý. Hiện kết quả ngay phía trên camera, đưa tiêu điểm đến kết quả, tránh thanh thông báo che tiêu đề. Khi đạt điều kiện, tự chuyển và đưa tiêu điểm đến bộ câu hỏi bước 4.
- API cung cấp `identity_result` với nội dung an toàn, không trả thông báo ngoại lệ chứa đường dẫn/ảnh nội bộ. Không thay đổi ngưỡng so khớp: điểm thô phải trên 60%, tương ứng trên 70% theo thang hiển thị hiện có. Ảnh nhân vật minh họa trên căn cước kiểm thử không dùng để so khớp với khuôn mặt thật.
- Kiểm thử API gồm lỗi mô hình chân dung, không phát hiện mặt, lỗi phát hiện mặt trên giấy tờ, đúng ngưỡng 60% và đạt ngưỡng; xác minh lưu kết quả khi đọc lại và chặn bước cảnh báo khi chưa đạt.
- `tools/check_portrait_ui.py`: 4/4 tình huống trình duyệt đạt trên màn hình 390px; thông báo tồn tại sau tải lại, có tiêu điểm đúng, không tràn ngang và không lỗi JavaScript. Camera và đầu ra mô hình được giả lập; HTTP/SQLite và giao diện chạy thật trên dữ liệu tạm.
- `unittest discover`: **111/111 đạt**, 51,763 giây. Vẫn còn cảnh báo `unclosed event loop` từ bộ kiểm thử cũ. Đã khởi động lại máy chủ cổng 7861 để nạp bản sửa; không chỉnh sửa hồ sơ người dùng.

## Chạy 10 lượt luồng chính — 30/11/2026

**Kết quả: 10/10 lượt đạt, 105 điểm kiểm tra theo bước đạt; không có lỗi JavaScript hoặc HTTP 5xx trong bộ chạy cuối.** Chạy bằng Chrome headless, máy chủ FastAPI và SQLite thật nhưng riêng biệt, không sửa/xóa hồ sơ đang có của người dùng. 5 lượt màn hình 1280px, 5 lượt 390px. Tổng thời gian các lượt tự động 40,75 giây; đây không phải thời gian xử lý mô hình thật hay thời gian thao tác của người dùng.

Phạm vi giả lập: chỉ đầu ra OCR, kiểm tra chân dung, so khớp và thiết bị camera của Chrome. Đăng ký, đăng nhập, giao diện, upload tệp, lưu trữ, API, phân quyền, chấm điểm, phiên bản và xử lý hồ sơ chạy mã ứng dụng thật. Vì thế kết quả này xác nhận luồng tích hợp, **không phải 10 lượt eKYC bằng giấy tờ thật và camera vật lý**.

| Lượt | Câu trả lời Có ban đầu | Cảnh báo ban đầu | Nhánh nhân viên | Kết quả | Giây |
|---|---|---|---|---|---|
| 1 | Không có | Thấp, 0/17 | Kết thúc trực tiếp | Đạt | 3,57 |
| 2 | H1.1 | Trung bình, 2/17 | Bổ sung → nộp lại → kết thúc | Đạt | 4,99 |
| 3 | H1.2 | Trung bình, 2/17 | Kết thúc trực tiếp | Đạt | 3,41 |
| 4 | H2.1 | Trung bình, 2/17 | Bổ sung → nộp lại → kết thúc | Đạt | 5,03 |
| 5 | H2.2 | Cao, 3/17 | Kết thúc trực tiếp | Đạt | 3,41 |
| 6 | H3.1 | Cao, 3/17 | Bổ sung → nộp lại → kết thúc | Đạt | 4,56 |
| 7 | H3.2 | Cao, 3/17 | Kết thúc trực tiếp | Đạt | 3,44 |
| 8 | H3.3 | Trung bình, 2/17 | Bổ sung → nộp lại → kết thúc | Đạt | 4,44 |
| 9 | H1.1, H1.2 | Cao, 4/17 | Kết thúc trực tiếp | Đạt | 3,39 |
| 10 | Cả 7 câu | Cao, 17/17 | Bổ sung → nộp lại → kết thúc | Đạt | 4,51 |

Mỗi lượt đã kiểm tra:

1. Đăng ký, đăng nhập và tên hiển thị không lặp vai trò.
2. Tạo hồ sơ, Back trình duyệt, hiện popup và hủy: danh sách vẫn rỗng.
3. Tạo mới, đồng ý, lưu nháp và mở lại đúng bước.
4. Tải hai ảnh qua giao diện; OCR giả lập; khóa nút tiếp tục đến khi xác nhận.
5. Mở camera giả, chụp lên canvas, tải JPEG; xử lý chân dung/so khớp giả lập.
6. Trả lời 7 câu, nhập tự luận đang áp dụng và đối chiếu điểm/mức.
7. Khóa nút nộp trước xác nhận; nộp rồi tải lại vẫn có phiên bản 1.
8. Nhân viên đăng nhập và nhận xử lý đúng hồ sơ.
9. Lượt chẵn: yêu cầu bổ sung, khách thay câu trả lời thành toàn bộ Không, nộp phiên bản 2, nhân viên nhận bản mới.
10. Nhân viên kết thúc; khách nhận nội dung kết quả, thông báo chỉ có nội dung/thời gian.
11. Chọn và xác nhận xóa hồ sơ hoàn tất; danh sách và thông báo liên quan trở về rỗng.

### Kiểm tra mô hình thật và vấn đề còn cần chú ý

- OCR thật: đã tải trọng số và thực thi thành công. Phép đọc ảnh mẫu đơn đầu tiên mất 14,10 giây, gồm 12 giây nạp/tải mô hình. Qua API upload hai mặt thực tế, OCR mất 3,04 giây và đọc được tên/ngày sinh/số mẫu. Cả hai phiếu thực hành bị đánh dấu `invalid`; xác nhận tiếp tục trả HTTP 400. Đây là từ chối đúng ảnh không phải căn cước, **không phải lỗi chương trình**. Bộ ảnh `front_ekyc_demo.png`/`back_ekyc_demo.png` hiện không thể dùng để đi hết luồng thật.
- Kiểm tra chân dung thật trên ảnh NASA mẫu: nhận một khuôn mặt, chạy được MiniFASNet, trả `pad_signal=false`, điểm 0,4792; mất 15,24 giây gồm tải mô hình. Ảnh này không chứng minh người đang hiện diện và cần kiểm tra thêm. Tín hiệu PAD hiện là cảnh báo bổ sung; không tự nó xác thực danh tính.
- So khớp thật: Facenet512 chạy thành công trên mặt trước mẫu và selfie mẫu, điểm thô 92,12%, `matched=true`; mất 78,83 giây gồm tải trọng số khoảng 95 MB. Điểm này chỉ phản ánh hai ảnh mẫu chung nguồn, không phải độ chính xác xác minh người thật.
- **Trải nghiệm lần đầu chậm:** thiếu trọng số làm bước chân dung/so khớp chờ lâu. Trọng số cần thiết đã được tải vào `.models` trong lần kiểm tra này. Chưa đo thời gian các lượt mô hình sau khi đã nạp sẵn.
- **Cảnh báo kỹ thuật còn lại:** bộ kiểm thử phát sinh `ResourceWarning: unclosed event loop`; 110/110 kiểm thử vẫn đạt trong 40,168 giây. Đây là việc cần dọn tài nguyên kiểm thử, chưa thấy gây lỗi ở 10 lượt trình duyệt. Thư viện mô hình còn có cảnh báo API sắp ngừng hỗ trợ và chạy CPU.
- Chưa nghiệm thu luồng với căn cước hợp lệ được phép sử dụng và camera vật lý. Không kiểm thử nhánh thanh toán của Tùng trong đợt này.

Lệnh tái chạy: `.venv/runtime/python.exe -X utf8 tools/check_main_flow_10.py`; kiểm tra mô hình thật: `.venv/runtime/python.exe -X utf8 tools/check_real_engines.py`. Kết quả từng bước nằm ở `.venv/ui-check/main-flow-10/results.json`, mô hình thật ở `real-engines.json`, ảnh giao diện `run-01` đến `run-10` trong cùng thư mục. Đã xem ảnh màn hình 390px của hồ sơ kết thúc, không tràn ngang. Công cụ kiểm thử có hai lượt chuẩn bị được lưu riêng: sửa cách chờ camera cho tương thích CSP và sửa nhãn/kỳ vọng H2.2/H3.3 của kịch bản; không sửa mã ứng dụng để làm kiểm thử đạt.

## Chọn nhiều và xóa hồ sơ trong danh sách — 30/11/2026

- Nút Chọn bật các ô tròn; có thể chọn nhiều hồ sơ, hiện Xóa (số lượng), Bỏ chọn và hộp thoại liệt kê hồ sơ trước khi xác nhận. Theo yêu cầu của Tín, cho phép xóa hồ sơ của chính khách hàng ở mọi trạng thái, kể cả đang xử lý; xóa cả ảnh, bản nộp, lịch sử và thông báo liên quan. Nhân viên không được xóa qua API này.
- `python -m unittest discover -s . -p "test_*.py" -q`: **110 kiểm thử đạt**, 37,723 giây. Kiểm tra xóa đủ 6 trạng thái, quyền sở hữu, CSRF, giới hạn/lựa chọn trùng, revision cũ và từ chối toàn bộ lượt nếu có hồ sơ không hợp lệ. Cảnh báo asyncio cũ vẫn còn, không có kiểm thử thất bại.
- `python tools/check_profile_selection_ui.py`: **PASS**. Đã kiểm tra chọn nhiều, ô tròn, giữ lựa chọn khi tự cập nhật, hủy xác nhận, lỗi mạng, hồ sơ thay đổi khi đang xác nhận, xóa nhiều, bỏ chọn, trạng thái rỗng, tải lại và giới hạn vai trò. Đã xem ảnh máy tính/điện thoại 390px, không tràn ngang hoặc lỗi JavaScript.
- Các kiểm thử xóa chỉ chạy trên dữ liệu tạm riêng; không xóa hồ sơ người dùng đang có.

## Lưu nháp theo lựa chọn khi rời hồ sơ — 30/11/2026

- Sửa tên/vai trò bị lặp; đổi Làm mới thành Cập nhật danh sách, có thông báo sau khi cập nhật.
- Hồ sơ mới đang nhập chưa xuất hiện trong danh sách. Nút quay lại, Back, logo và đăng xuất đều hỏi Lưu nháp / Hủy hồ sơ / Tiếp tục nhập. Lưu giữ câu hỏi và tự luận nhập dở; hủy xóa hồ sơ chưa nộp cùng ảnh. Có kiểm tra quyền và revision; không xóa bản đã nộp. Nháp trước nâng cấp vẫn được giữ.
- `python -m unittest discover -s . -p "test_*.py" -q`: **107 kiểm thử đạt**, 34,811 giây. Còn cảnh báo vòng lặp asyncio từ bộ Gradio cũ, không có lỗi kiểm thử.
- `python tools/check_draft_ui.py`: PASS cho tên hiển thị, cập nhật danh sách, Back, giữ nội dung khi tiếp tục, lưu/tải lại/mở nháp, hủy, lỗi mạng lúc lưu, đăng xuất, câu hỏi nhập dở và hộp thoại 390px. Đã xem ảnh giao diện; không có lỗi JavaScript.
- `python tools/check_portal_ui.py`: PASS cho cảnh báo, xác nhận, nộp, tiếp nhận và yêu cầu bổ sung. Bản nháp dùng Hủy hồ sơ; bản đã nộp dùng Rút yêu cầu và giữ lịch sử.
- Dùng dữ liệu/máy chủ kiểm thử riêng và OCR/so khớp giả lập. Tải lại/đóng tab dùng cảnh báo rời trang tiêu chuẩn của trình duyệt; ảnh chưa xử lý cần chọn lại.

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
