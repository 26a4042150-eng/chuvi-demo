"""Local ML intent classifier and live-profile-grounded quick support assistant."""
from __future__ import annotations

import math
import re
from collections import Counter
import numpy as np

from case_store import STATUSES
from core import DISPLAY_MATCH_THRESHOLD, display_face_score, fold
import risk_rules
import workflow as flow

STEP_NAMES = {
    0: 'Bước 1 (Đồng ý & bắt đầu)',
    1: 'Bước 2 (Giấy tờ tùy thân)',
    2: 'Bước 2 (Xác nhận thông tin giấy tờ)',
    3: 'Bước 3 (Chân dung & so khớp)',
    4: 'Bước 4 (Lưu ý an toàn & câu hỏi cảnh báo)',
    5: 'Bước 5 (Kiểm tra & gửi hồ sơ)',
}

# Labeled training corpus for local TF-IDF (word + character n-gram) ML intent classification.
INTENT_TRAINING_SAMPLES: dict[str, tuple[str, list[str]]] = {
    'consent_prepare': (
        'Xác nhận thông tin',
        [
            'Tôi cần chuẩn bị những gì?',
            'Cần giấy tờ gì để đăng ký mở hồ sơ eKYC?',
            'Chuẩn bị ảnh căn cước và camera như thế nào?',
            'Quy trình định danh cần mấy bước và cần chuẩn bị gì?',
            'Chụp CCCD có cần thiết bị có camera không?',
        ],
    ),
    'consent_disabled': (
        'Xác nhận thông tin',
        [
            'Vì sao nút Tiếp tục bị mờ?',
            'Tại sao nút tiếp tục ở bước đồng ý không bấm được?',
            'Tôi chưa tích đồng ý xử lý thông tin nên nút bị khóa',
            'Nút tiếp tục không sáng dù đã vào hồ sơ',
        ],
    ),
    'consent_save_later': (
        'Xác nhận thông tin',
        [
            'Tôi có thể làm tiếp vào lúc khác không?',
            'Làm dở hồ sơ có lưu nháp để mai làm tiếp được không?',
            'Cách tạm dừng và lưu nháp hồ sơ đang nhập',
            'Thoát ra ngoài có bị mất dữ liệu đã nhập không?',
        ],
    ),
    'consent_cancel': (
        'Xác nhận thông tin',
        [
            'Tôi không muốn tiếp tục hồ sơ này',
            'Cách hủy hồ sơ nháp không làm nữa',
            'Tôi muốn xóa bỏ hồ sơ đang tạo dở',
            'Hủy hồ sơ hay lưu nháp khác nhau thế nào?',
        ],
    ),
    'docs_unreadable': (
        'Giấy tờ và đọc thông tin',
        [
            'Không đọc được thông tin giấy tờ',
            'Tải ảnh căn cước lên nhưng hệ thống báo chưa đọc được OCR',
            'Ảnh bị lỗi định dạng hoặc quá dung lượng 8 MB',
            'Hệ thống không nhận diện được chữ trên CCCD',
            'Ảnh giấy tờ bị mờ lóa không đọc được',
        ],
    ),
    'docs_wrong_fields': (
        'Giấy tờ và đọc thông tin',
        [
            'Họ tên hoặc số định danh bị đọc sai',
            'Thông tin ngày sinh hoặc tên trên căn cước đọc nhầm',
            'Kết quả OCR bị sai số CCCD so với giấy tờ gốc',
            'Làm sao sửa hoặc tải lại ảnh khi đọc sai tên?',
        ],
    ),
    'docs_rotated': (
        'Giấy tờ và đọc thông tin',
        [
            'Ảnh bị xoay hoặc mất một góc',
            'Ảnh căn cước bị nghiêng ngược chiều hoặc cắt mất mép',
            'Thẻ CCCD không đủ bốn góc trong ảnh',
            'Xoay ảnh giấy tờ sao cho đúng chiều',
        ],
    ),
    'docs_stuck': (
        'Giấy tờ và đọc thông tin',
        [
            'Đã tải ảnh nhưng chưa chuyển tiếp được',
            'Chọn đủ hai mặt ảnh rồi nhưng chưa sang bước sau được',
            'Tôi đã tải mặt trước mặt sau sao vẫn đứng ở bước giấy tờ?',
            'Bấm xác nhận thông tin giấy tờ chỗ nào để tiếp tục?',
        ],
    ),
    'portrait_camera': (
        'Ảnh chân dung',
        [
            'Không mở được camera',
            'Trình duyệt không bật được webcam để chụp ảnh',
            'Lỗi quyền truy cập camera khi chụp chân dung',
            'Máy báo không tìm thấy thiết bị camera',
        ],
    ),
    'portrait_pose': (
        'Ảnh chân dung',
        [
            'Tôi cần chụp chân dung như thế nào?',
            'Hướng dẫn tư thế chụp ảnh mặt qua webcam',
            'Chụp selfie cần ánh sáng và góc mặt ra sao?',
            'Có được chụp hai người trong ảnh chân dung không?',
        ],
    ),
    'portrait_mismatch': (
        'Ảnh chân dung',
        [
            'Kết quả báo khuôn mặt chưa khớp',
            'So khớp khuôn mặt không đạt hoặc điểm tương đồng thấp',
            'Tại sao chụp mặt thật với ảnh căn cước mẫu không khớp?',
            'Điểm đối chiếu khuôn mặt chưa vượt ngưỡng cần bao nhiêu phần trăm?',
        ],
    ),
    'portrait_waiting': (
        'Ảnh chân dung',
        [
            'Đã chụp nhưng chưa thấy kết quả',
            'Chụp ảnh xong sao chưa tự chuyển sang bước tiếp theo?',
            'Hệ thống đang xử lý đối chiếu khuôn mặt mất bao lâu?',
            'So khớp xong rồi làm gì để sang bước cảnh báo?',
        ],
    ),
    'risk_notice': (
        'Cảnh báo an toàn',
        [
            'Vì sao cần xác nhận đã đọc lưu ý?',
            'Phần lưu ý an toàn trước khi trả lời câu hỏi có ý nghĩa gì?',
            'Tại sao phải tích tôi đã đọc các lưu ý an toàn?',
            'Nội dung cảnh báo mất quyền kiểm soát tài khoản là gì?',
        ],
    ),
    'risk_choices': (
        'Cảnh báo an toàn',
        [
            'Tôi nên chọn Có hay Không?',
            'Nếu phân vân câu hỏi cảnh báo thì trả lời sao cho đúng?',
            'Chọn Có có ảnh hưởng xấu gì đến hồ sơ không?',
            'Cách trả lời 7 câu hỏi đánh giá nguy cơ bị dẫn dụ',
        ],
    ),
    'risk_essays': (
        'Cảnh báo an toàn',
        [
            'Các ô mô tả có bắt buộc không?',
            'Ô thông tin bổ sung tối đa bao nhiêu ký tự và có cần điền hết?',
            'Có nên nhập mật khẩu hoặc OTP vào ô giải trình không?',
            'Vì sao hiện thêm ô giải trình khi chọn Có hoặc Không?',
        ],
    ),
    'risk_incomplete': (
        'Cảnh báo an toàn',
        [
            'Tôi đã trả lời nhưng chưa tiếp tục được',
            'Bấm tiếp tục ở phần câu hỏi cảnh báo bị báo thiếu câu',
            'Kiểm tra xem còn câu nào trong 7 câu chưa chọn',
            'Chưa sang bước kiểm tra hồ sơ được sau khi trả lời câu hỏi',
        ],
    ),
    'review_submit': (
        'Kiểm tra và gửi hồ sơ',
        [
            'Vì sao chưa bấm Gửi hồ sơ được?',
            'Nút Gửi hồ sơ bị khóa hoặc báo thiếu bước',
            'Cần điều kiện gì để nộp hồ sơ cho nhân viên?',
            'Tôi chưa tích xác nhận cảnh báo nên chưa gửi được',
        ],
    ),
    'review_high_risk': (
        'Kiểm tra và gửi hồ sơ',
        [
            'Cảnh báo cao có nghĩa là bị từ chối không?',
            'Mức cảnh báo Cao hay Trung bình có bị hủy hồ sơ không?',
            'Nếu mức rủi ro cao thì có nộp được cho nhân viên xem xét không?',
            'Ý nghĩa của mức cảnh báo Thấp Trung bình Cao',
        ],
    ),
    'review_staff_receive': (
        'Kiểm tra và gửi hồ sơ',
        [
            'Làm sao biết nhân viên đã nhận hồ sơ?',
            'Gửi hồ sơ xong trạng thái chuyển thành gì?',
            'Nhân viên ngân hàng có thấy hồ sơ ngay sau khi tôi nộp không?',
            'Phân biệt trạng thái Đã gửi và Đang xem xét',
        ],
    ),
    'review_chat_vs_submit': (
        'Kiểm tra và gửi hồ sơ',
        [
            'Chat với nhân viên có tự gửi hồ sơ không?',
            'Nhắn tin ở khung liên hệ thì hồ sơ có được tính là đã nộp chưa?',
            'Sự khác nhau giữa nhắn tin hỗ trợ và bấm nút Gửi hồ sơ',
        ],
    ),
    'tracking_where': (
        'Theo dõi hồ sơ',
        [
            'Hồ sơ đã gửi đang ở đâu?',
            'Xem trạng thái xử lý hồ sơ hiện tại ở chỗ nào?',
            'Hồ sơ đang ở trạng thái Đã duyệt hay Đang xem xét?',
            'Danh sách hồ sơ có tự cập nhật trạng thái không?',
        ],
    ),
    'tracking_needs_info': (
        'Theo dõi hồ sơ',
        [
            'Nhân viên yêu cầu bổ sung thì làm gì?',
            'Hồ sơ bị chuyển Cần bổ sung cần sửa lại bước nào?',
            'Cách xem ghi chú yêu cầu bổ sung của nhân viên và gửi lại',
        ],
    ),
    'tracking_wait_reply': (
        'Theo dõi hồ sơ',
        [
            'Tôi đã nhắn nhưng chưa có phản hồi',
            'Chờ nhân viên trả lời tin nhắn bao lâu và có cần tải lại trang?',
            'Đã gửi câu hỏi nhưng chưa thấy nhân viên nhắn lại',
        ],
    ),
    'tracking_history': (
        'Theo dõi hồ sơ',
        [
            'Tôi muốn xem lại tin nhắn cũ',
            'Lịch sử trò chuyện với nhân viên có bị mất khi tải lại trang không?',
            'Cách mở lại cuộc trò chuyện cũ của một hồ sơ',
        ],
    ),
    'general_scope': (
        'Hỗ trợ hồ sơ',
        [
            'Tôi có thể nhờ nhân viên hỗ trợ việc gì?',
            'Nhân viên hỗ trợ được các lỗi nào trong quá trình làm hồ sơ?',
            'Liên hệ nhân viên cần mô tả thông tin gì và tránh gửi gì?',
        ],
    ),
    'general_choose_profile': (
        'Hỗ trợ hồ sơ',
        [
            'Tôi cần chọn hồ sơ nào để trao đổi?',
            'Mỗi hồ sơ có khung chat riêng với nhân viên đúng không?',
            'Cách chọn đúng mã hồ sơ khi liên hệ hỗ trợ',
        ],
    ),
    'general_send_fail': (
        'Hỗ trợ hồ sơ',
        [
            'Tin nhắn chưa gửi được thì làm gì?',
            'Khung chat báo lỗi gửi tin nhắn hoặc mất kết nối',
            'Bấm câu hỏi gợi ý có tự gửi tin nhắn tới nhân viên không?',
        ],
    ),
}


def _tokenize_with_ngrams(text: str) -> Counter[str]:
    cleaned = fold(str(text or '')).lower()
    cleaned = re.sub(r'[^a-z0-9\s]', ' ', cleaned)
    words = [w for w in cleaned.split() if w]
    counts: Counter[str] = Counter()
    for w in words:
        counts[f'w:{w}'] += 1.0
    for a, b in zip(words, words[1:]):
        counts[f'bg:{a}_{b}'] += 1.2
    joined = ' '.join(words)
    if len(joined) >= 3:
        for i in range(len(joined) - 2):
            counts[f'c3:{joined[i:i+3]}'] += 0.45
    return counts


class IntentClassifier:
    """Lightweight TF-IDF centroid classifier trained on labeled Vietnamese support utterances."""

    def __init__(self, samples: dict[str, tuple[str, list[str]]]):
        self.intent_ids: list[str] = []
        self.intent_topics: dict[str, str] = {}
        docs: list[tuple[str, Counter[str]]] = []
        df: Counter[str] = Counter()

        for intent_id, (topic, utterances) in samples.items():
            self.intent_ids.append(intent_id)
            self.intent_topics[intent_id] = topic
            for text in utterances:
                tokens = _tokenize_with_ngrams(text)
                docs.append((intent_id, tokens))
                for term in tokens:
                    df[term] += 1

        total_docs = max(1, len(docs))
        self.vocab: dict[str, int] = {term: idx for idx, term in enumerate(sorted(df))}
        self.idf = np.array(
            [math.log((1.0 + total_docs) / (1.0 + df[term])) + 1.0 for term in sorted(df)],
            dtype=np.float64,
        )

        # Build L2-normalized per-document matrix and per-intent centroid matrix for fast similarity inference.
        centroid_rows: dict[str, list[np.ndarray]] = {iid: [] for iid in self.intent_ids}
        self.doc_intents: list[str] = []
        doc_vectors: list[np.ndarray] = []
        for intent_id, tokens in docs:
            vec = self._vectorize(tokens)
            centroid_rows[intent_id].append(vec)
            self.doc_intents.append(intent_id)
            doc_vectors.append(vec)

        self.doc_matrix = np.vstack(doc_vectors)
        centroids = []
        for iid in self.intent_ids:
            mean_vec = np.mean(centroid_rows[iid], axis=0)
            norm = float(np.linalg.norm(mean_vec))
            centroids.append(mean_vec / norm if norm > 0 else mean_vec)
        self.centroid_matrix = np.vstack(centroids)

    def _vectorize(self, tokens: Counter[str]) -> np.ndarray:
        vec = np.zeros(len(self.vocab), dtype=np.float64)
        for term, tf in tokens.items():
            idx = self.vocab.get(term)
            if idx is not None:
                vec[idx] = (1.0 + math.log(tf)) * self.idf[idx]
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 0 else vec

    def predict(self, question: str) -> tuple[str, float]:
        vec = self._vectorize(_tokenize_with_ngrams(question))
        if float(np.linalg.norm(vec)) == 0.0:
            return 'general_scope', 0.0
        # Blend centroid similarity and nearest training exemplar similarity for crisp intent matching.
        centroid_scores = self.centroid_matrix @ vec
        doc_scores = self.doc_matrix @ vec
        best_doc_by_intent = np.zeros(len(self.intent_ids), dtype=np.float64)
        intent_pos = {iid: i for i, iid in enumerate(self.intent_ids)}
        for d_idx, score in enumerate(doc_scores):
            i_idx = intent_pos[self.doc_intents[d_idx]]
            if score > best_doc_by_intent[i_idx]:
                best_doc_by_intent[i_idx] = score
        blended = 0.4 * centroid_scores + 0.6 * best_doc_by_intent
        best_idx = int(np.argmax(blended))
        return self.intent_ids[best_idx], round(float(max(0.0, min(1.0, blended[best_idx]))), 3)


_CLASSIFIER = IntentClassifier(INTENT_TRAINING_SAMPLES)


def _snapshot_context(profile_row: dict, state: dict, staff_name: str | None) -> dict:
    """Extract safe, customer-owned profile state summary for grounding quick answers."""
    pid = profile_row['id']
    code = 'CV-' + pid[:8].upper()
    status = profile_row['status']
    status_label = STATUSES.get(status, status)
    step = int(state.get('step', 0) or 0)
    consent = bool(state.get('consent'))
    doc = state.get('document') or {}
    doc_status = doc.get('status') or ''
    fields = doc.get('fields') or {}
    missing_fields = [k for k in ('Họ và tên', 'Ngày sinh', 'Số định danh') if not fields.get(k)]
    doc_errors = list(doc.get('validation_errors') or [])
    reviewed = bool(state.get('reviewed'))

    matching = state.get('matching') or {}
    portrait = state.get('portrait') or {}
    identity_result = flow.identity_feedback(state)
    display_sim = display_face_score(matching.get('similarity_percent'))
    face_passed = flow.matching_passes(matching)

    safety_read = workflow_safety_read(state)
    pending = state.get('pending_assessment') or state.get('risk_assessment') or {}
    catalog_count = len(risk_rules.QUESTIONS)
    answered_list = pending.get('answers') or []
    answered_count = sum(1 for a in answered_list[:catalog_count] if a in ('Có', 'Không'))
    missing_q_numbers = [
        i + 1 for i in range(catalog_count)
        if i >= len(answered_list) or answered_list[i] not in ('Có', 'Không')
    ]
    risk = state.get('risk') or {}
    outdated_q = bool(risk and risk.get('rules_version') != risk_rules.VERSION)

    events = profile_row.get('events') or []
    latest_needs_info = next((e.get('note', '') for e in reversed(events) if e.get('kind') == 'needs_info'), '')
    latest_decision = next((e.get('note', '') for e in reversed(events) if e.get('kind') in ('approve', 'reject', 'close')), '')

    return {
        'code': code,
        'status': status,
        'status_label': status_label,
        'step': step,
        'step_label': STEP_NAMES.get(step, f'Bước {step + 1}'),
        'consent': consent,
        'doc_status': doc_status,
        'has_front': bool(doc.get('front')),
        'has_back': bool(doc.get('back')),
        'fields': fields,
        'missing_fields': missing_fields,
        'doc_errors': doc_errors,
        'reviewed': reviewed,
        'matching_status': matching.get('status'),
        'portrait_status': portrait.get('status'),
        'identity_result': identity_result,
        'display_sim': display_sim,
        'face_passed': face_passed,
        'safety_read': safety_read,
        'answered_count': answered_count,
        'catalog_count': catalog_count,
        'missing_q_numbers': missing_q_numbers,
        'risk': risk,
        'outdated_q': outdated_q,
        'staff_name': staff_name,
        'latest_needs_info': latest_needs_info,
        'latest_decision': latest_decision,
    }


def workflow_safety_read(state: dict) -> bool:
    return flow.has_read_safety_notice(state)


def _next_blocking_summary(ctx: dict) -> str:
    """Summarize exact incomplete checklist items blocking submission or advancing."""
    blockers = []
    if not ctx['consent']:
        blockers.append('chưa tích đồng ý xử lý dữ liệu ở Bước 1')
    if ctx['doc_status'] != 'complete':
        blockers.append('chưa hoàn tất đọc đủ 3 trường thông tin CCCD ở Bước 2')
    elif not ctx['reviewed']:
        blockers.append('chưa tích xác nhận đối chiếu thông tin giấy tờ ở Bước 2')
    if not ctx['face_passed']:
        if ctx['display_sim'] is not None:
            blockers.append(
                f"so khớp khuôn mặt đạt {ctx['display_sim']:.2f}% (cần trên {DISPLAY_MATCH_THRESHOLD:g}%)"
            )
        else:
            blockers.append('chưa hoàn tất chụp chân dung & so khớp khuôn mặt ở Bước 3')
    if not ctx['safety_read']:
        blockers.append('chưa tích xác nhận đã đọc lưu ý an toàn ở Bước 4')
    if not ctx['risk'] or ctx['outdated_q']:
        if ctx['answered_count'] < ctx['catalog_count']:
            blockers.append(f"mới trả lời {ctx['answered_count']}/{ctx['catalog_count']} câu hỏi cảnh báo")
        else:
            blockers.append('chưa bấm Tiếp tục để lưu kết quả bộ câu hỏi cảnh báo')
    if not blockers:
        return (
            f"Hồ sơ {ctx['code']} đã đủ tất cả điều kiện kỹ thuật (OCR đầy đủ, đối chiếu khuôn mặt "
            f"{ctx['display_sim']:.2f}%, {ctx['catalog_count']}/{ctx['catalog_count']} câu hỏi mức {ctx['risk'].get('level', '—')}). "
            'Bạn chỉ cần tích ô xác nhận đã đọc cảnh báo ở cuối trang rồi bấm Gửi hồ sơ.'
            if ctx['display_sim'] is not None else
            f"Hồ sơ {ctx['code']} đã đủ điều kiện, bạn có thể tích ô xác nhận rồi bấm Gửi hồ sơ."
        )
    return f"Trên hồ sơ {ctx['code']} hiện tại ({ctx['step_label']}), bạn còn vướng: " + '; '.join(blockers) + '.'


def _ground_answer(intent_id: str, ctx: dict) -> tuple[str, list[str]]:
    """Build concrete quick answer & diagnostic facts grounded in current profile data."""
    facts: list[str] = [f"Hồ sơ: {ctx['code']} ({ctx['status_label']})"]
    code = ctx['code']

    if intent_id == 'consent_prepare':
        facts.append(f"Tiến độ hiện tại: {ctx['step_label']}")
        return (
            f"Với hồ sơ {code} (hiện ở {ctx['step_label']}), bạn cần ảnh rõ nét hai mặt CCCD (JPG/PNG tối đa 8 MB mỗi ảnh) "
            'và thiết bị có camera để chụp chân dung đối chiếu. '
            + ('Bạn đã xác nhận đồng ý xử lý dữ liệu và có thể tiếp tục các bước tiếp theo.'
               if ctx['consent'] else 'Hiện bạn chưa tích xác nhận đồng ý ở Bước 1.'),
            facts,
        )

    if intent_id == 'consent_disabled':
        if not ctx['consent'] and ctx['step'] == 0:
            return (
                f"Hồ sơ {code} đang ở Bước 1 và chưa tích ô đồng ý xử lý dữ liệu. "
                'Hãy tích ô xác nhận giấy tờ thuộc về bạn ở phía trên, nút Tiếp tục sẽ sáng ngay.',
                facts,
            )
        return (_next_blocking_summary(ctx), facts)

    if intent_id in ('consent_save_later', 'consent_cancel'):
        if ctx['status'] == 'draft':
            return (
                f"Hồ sơ {code} đang ở trạng thái Nháp ({ctx['step_label']}). "
                'Nếu muốn làm tiếp lúc khác, bấm Quay lại danh sách hoặc Lưu nháp / Hủy hồ sơ rồi chọn Lưu nháp (ảnh mới chọn chưa bấm xử lý cần chọn lại). '
                'Nếu không làm nữa, chọn Hủy hồ sơ để xóa bản nháp và ảnh đã tải lên.',
                facts,
            )
        return (
            f"Hồ sơ {code} hiện có trạng thái {ctx['status_label']} (không còn là bản nháp chưa nộp). "
            'Bạn có thể quay lại Hồ sơ của tôi bất kỳ lúc nào mà dữ liệu đã nộp vẫn được lưu nguyên vẹn.',
            facts,
        )

    if intent_id in ('docs_unreadable', 'docs_wrong_fields', 'docs_rotated', 'docs_stuck'):
        if ctx['doc_status'] == 'complete':
            facts.append('OCR: Đủ 3 trường thông tin')
            found_summary = (
                f"Họ tên: {ctx['fields'].get('Họ và tên', '—')} · Ngày sinh: {ctx['fields'].get('Ngày sinh', '—')}"
            )
            if intent_id == 'docs_wrong_fields':
                return (
                    f"Hồ sơ {code} hiện đọc được {found_summary}. "
                    'Nếu thông tin sai so với thẻ gốc, đừng tích xác nhận: bấm × để bỏ ảnh lỗi, tải lại ảnh JPG/PNG rõ nét (tối đa 8 MB) rồi bấm Tiếp tục đọc lại.',
                    facts,
                )
            if not ctx['reviewed']:
                return (
                    f"Ảnh hai mặt của {code} đã đọc đủ thông tin ({found_summary}). "
                    'Để chuyển tiếp sang Bước 3, hãy tích vào ô xác nhận thông tin khớp với giấy tờ rồi bấm Tiếp tục.',
                    facts,
                )
            return (
                f"Bước giấy tờ của {code} đã đọc đủ 3 trường và đã xác nhận đối chiếu ({found_summary}). "
                'Hệ thống dùng ảnh JPG/PNG tối đa 8 MB và tự căn chỉnh góc thẻ; bạn có thể chuyển tiếp hoặc bấm × chọn lại ảnh nếu muốn cập nhật.',
                facts,
            )

        missing_txt = ', '.join(ctx['missing_fields']) if ctx['missing_fields'] else 'chưa đủ thông tin'
        err_txt = ' '.join(ctx['doc_errors']) if ctx['doc_errors'] else ''
        facts.append(f"OCR: {ctx['doc_status'] or 'Chưa xử lý'}")
        return (
            f"Trên hồ sơ {code}, bước đọc giấy tờ hiện chưa hoàn tất ({missing_txt}). "
            + (f"Hệ thống ghi nhận: {err_txt} " if err_txt else '')
            + 'Hãy chọn đúng ảnh JPG hoặc PNG tối đa 8 MB cho cả mặt trước và mặt sau, chụp thẳng đủ 4 góc không lóa chữ rồi bấm Tiếp tục.',
            facts,
        )

    if intent_id == 'portrait_camera':
        facts.append('Trạng thái camera: Kiểm tra quyền trình duyệt')
        return (
            f"Để chụp chân dung cho {code}, hãy cấp quyền Camera cho trình duyệt trên biểu tượng ổ khóa thanh địa chỉ và tắt các app khác đang dùng webcam (Zalo/Zoom/Meet), rồi bấm Mở camera lại. "
            + ('Hồ sơ hiện đã có kết quả so khớp đạt yêu cầu.' if ctx['face_passed'] else ''),
            facts,
        )

    if intent_id == 'portrait_pose':
        return (
            f"Khi chụp cho hồ sơ {code}, hãy nhìn thẳng vào camera, giữ chỉ một khuôn mặt rõ nét và đủ ánh sáng. "
            f"Bấm Chụp ảnh để hệ thống đối chiếu với ảnh trên CCCD (cần điểm hiển thị trên {DISPLAY_MATCH_THRESHOLD:g}%).",
            facts,
        )

    if intent_id == 'portrait_mismatch':
        if ctx['display_sim'] is not None:
            facts.append(f"Điểm hiển thị gần nhất: {ctx['display_sim']:.2f}%")
            if ctx['face_passed']:
                return (
                    f"Hồ sơ {code} thực tế ĐÃ ĐẠT so khớp khuôn mặt ({ctx['display_sim']:.2f}%, vượt ngưỡng >{DISPLAY_MATCH_THRESHOLD:g}%). "
                    'Bạn có thể bấm Tiếp tục để sang Bước 4.',
                    facts,
                )
            return (
                f"Lượt chụp gần nhất của hồ sơ {code} đạt {ctx['display_sim']:.2f}%, chưa vượt ngưỡng >{DISPLAY_MATCH_THRESHOLD:g}% theo thang hiển thị. "
                'Hãy chụp lại nơi đủ sáng, chính diện và đảm bảo ảnh mặt trước là khuôn mặt thật của bạn (CCCD mẫu minh họa sẽ không khớp với mặt thật).',
                facts,
            )
        return (
            f"Hồ sơ {code} chưa có kết quả so khớp khuôn mặt nào. Hãy bấm Mở camera → Chụp ảnh rõ mặt chính diện (ngưỡng đạt >{DISPLAY_MATCH_THRESHOLD:g}%).",
            facts,
        )

    if intent_id == 'portrait_waiting':
        if ctx['identity_result']:
            ir = ctx['identity_result']
            facts.append(f"Kết quả chân dung: {ir.get('title', '')}")
            return (
                f"Hồ sơ {code} đã có phản hồi: «{ir.get('title')}» — {ir.get('message')} "
                'Khi đạt điều kiện, bạn bấm Tiếp tục để tự chuyển bước (hệ thống không tự nhảy trang).',
                facts,
            )
        return (
            f"Hồ sơ {code} chưa ghi nhận lượt chụp chân dung hoàn tất. Bấm Chụp ảnh và chờ vài giây để hệ thống đối chiếu và hiển thị kết quả ngay dưới khung camera.",
            facts,
        )

    if intent_id == 'risk_notice':
        facts.append('Lưu ý an toàn: ' + ('Đã xác nhận' if ctx['safety_read'] else 'Chưa xác nhận'))
        return (
            f"Hồ sơ {code} "
            + ('đã xác nhận đọc 4 lưu ý an toàn.' if ctx['safety_read']
               else 'chưa tích xác nhận đã đọc 4 lưu ý an toàn. Phần này giúp bạn nhận diện dấu hiệu mất quyền kiểm soát tài khoản; hãy tích xác nhận rồi bấm Tiếp tục để mở 7 câu hỏi.'),
            facts,
        )

    if intent_id in ('risk_choices', 'risk_essays', 'risk_incomplete'):
        facts.append(f"Câu hỏi cảnh báo: {ctx['answered_count']}/{ctx['catalog_count']} câu")
        if intent_id == 'risk_incomplete':
            if ctx['missing_q_numbers']:
                missing_str = ', '.join(f'câu {n}' for n in ctx['missing_q_numbers'])
                return (
                    f"Trên hồ sơ {code}, bạn mới trả lời {ctx['answered_count']}/{ctx['catalog_count']} câu; hiện còn thiếu {missing_str}. "
                    'Hãy chọn Có hoặc Không cho các câu còn thiếu (bấm Tiếp tục sẽ tự đánh dấu đỏ ô thiếu).',
                    facts,
                )
            if not ctx['safety_read']:
                return (
                    f"Hồ sơ {code} cần tích xác nhận đã đọc lưu ý an toàn trước khi hoàn tất bộ câu hỏi.",
                    facts,
                )
            return (_next_blocking_summary(ctx), facts)
        if intent_id == 'risk_essays':
            return (
                'Các ô mô tả bổ sung không bắt buộc, tối đa 500 ký tự mỗi ô và tự hiện theo câu trả lời của bạn. '
                'Tuyệt đối không nhập mật khẩu, mã OTP hoặc số tài khoản ngân hàng vào đây.',
                facts,
            )
        return (
            f"Trên hồ sơ {code} (đã trả lời {ctx['answered_count']}/{ctx['catalog_count']} câu), hãy chọn Có hoặc Không đúng theo hoàn cảnh thực tế của bạn. "
            'Nếu có câu chưa chắc chắn, bạn có thể nhắn mô tả tình huống tại khung chat này để nhân viên hướng dẫn.',
            facts,
        )

    if intent_id == 'review_submit':
        return (_next_blocking_summary(ctx), facts)

    if intent_id == 'review_high_risk':
        if ctx['risk']:
            level = ctx['risk'].get('level', '—')
            score = ctx['risk'].get('score', '—')
            facts.append(f"Mức cảnh báo hiện tại: {level} ({score} điểm)")
            return (
                f"Hồ sơ {code} hiện có mức cảnh báo «{level}» ({score} điểm). "
                'Cảnh báo cao KHÔNG tự động từ chối hay kết luận gian lận — nó chỉ nhắc bạn kiểm tra nguy cơ bị dẫn dụ và bạn vẫn có thể đọc khuyến nghị, trao đổi với nhân viên trước khi quyết định gửi hoặc hủy.',
                facts,
            )
        return (
            'Mức cảnh báo phản ánh dấu hiệu từ 7 câu hỏi, không phải kết luận từ chối. Khi hoàn thành câu hỏi, hệ thống sẽ hiện mức Thấp/Trung bình/Cao kèm khuyến nghị cụ thể.',
            facts,
        )

    if intent_id in ('review_staff_receive', 'tracking_where'):
        staff_txt = f"Nhân viên phụ trách: {ctx['staff_name']}" if ctx['staff_name'] else 'Chưa có nhân viên tiếp nhận'
        facts.append(staff_txt)
        if ctx['status'] == 'submitted':
            return (
                f"Hồ sơ {code} đang ở trạng thái Đã gửi và đã nằm trong hàng đợi của nhân viên ngân hàng. "
                'Khi nhân viên tiếp nhận, trạng thái sẽ tự động chuyển sang Đang xem xét.',
                facts,
            )
        if ctx['status'] == 'in_review':
            return (
                f"Hồ sơ {code} hiện đang ở trạng thái Đang xem xét ({staff_txt}). "
                'Nhân viên đang kiểm tra thông tin và sẽ phản hồi trực tiếp qua khung chat hoặc cập nhật kết quả tại đây.',
                facts,
            )
        if ctx['status'] in ('approved', 'rejected', 'closed'):
            return (
                f"Hồ sơ {code} đã có kết quả: {ctx['status_label']}. "
                + (f"Nội dung phản hồi: «{ctx['latest_decision']}»." if ctx['latest_decision'] else ''),
                facts,
            )
        return (
            f"Hồ sơ {code} hiện ở trạng thái {ctx['status_label']} ({ctx['step_label']}). "
            'Khi bạn bấm Gửi hồ sơ ở bước cuối, trạng thái sẽ đổi sang Đã gửi để nhân viên tiếp nhận.',
            facts,
        )

    if intent_id == 'review_chat_vs_submit':
        return (
            f"Chat chỉ dùng để trao đổi hỗ trợ; hồ sơ {code} hiện vẫn đang ở trạng thái {ctx['status_label']}. "
            + ('Bạn cần hoàn tất các bước và bấm Gửi hồ sơ thì nhân viên mới nhận được bản nộp chính thức.'
               if ctx['status'] in ('draft', 'needs_info') else 'Hồ sơ của bạn đã được gửi thành công trước đó.'),
            facts,
        )

    if intent_id == 'tracking_needs_info':
        if ctx['status'] == 'needs_info':
            facts.append('Cần cập nhật và gửi lại')
            return (
                f"Hồ sơ {code} đang ở trạng thái Cần bổ sung. "
                + (f"Yêu cầu từ nhân viên: «{ctx['latest_needs_info']}». " if ctx['latest_needs_info'] else '')
                + f"Hiện hồ sơ đang mở ở {ctx['step_label']}; bạn cập nhật phần được yêu cầu, xác nhận lại lưu ý/cảnh báo rồi bấm Gửi hồ sơ.",
                facts,
            )
        return (
            f"Hồ sơ {code} hiện đang ở trạng thái {ctx['status_label']} (không có yêu cầu bổ sung mới). "
            'Nếu sau này nhân viên chuyển sang Cần bổ sung, nội dung cần sửa sẽ hiện ngay đầu trang hồ sơ.',
            facts,
        )

    if intent_id == 'tracking_wait_reply':
        staff_txt = f"nhân viên {ctx['staff_name']} đang phụ trách" if ctx['staff_name'] else 'đang chờ nhân viên tiếp nhận'
        return (
            f"Tin nhắn của hồ sơ {code} được lưu vào hệ thống và tự cập nhật mỗi 2 giây ({staff_txt}). "
            'Hướng dẫn tự động này chỉ phản hồi nhanh theo dữ liệu hiện có; nếu cần nhân viên xem xét trực tiếp, bạn hãy bấm Gửi tin nhắn.',
            facts,
        )

    if intent_id == 'tracking_history':
        return (
            f"Toàn bộ tin nhắn trao đổi của hồ sơ {code} được lưu lâu dài trong CSDL kể cả khi tải lại trang. "
            'Bạn chỉ cần mở lại đúng mã hồ sơ và cuộn lên để xem lịch sử (chỉ mất khi bạn tự xóa hẳn hồ sơ).',
            facts,
        )

    if intent_id == 'general_choose_profile':
        return (
            f"Bạn đang mở đúng khung trao đổi riêng của hồ sơ {code} ({ctx['status_label']} · {ctx['step_label']}). "
            'Mỗi hồ sơ có một luồng trò chuyện độc lập để nhân viên theo dõi chính xác.',
            facts,
        )

    if intent_id == 'general_send_fail':
        return (
            f"Khi gửi lỗi trên hồ sơ {code}, nội dung bạn đang gõ vẫn được giữ nguyên trong ô nhập để bấm Gửi thử lại. "
            'Lưu ý: các gợi ý tự động AI chỉ phân tích cục bộ và không tự gửi tin nhắn tới nhân viên.',
            facts,
        )

    # Default / general_scope
    return (
        f"Bạn đang xem hỗ trợ cho hồ sơ {code} (trạng thái {ctx['status_label']}, {ctx['step_label']}). "
        'Bạn có thể hỏi về đọc CCCD, camera, điểm so khớp khuôn mặt, 7 câu hỏi cảnh báo hoặc tình trạng xử lý — tránh gửi mật khẩu hay mã OTP.',
        facts,
    )


def answer_question(question: str, profile_row: dict, state: dict, staff_name: str | None = None) -> dict:
    """Classify the customer's question with TF-IDF ML and ground the answer in live profile state."""
    cleaned_question = str(question or '').strip()
    if not cleaned_question or len(cleaned_question) > 500:
        raise ValueError('Câu hỏi cần từ 1 đến 500 ký tự.')

    intent_id, confidence = _CLASSIFIER.predict(cleaned_question)
    ctx = _snapshot_context(profile_row, state, staff_name)
    answer, facts = _ground_answer(intent_id, ctx)
    topic = _CLASSIFIER.intent_topics.get(intent_id, 'Hỗ trợ hồ sơ')

    return {
        'question': cleaned_question,
        'intent': intent_id,
        'topic': topic,
        'confidence': confidence,
        'answer': answer,
        'facts': facts,
    }
