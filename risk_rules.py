"""Versioned, deterministic questionnaire from Hồng's BTL_CNDVTC specification.

Free text is optional context for the assigned employee, never an AI/scoring input.
Keep released versions immutable so submitted snapshots remain interpretable.
"""
from copy import deepcopy

VERSION = 'ChuVi-context-1.0'
SAFETY_NOTICE = {
    'version': 'ChuVi-safety-1.0',
    'title': 'Lưu ý trước khi mở tài khoản',
    'items': [
        {'title': 'Tự quản lý tài khoản', 'text': 'Không mở hộ, cho mượn, cho thuê hoặc bàn giao tài khoản đứng tên bạn cho người khác.'},
        {'title': 'Bảo mật thông tin truy cập', 'text': 'Không cung cấp mật khẩu, mã OTP hoặc SIM đăng ký tài khoản cho người khác. Không để người khác điều khiển thiết bị khi đăng ký.'},
        {'title': 'Thận trọng với lời mời nhận tiền', 'text': 'Kiểm tra kỹ yêu cầu mở tài khoản để nhận thù lao, làm nhiệm vụ hoặc nhận tiền rồi chuyển tiếp cho người khác.'},
        {'title': 'Dừng lại khi có dấu hiệu bất thường', 'text': 'Nếu bị thúc ép hoặc chưa rõ mục đích mở tài khoản, hãy tạm dừng và liên hệ ngân hàng qua kênh chính thức để được hỗ trợ.'},
    ],
    'acknowledgement': 'Tôi đã đọc và hiểu các lưu ý an toàn trên.'
}
SOURCE = 'https://docs.google.com/document/d/1560MG8fAMv-VBNGEEJYNKVqkuwDWqcliy6bq9aWKtcw/edit?tab=t.bcan9f5zls2h'
PRIVACY_NOTICE = 'Lưu ý bảo mật: Tuyệt đối không nhập mật khẩu, mã OTP, số CCCD hoặc thông tin tài khoản ngân hàng khác vào nội dung mô tả.'
GROUPS = [
    {'id': 'H1', 'title': 'Tìm việc làm và tuyển dụng trực tuyến',
     'explanation': 'Lời mời làm nhiệm vụ, mở tài khoản để thử việc hoặc nhận rồi chuyển tiền có thể biến tài khoản của bạn thành tài khoản trung gian. Hãy kiểm tra nhà tuyển dụng qua kênh chính thức và không chuyển tiếp tiền theo yêu cầu chưa rõ nguồn gốc.'},
    {'id': 'H2', 'title': 'Nhận tiền công và mở hộ tài khoản',
     'explanation': 'Tiền công mở tài khoản có thể là cách thu gom tài khoản đứng tên người khác. Kể cả mở hộ người quen, bạn có thể mất quyền kiểm soát giao dịch. Không nhận tiền để mở hộ hoặc giao tài khoản; liên hệ ngân hàng để được hỗ trợ.'},
    {'id': 'H3', 'title': 'Chuyển giao quyền kiểm soát và điều khiển thao tác',
     'explanation': 'Giao thẻ, mật khẩu, OTP, SIM hoặc để người khác điều khiển thao tác có thể khiến bạn mất quyền truy cập và kiểm soát giao dịch. Dừng chia sẻ thông tin và chủ động liên hệ ngân hàng qua kênh chính thức.'},
]
QUESTIONS = [
    {'id': 'H1.1', 'group': 'H1', 'weight': 2, 'direct': False, 'text': 'Bạn biết đến yêu cầu mở tài khoản này thông qua tin tuyển dụng trực tuyến (mạng xã hội, Telegram, Zalo) và được yêu cầu làm "nhiệm vụ" để nhận hoa hồng?'},
    {'id': 'H1.2', 'group': 'H1', 'weight': 2, 'direct': False, 'text': 'Nhà tuyển dụng hoặc bên giới thiệu yêu cầu bạn mở tài khoản mới này như điều kiện bắt buộc để "nhận lương thử việc", "xác minh hồ sơ ứng viên" hoặc "nhận tiền ứng trước rồi chuyển lại cho đơn vị khác"?'},
    {'id': 'H2.1', 'group': 'H2', 'weight': 2, 'direct': False, 'text': 'Bạn có được hứa trả một khoản tiền công, thù lao hoặc lợi ích vật chất chỉ để thực hiện việc mở tài khoản ngân hàng này không?'},
    {'id': 'H2.2', 'group': 'H2', 'weight': 3, 'direct': True, 'text': 'Bạn mở tài khoản này để cho người khác sử dụng hộ (kể cả người quen, bạn bè) với lý do họ "bị khóa tài khoản", "không đủ điều kiện mở" hoặc "cần mượn tài khoản để nhận tiền giúp"?'},
    {'id': 'H3.1', 'group': 'H3', 'weight': 3, 'direct': True, 'text': 'Có ai đề nghị bạn mở tài khoản rồi bàn giao lại thẻ vật lý, thông tin tài khoản hoặc quyền sử dụng cho họ sau khi hoàn tất không?'},
    {'id': 'H3.2', 'group': 'H3', 'weight': 3, 'direct': True, 'text': 'Có ai yêu cầu bạn cung cấp tên đăng nhập, mật khẩu, mã xác thực OTP hoặc thẻ SIM gắn với số điện thoại đăng ký tài khoản này không?'},
    {'id': 'H3.3', 'group': 'H3', 'weight': 2, 'direct': False, 'text': 'Bạn có đang thực hiện các bước đăng ký tài khoản theo sự hướng dẫn, giám sát trực tiếp từng thao tác của người khác (ngồi cạnh hoặc gọi video/chia sẻ màn hình) không?'},
]
ESSAYS = [
    {'id': 'T1', 'triggers': [], 'text': 'Mục đích chính khi bạn mở tài khoản này là gì? Gợi ý: Nhận lương chính thức tại cơ quan/doanh nghiệp; Chi tiêu cá nhân; Thanh toán học phí/sinh hoạt; Khác (ghi rõ).'},
    {'id': 'T2', 'triggers': ['H1.1', 'H1.2'], 'text': 'Mô tả ngắn gọn tên vị trí hoặc đơn vị tuyển dụng, kênh bạn tiếp cận thông tin tuyển dụng và lý do bên tuyển dụng yêu cầu bạn mở tài khoản này.'},
    {'id': 'T3', 'triggers': ['H2.1', 'H2.2'], 'text': 'Nêu rõ mối quan hệ của bạn với người đề nghị mở tài khoản, khoản lợi ích được hứa (nếu có) và thỏa thuận về việc ai giữ thẻ hoặc sử dụng tài khoản sau khi mở.'},
    {'id': 'T4', 'triggers': ['H3.1', 'H3.2', 'H3.3'], 'text': 'Cho biết ai đang yêu cầu thông tin hoặc hướng dẫn bạn thao tác, và họ yêu cầu bạn cung cấp những thông tin/thiết bị nào.'},
]
GUIDANCE = {
    'Thấp': 'Duy trì quyền tự chủ tài khoản: tự quản lý và bảo mật mật khẩu, OTP, SIM đăng ký. Từ chối mọi lời đề nghị mượn, thuê hoặc nhận tiền công để bàn giao tài khoản. Chưa ghi nhận dấu hiệu từ câu trả lời không có nghĩa là an toàn tuyệt đối.',
    'Trung bình': 'Thận trọng kiểm tra lại mục đích mở tài khoản. Không nhận tiền rồi chuyển cho nhà tuyển dụng hoặc người giới thiệu; không nhận tiền công để mở hộ tài khoản. Nếu còn băn khoăn, gửi hồ sơ để nhân viên xem xét, hỗ trợ.',
    'Cao': 'Tạm dừng giao dịch với bên thứ ba và liên hệ ngân hàng. Ngừng cung cấp mật khẩu, OTP, thẻ, SIM hoặc làm theo chỉ dẫn của người khác. Bạn có thể hủy yêu cầu; nếu vẫn muốn mở tài khoản cho nhu cầu chính đáng, xác nhận đã đọc và gửi hồ sơ để nhân viên thẩm định. Đây là cảnh báo nguy cơ, không phải kết luận gian lận.',
}
ACKNOWLEDGEMENTS = {
    'Thấp': 'Tôi đã đọc lưu ý an toàn và cam kết tự quản lý tài khoản đứng tên mình.',
    'Trung bình': 'Tôi đã đọc kỹ giải thích rủi ro theo hoàn cảnh và hiểu rõ trách nhiệm của người đứng tên tài khoản.',
    'Cao': 'Tôi đã đọc toàn bộ giải thích rủi ro và khuyến nghị tạm dừng; tôi hiểu rằng việc giao tài khoản hoặc thông tin bảo mật cho người khác có thể vi phạm pháp luật.',
}


def catalog():
    return deepcopy({'version': VERSION, 'questions': QUESTIONS, 'groups': GROUPS,
                     'essays': ESSAYS, 'essay_max_length': 500, 'privacy_notice': PRIVACY_NOTICE,
                     'safety_notice': SAFETY_NOTICE})


def evaluate(answers, essays=None, version=VERSION):
    if version != VERSION:
        raise ValueError('Bộ câu hỏi đã thay đổi. Hãy tải lại và trả lời bộ câu hỏi hiện tại.')
    if not isinstance(answers, list) or len(answers) != len(QUESTIONS) or any(a not in ('Có', 'Không') for a in answers):
        raise ValueError('Vui lòng trả lời Có hoặc Không cho đủ 7 câu hỏi.')
    if essays is None:
        essays = {}
    if not isinstance(essays, dict) or set(essays) - {e['id'] for e in ESSAYS}:
        raise ValueError('Mã câu hỏi tự luận không hợp lệ.')
    if any(not isinstance(v, str) or len(v) > 500 for v in essays.values()):
        raise ValueError('Mỗi câu tự luận tối đa 500 ký tự.')
    selected = [q for q, a in zip(QUESTIONS, answers) if a == 'Có']
    ids = {q['id'] for q in selected}
    active = [e['id'] for e in ESSAYS if (not ids if e['id'] == 'T1' else bool(ids.intersection(e['triggers'])))]
    if any(v.strip() for k, v in essays.items() if k not in active):
        raise ValueError('Câu tự luận không phù hợp với hoàn cảnh đã chọn. Hãy kiểm tra lại.')
    score = sum(q['weight'] for q in selected)
    level = 'Cao' if any(q['direct'] for q in selected) or score >= 4 else 'Trung bình' if score else 'Thấp'
    return {
        'rules_version': VERSION, 'score': score, 'max_score': 17, 'level': level,
        'has_flags': bool(score), 'reasons': [q['id'] + ': ' + q['text'] for q in selected],
        'details': [{**q, 'answer': a, 'points': q['weight'] if a == 'Có' else 0} for q, a in zip(QUESTIONS, answers)],
        'explanations': [deepcopy(g) for g in GROUPS if any(q['group'] == g['id'] for q in selected)],
        'guidance': GUIDANCE[level], 'acknowledgement_text': ACKNOWLEDGEMENTS[level],
        'active_essays': active,
    }


def assessment(answers, essays=None, version=VERSION):
    result = evaluate(answers, essays, version)
    return result, {'version': VERSION, 'answers': list(answers),
                    'essays': {k: (essays or {}).get(k, '').strip() for k in result['active_essays']}}
