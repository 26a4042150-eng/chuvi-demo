"""Pure parsing and transparent rules for the ChuVi classroom prototype."""
import re
import unicodedata

YES = 'Có'
NO = 'Không'
UNKNOWN = 'Chưa rõ / Không muốn trả lời'

def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value)
                   if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D')

def parse_fields(lines):
    """Conservative label-based extraction; never invent or repair identity numbers."""
    fields = {'Họ và tên': '', 'Ngày sinh': '', 'Số định danh': ''}
    patterns = {
        'Họ và tên': r'(?:ho va ten|ho ten|full name)\s*[:：]?\s*(.*)',
        'Ngày sinh': r'(?:ngay sinh|date of birth|dob)\s*[:：]?\s*(.*)',
        'Số định danh': r'(?:so dinh danh|so cccd|so can cuoc|id number|so mau)\s*[:：]?\s*(.*)',
    }
    for i, line in enumerate(lines):
        line = unicodedata.normalize('NFC', line)
        normalized = fold(line).lower()
        for key, pattern in patterns.items():
            match = re.search(pattern, normalized)
            if match and not fields[key]:
                # Capture original Unicode text using the same character offsets.
                value = line[match.start(1):].strip(' :：')
                if not value and i + 1 < len(lines):
                    candidate = lines[i + 1].strip()
                    if not any(re.search(p, fold(candidate).lower()) for p in patterns.values()):
                        value = candidate
                if key == 'Ngày sinh':
                    date = re.search(r'\b\d{1,2}[/.-]\d{1,2}[/.-]\d{4}\b', value)
                    value = date.group(0) if date else ''
                if key == 'Số định danh':
                    number = re.fullmatch(r'[\d\s]{12,}', value)
                    value = re.sub(r'\s', '', value) if number else ''
                    if len(value) != 12:
                        value = ''
                fields[key] = value
    return fields

def evaluate_rules(reward, handover, stranger, unsure):
    reasons = []
    if reward == YES:
        reasons.append('R1: Người dùng cho biết có người hứa trả tiền/tặng quà để mở tài khoản.')
    if handover == YES:
        reasons.append('R2: Người dùng dự định giao mật khẩu, OTP hoặc quyền sử dụng tài khoản.')
    if stranger == YES:
        reasons.append('R3: Người dùng đang mở tài khoản theo yêu cầu của người lạ.')
    if unsure == YES:
        reasons.append('R4: Người dùng chưa hiểu hoặc chưa tự quyết định mục đích mở tài khoản.')
    answers = (reward, handover, stranger, unsure)
    if any(a not in (YES, NO) for a in answers):
        reasons.append('R5: Có câu trả lời chưa rõ; cần được giải thích hoặc hỗ trợ thêm.')
    level = 'Cần dừng và trao đổi với nhân viên' if handover == YES else (
        'Cần hỗ trợ, kiểm tra thêm' if reasons else 'Chưa thấy tín hiệu từ câu trả lời')
    return {'level': level, 'reasons': reasons,
            'has_flags': bool(reasons), 'rules_version': 'ChuVi-rules-1.0'}

def decision(ocr_ok, face_ok, risk):
    if risk['has_flags']:
        return 'CẦN HỖ TRỢ', 'Nên tạm dừng và liên hệ ngân hàng qua kênh chính thức. Cảnh báo không phải kết luận gian lận.'
    if not ocr_ok or not face_ok:
        return 'CHƯA ĐỦ KẾT QUẢ', 'Cần kiểm tra lại giấy tờ, ảnh hoặc công cụ. Không suy ra danh tính đã được xác minh.'
    return 'HOÀN TẤT BẢN MẪU', 'Đã chạy OCR và so khớp khuôn mặt; chưa kiểm tra người thật, tính thật của giấy tờ hoặc dữ liệu dân cư. Không phải phê duyệt mở tài khoản.'
