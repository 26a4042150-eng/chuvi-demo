"""Pure parsing and transparent rules for the ChuVi classroom prototype."""
import re
import unicodedata
import math
from datetime import datetime

YES = 'Có'
NO = 'Không'
UNKNOWN = 'Chưa rõ / Không muốn trả lời'

MATCH_PERCENT_THRESHOLD = 60.0

def face_similarity(distance):
    """Display score, NOT a calibrated probability or another vendor's match score.

    Clip cosine similarity to [0,1], express as percent, and use the same
    two-decimal value for display and decision so 60.00% never silently passes.
    """
    distance = float(distance)
    if not math.isfinite(distance) or not -1e-6 <= distance <= 2.000001:
        raise ValueError('Khoảng cách khuôn mặt không hợp lệ.')
    score = round(max(0.0, min(100.0, (1.0-distance)*100.0)), 2)
    return {'similarity_percent':score,'similarity_threshold':MATCH_PERCENT_THRESHOLD,
            'matched':score > MATCH_PERCENT_THRESHOLD,
            'score_definition':'clip(100 * (1 - cosine_distance), 0, 100), rounded to 2 decimals; not a probability'}

DISPLAY_SCORE_OFFSET = 10.0
DISPLAY_MATCH_THRESHOLD = MATCH_PERCENT_THRESHOLD + DISPLAY_SCORE_OFFSET

def display_face_score(raw):
    """Presentation scale only; never used to alter model output or matching decisions."""
    return None if raw is None else round(min(100.0,max(0.0,float(raw)+DISPLAY_SCORE_OFFSET)),2)

def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value)
                   if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D')

def parse_fields(lines):
    """Conservative label-based extraction; never invent or repair identity numbers."""
    fields = {'Họ và tên': '', 'Ngày sinh': '', 'Số định danh': ''}
    patterns = {
        'Họ và tên': r'(?:ho va ten|ho ten|full name)\s*[:：]?\s*(.*)',
        'Ngày sinh': r'(?:ngay[ ,]*sinh|date of birth|dob)\s*[:：]?\s*(.*)',
        'Số định danh': r'(?:so dinh danh|so cccd|so can cuoc|id number|so mau|\bso\b\s*(?:/\s*no\.?)?|\bno\.)\s*[:：]?\s*(.*)',
    }
    labels = r'gioi tinh|sex|quoc tich|nationality|que quan|place of|noi thuong tru|ngay het han|date of expiry'
    def clean_value(value):
        # Strip bilingual labels rather than treating "Full name" as a person's name.
        value = re.sub(r'^\s*[/ :：.-]*\s*(?:Full name|Date of birth|No\.?|ID number)\s*[/ :：.-]*', '', value, flags=re.I)
        return value.strip(' :：/.-')
    for i, line in enumerate(lines):
        line = unicodedata.normalize('NFC', line)
        normalized = fold(line).lower()
        for key, pattern in patterns.items():
            match = re.search(pattern, normalized)
            if match and not fields[key]:
                # Capture original Unicode text using the same character offsets.
                value = clean_value(line[match.start(1):])
                if not value and i + 1 < len(lines):
                    candidate = clean_value(unicodedata.normalize('NFC', lines[i + 1]))
                    normalized_candidate = fold(candidate).lower()
                    if not any(re.search(p, normalized_candidate) for p in patterns.values()) and not re.search(labels, normalized_candidate):
                        value = candidate
                if key == 'Ngày sinh':
                    date = re.search(r'\b(\d{1,2})\s*[/.-]\s*(\d{1,2})\s*[/.-]\s*(\d{4})\b', value)
                    value = ''
                    if date:
                        try:
                            value = datetime(int(date[3]), int(date[2]), int(date[1])).strftime('%d/%m/%Y')
                        except ValueError:
                            pass
                if key == 'Số định danh':
                    number = re.fullmatch(r'[0-9\s]{12,}', value)
                    value = re.sub(r'\s', '', value) if number else ''
                    if len(value) != 12:
                        value = ''
                if key == 'Họ và tên':
                    if re.search(labels, fold(value).lower()) or any(c.isdigit() for c in value) or len(value.split()) < 2:
                        value = ''
                fields[key] = value
    return fields

def evaluate_rules(q1, q2, q3, q4, q5):
    answers = (q1, q2, q3, q4, q5)
    if any(answer not in (YES, NO) for answer in answers):
        raise ValueError('Vui lòng trả lời Có hoặc Không cho đủ 5 câu hỏi.')
    weights = (3, 2, 3, 2, 2)
    descriptions = ('Có người đề nghị mở rồi giao tài khoản/thẻ cho họ dùng.',
                    'Được hứa trả tiền chỉ vì mở tài khoản.',
                    'Có người yêu cầu mật khẩu, OTP hoặc SIM đăng ký ngân hàng.',
                    'Được giới thiệu qua tuyển dụng online/Telegram và đang làm nhiệm vụ.',
                    'Đang mở tài khoản theo hướng dẫn trực tiếp của người lạ.')
    score = sum(w for answer, w in zip(answers, weights) if answer == YES)
    level = 'Cao' if score >= 4 or q1 == YES or q3 == YES else ('Trung bình' if score else 'Thấp')
    reasons = [f'Q{i}: {text}' for i, (answer, text) in enumerate(zip(answers, descriptions), 1) if answer == YES]
    guidance = {'Thấp': 'Chưa thấy tín hiệu từ câu trả lời; kết quả này không chứng minh an toàn hoặc phê duyệt mở tài khoản.',
                'Trung bình': 'Hãy cân nhắc mục đích mở tài khoản. Không giao tài khoản, mật khẩu hoặc OTP cho người khác.',
                'Cao': 'Nên tạm dừng mở tài khoản và liên hệ ngân hàng qua kênh chính thức. Cảnh báo cần được xem xét thêm, không phải kết luận gian lận.'}[level]
    return {'level': level, 'score': score, 'max_score': 12, 'reasons': reasons,
            'guidance': guidance, 'has_flags': bool(score), 'rules_version': 'ChuVi-rules-2.0'}


def decision(ocr_ok, face_ok, risk):
    if risk['has_flags']:
        return 'CẦN HỖ TRỢ', 'Nên tạm dừng và liên hệ ngân hàng qua kênh chính thức. Cảnh báo không phải kết luận gian lận.'
    if not ocr_ok or not face_ok:
        return 'CHƯA ĐỦ KẾT QUẢ', 'Cần kiểm tra lại giấy tờ, ảnh hoặc công cụ. Không suy ra danh tính đã được xác minh.'
    return 'HOÀN TẤT BẢN MẪU', 'Đã chạy OCR và so khớp khuôn mặt; chưa kiểm tra người thật, tính thật của giấy tờ hoặc dữ liệu dân cư. Không phải phê duyệt mở tài khoản.'
