"""Staff Management and Verification Portal for ChủVí eKYC.

Provides Profile Management, Profile Details Inspection, Staff-Customer Chat & Supplement Requests,
and Comprehensive Analytics / Risk Reports styled according to Kid's City SaaS Management Dashboard.
"""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from pathlib import Path
import base64
import html
import io
import json
import os
import uuid
import re

from profile_archive import archive_directory, load_profile, list_profiles, save_updated_record
from core import YES, NO, display_face_score, MATCH_PERCENT_THRESHOLD, DISPLAY_MATCH_THRESHOLD

ROOT = Path(__file__).resolve().parent

STAFF_ACCOUNTS = [
    {
        'id': 'NV01',
        'name': 'Nguyễn Văn An',
        'role': 'Trưởng bộ phận Thẩm định eKYC',
        'department': 'Ban Thẩm định & Giám sát Định danh',
        'avatar': '👨‍💼',
        'display': 'NV01 - Nguyễn Văn An (Trưởng bộ phận Thẩm định)'
    },
    {
        'id': 'NV02',
        'name': 'Trần Thị Bích',
        'role': 'Chuyên viên kiểm soát gian lận & rủi ro',
        'department': 'Khối Quản trị Rủi ro & Gian lận',
        'avatar': '👩‍💼',
        'display': 'NV02 - Trần Thị Bích (Kiểm soát rủi ro)'
    },
    {
        'id': 'NV03',
        'name': 'Lê Hoàng Nam',
        'role': 'Chuyên viên thẩm định hồ sơ',
        'department': 'Tổ Nghiệp vụ Thẩm định',
        'avatar': '👨‍⚖️',
        'display': 'NV03 - Lê Hoàng Nam (Chuyên viên thẩm định)'
    }
]

STATUS_METADATA = {
    'submitted': {'label': 'Chờ thẩm định', 'color': '#1d4ed8', 'bg': '#eff6ff', 'border': '#bfdbfe'},
    'under_review': {'label': 'Đang xử lý', 'color': '#b45309', 'bg': '#fffbeb', 'border': '#fde68a'},
    'needs_supplement': {'label': 'Yêu cầu bổ sung', 'color': '#c2410c', 'bg': '#fff7ed', 'border': '#ffedd5'},
    'approved': {'label': 'Đã phê duyệt', 'color': '#15803d', 'bg': '#f0fdf4', 'border': '#bbf7d0'},
    'rejected': {'label': 'Đã từ chối', 'color': '#b91c1c', 'bg': '#fef2f2', 'border': '#fecaca'},
    'draft': {'label': 'Bản nháp', 'color': '#4b5563', 'bg': '#f8fafc', 'border': '#e2e8f0'}
}

RISK_METADATA = {
    'Cao': {'label': 'RỦI RO CAO', 'color': '#991b1b', 'bg': '#fee2e2', 'border': '#fca5a5'},
    'Trung bình': {'label': 'RỦI RO TRUNG BÌNH', 'color': '#92400e', 'bg': '#fef3c7', 'border': '#fcd34d'},
    'Thấp': {'label': 'RỦI RO THẤP', 'color': '#166534', 'bg': '#dcfce7', 'border': '#86efac'},
    'Chưa đánh giá': {'label': 'CHƯA ĐÁNH GIÁ', 'color': '#4b5563', 'bg': '#f3f4f6', 'border': '#e5e7eb'}
}

QUESTION_LABELS = [
    ('Q1', 'Mở rồi giao tài khoản/thẻ cho người khác', 3),
    ('Q2', 'Được hứa trả công để mở tài khoản', 2),
    ('Q3', 'Bị yêu cầu cung cấp mật khẩu, OTP hoặc SIM', 3),
    ('Q4', 'Tham gia tuyển dụng online/Telegram và làm nhiệm vụ', 2),
    ('Q5', 'Mở tài khoản theo hướng dẫn trực tiếp của người lạ', 2)
]

# Modern Enterprise SVG Icons (Clean vector graphics instead of generic AI emojis)
SVG_EYE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>'
SVG_CHAT = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>'
SVG_APPROVE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>'
SVG_REJECT = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>'

SVG_FOLDER = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>'
SVG_CHECK_SHIELD = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/></svg>'
SVG_CLOCK_WARN = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#ea580c" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
SVG_ALERT_TRIANGLE = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
SVG_SHIELD_LOGO = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#143cb8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>'
SVG_BELL = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>'

def esc(text):
    return html.escape(str(text or ''))


@lru_cache(maxsize=64)
def _image_data_uri(resolved_path, max_dim=480):
    """Return a compact base64 JPEG/PNG data URI for reliable Gradio HTML rendering."""
    try:
        from PIL import Image
        with Image.open(resolved_path) as img:
            img = img.convert('RGB')
            img.thumbnail((max_dim, max_dim))
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=84)
            b64 = base64.b64encode(buf.getvalue()).decode('ascii')
            return f'data:image/jpeg;base64,{b64}'
    except Exception:
        return ''


def _resolve_img_src(primary_path, fallback_names=(), max_dim=480):
    candidates = []
    if primary_path:
        candidates.append(Path(primary_path))
    samples_dir = ROOT / 'samples'
    for name in fallback_names:
        candidates.append(samples_dir / name)
    for cand in candidates:
        try:
            if cand.is_file():
                uri = _image_data_uri(str(cand.resolve()), max_dim=max_dim)
                if uri:
                    return uri
        except OSError:
            continue
    return ''

def format_local_time(iso_str):
    if not iso_str:
        return '—'
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        vn_time = dt.astimezone(timezone(timedelta(hours=7)))
        return vn_time.strftime('%d/%m/%Y %H:%M')
    except Exception:
        return str(iso_str)[:16]

def format_date_ymd(iso_str):
    if not iso_str:
        return '2026-04-01'
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        vn_time = dt.astimezone(timezone(timedelta(hours=7)))
        return vn_time.strftime('%Y-%m-%d')
    except Exception:
        return str(iso_str)[:10]

def get_staff_by_id(staff_id):
    for s in STAFF_ACCOUNTS:
        if s['id'] == staff_id or staff_id.startswith(s['id']):
            return s
    return STAFF_ACCOUNTS[0]

def get_profile_code(profile, index=0):
    if profile.get('code'):
        return str(profile['code']).replace('NH', 'HS')
    return f"HS{index+1:03d}"

def seed_sample_profiles(directory=None):
    """Seed realistic profiles matching the Kid's City screenshot records (NH001 to NH006)."""
    folder = archive_directory(directory)
    folder.mkdir(parents=True, exist_ok=True)
    existing = list(folder.glob('*.json'))
    if len(existing) >= 6:
        return
    
    samples_dir = ROOT / 'samples'
    front_img = str(samples_dir / 'front_ekyc_demo.png') if (samples_dir / 'front_ekyc_demo.png').exists() else ''
    back_img = str(samples_dir / 'back_ekyc_demo.png') if (samples_dir / 'back_ekyc_demo.png').exists() else ''
    selfie_img = str(samples_dir / 'selfie_mau.png') if (samples_dir / 'selfie_mau.png').exists() else ''
    
    seeds = [
        {
            'id': '3b8f10a29c114ef3b29d47228a011001',
            'code': 'HS001',
            'status': 'approved',
            'saved_at': '2026-04-01T08:30:00Z',
            'identity': {
                'name': 'NGUYỄN THỊ MAI',
                'date_of_birth': '15/08/1998',
                'masked_id': '••••••••1209',
                'back_fields': {'Đặc điểm nhận dạng': 'Nốt ruồi cách 1cm dưới đuôi mắt phải', 'Ngày cấp': '12/04/2022'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.884,
                'similarity_percent': 86.4,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-01T08:30:00Z', 'type': 'system', 'content': 'Khách hàng gửi hồ sơ eKYC trực tuyến qua ứng dụng.'},
                {'id': 'm2', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-01T09:00:00Z', 'type': 'chat', 'content': 'Hồ sơ đã tiếp nhận, đang tiến hành kiểm tra tính hợp lệ của CCCD và sinh trắc học.'},
                {'id': 'm3', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-01T09:45:00Z', 'type': 'decision', 'content': '✅ HỒ SƠ HỢP LỆ: Giấy tờ rõ nét, khuôn mặt khớp 86.4%, không có cảnh báo dẫn dụ. Đã phê duyệt mở tài khoản.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-01T08:30:00Z', 'note': 'Nộp hồ sơ thành công.'},
                {'action': 'Tiếp nhận thẩm định', 'by': 'Nguyễn Văn An', 'time': '2026-04-01T09:00:00Z', 'note': 'Chuyển sang trạng thái đang xử lý.'},
                {'action': 'Phê duyệt', 'by': 'Nguyễn Văn An', 'time': '2026-04-01T09:45:00Z', 'note': 'Phê duyệt eKYC thành công.'}
            ],
            'answers': [NO, NO, NO, NO, NO],
            'analysis': {
                'result': 'HOÀN THÀNH LUỒNG MINH HỌA — CHỜ XÁC MINH BỔ SUNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 86.4, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 0, 'level': 'Thấp', 'has_flags': False, 'reasons': ['Không có câu trả lời nào ghi nhận nguy cơ bị dẫn dụ.']}
            }
        },
        {
            'id': '7a2c40e11b334bc29f1d58339b022002',
            'code': 'HS002',
            'status': 'needs_supplement',
            'saved_at': '2026-04-05T09:15:00Z',
            'identity': {
                'name': 'LÊ TUẤN ANH',
                'date_of_birth': '22/11/2001',
                'masked_id': '••••••••4582',
                'back_fields': {'Đặc điểm nhận dạng': 'Sẹo chấm 0.5cm mép trái', 'Ngày cấp': '05/01/2023'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.762,
                'similarity_percent': 73.5,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-05T09:15:00Z', 'type': 'system', 'content': 'Khách hàng gửi hồ sơ eKYC trực tuyến.'},
                {'id': 'm2', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-05T10:00:00Z', 'type': 'supplement_request', 'content': '⚠️ YÊU CẦU BỔ SUNG: Ảnh mặt sau CCCD bị lóa ánh đèn ở góc chứa mã MRZ/chip. Đề nghị bạn chụp lại mặt sau trong điều kiện ánh sáng tự nhiên, không bị phản quang.'},
                {'id': 'm3', 'sender': 'Khách hàng (Lê Tuấn Anh)', 'sender_type': 'customer', 'time': '2026-04-05T10:30:00Z', 'type': 'chat', 'content': 'Chào cán bộ, tôi đã kiểm tra và chuẩn bị ảnh chụp lại rồi ạ. Tôi gửi qua đâu được ạ?'},
                {'id': 'm4', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-05T11:00:00Z', 'type': 'chat', 'content': 'Bạn vui lòng truy cập lại cổng khách hàng, chọn bước Giấy tờ tùy thân để tải lại mặt sau và bấm Nộp bổ sung nhé.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-05T09:15:00Z', 'note': 'Hồ sơ mới gửi.'},
                {'action': 'Yêu cầu bổ sung', 'by': 'Nguyễn Văn An', 'time': '2026-04-05T10:00:00Z', 'note': 'Yêu cầu chụp lại mặt sau CCCD do bị chói sáng.'}
            ],
            'answers': [NO, YES, NO, NO, NO],
            'analysis': {
                'result': 'CẦN HỖ TRỢ VỀ QUYỀN CHỦ ĐỘNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 73.5, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 2, 'level': 'Trung bình', 'has_flags': True, 'reasons': ['Có dấu hiệu nhận tiền công hoặc phần thưởng khi mở tài khoản (Q2).']}
            }
        },
        {
            'id': '9c4e51f22c444dc38e2e69440c033003',
            'code': 'HS003',
            'status': 'rejected',
            'saved_at': '2026-04-08T10:45:00Z',
            'identity': {
                'name': 'HOÀNG ĐÌNH TRỌNG',
                'date_of_birth': '05/03/1995',
                'masked_id': '••••••••7711',
                'back_fields': {'Đặc điểm nhận dạng': 'Không có', 'Ngày cấp': '18/09/2021'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.71,
                'similarity_percent': 68.2,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-08T10:45:00Z', 'type': 'system', 'content': 'Khách hàng gửi hồ sơ eKYC trực tuyến.'},
                {'id': 'm2', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-08T11:15:00Z', 'type': 'chat', 'content': 'Phát hiện hồ sơ có điểm rủi ro cao (7 điểm): Khách hàng thừa nhận mở thẻ để giao người khác và tham gia làm nhiệm vụ Telegram.'},
                {'id': 'm3', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-08T11:30:00Z', 'type': 'decision', 'content': '❌ TỪ CHỐI ĐỊNH DANH TRỰC TUYẾN: Nguy cơ cao bị dẫn dụ mở tài khoản phục vụ hành vi vi phạm pháp luật. Khóa luồng eKYC và hướng dẫn khách hàng liên hệ trực tiếp chi nhánh nếu có nhu cầu sử dụng chính chủ.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-08T10:45:00Z', 'note': 'Hồ sơ mới gửi.'},
                {'action': 'Cảnh báo rủi ro cao', 'by': 'Hệ thống', 'time': '2026-04-08T10:50:00Z', 'note': 'Điểm rủi ro = 7 (Q1, Q4, Q5 Có).'},
                {'action': 'Từ chối eKYC', 'by': 'Nguyễn Văn An', 'time': '2026-04-08T11:30:00Z', 'note': 'Từ chối do nguy cơ dẫn dụ cao.'}
            ],
            'answers': [YES, NO, NO, YES, YES],
            'analysis': {
                'result': 'CẦN HỖ TRỢ VỀ QUYỀN CHỦ ĐỘNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 68.2, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 7, 'level': 'Cao', 'has_flags': True, 'reasons': [
                    'Khách hàng có ý định giao tài khoản/thẻ cho người khác (Q1).',
                    'Tham gia nhóm tuyển dụng/làm nhiệm vụ online hoặc Telegram (Q4).',
                    'Được người lạ trực tiếp hướng dẫn mở tài khoản (Q5).'
                ]}
            }
        },
        {
            'id': 'e1f562a33d554ed49f3f70551d044004',
            'code': 'HS004',
            'status': 'submitted',
            'saved_at': '2026-04-12T14:20:00Z',
            'identity': {
                'name': 'VŨ THỊ LAN',
                'date_of_birth': '10/06/2003',
                'masked_id': '••••••••9325',
                'back_fields': {'Đặc điểm nhận dạng': 'Nốt ruồi 0.3cm cánh mũi trái', 'Ngày cấp': '20/10/2024'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.84,
                'similarity_percent': 81.2,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-12T14:20:00Z', 'type': 'system', 'content': 'Khách hàng gửi hồ sơ eKYC trực tuyến. Đang chờ nhân viên thẩm định tiếp nhận.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-12T14:20:00Z', 'note': 'Hồ sơ mới nộp, chờ kiểm tra.'}
            ],
            'answers': [NO, NO, NO, NO, NO],
            'analysis': {
                'result': 'HOÀN THÀNH LUỒNG MINH HỌA — CHỜ XÁC MINH BỔ SUNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 81.2, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 0, 'level': 'Thấp', 'has_flags': False, 'reasons': ['Không có câu trả lời nào ghi nhận nguy cơ bị dẫn dụ.']}
            }
        },
        {
            'id': 'f2a713b44e665fd50a4a81662e055005',
            'code': 'HS005',
            'status': 'under_review',
            'saved_at': '2026-04-15T11:00:00Z',
            'identity': {
                'name': 'TRẦN QUỐC BẢO',
                'date_of_birth': '14/09/1999',
                'masked_id': '••••••••3841',
                'back_fields': {'Đặc điểm nhận dạng': 'Vết chàm mờ sau tai phải', 'Ngày cấp': '15/03/2023'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.81,
                'similarity_percent': 78.9,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-15T11:00:00Z', 'type': 'system', 'content': 'Khách hàng nộp hồ sơ trực tuyến.'},
                {'id': 'm2', 'sender': 'Nguyễn Văn An', 'sender_type': 'staff', 'time': '2026-04-15T11:30:00Z', 'type': 'chat', 'content': 'Đang tiến hành đối chiếu thông tin và liên hệ phỏng vấn bổ sung.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-15T11:00:00Z', 'note': 'Hồ sơ mới gửi.'},
                {'action': 'Tiếp nhận xử lý', 'by': 'Nguyễn Văn An', 'time': '2026-04-15T11:30:00Z', 'note': 'Chuyển sang Đang thẩm định.'}
            ],
            'answers': [NO, NO, YES, NO, NO],
            'analysis': {
                'result': 'CẦN HỖ TRỢ VỀ QUYỀN CHỦ ĐỘNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 78.9, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 3, 'level': 'Trung bình', 'has_flags': True, 'reasons': ['Có dấu hiệu bị yêu cầu cung cấp OTP hoặc SIM (Q3).']}
            }
        },
        {
            'id': 'a3b824c55f776ae61b5b92773f066006',
            'code': 'HS006',
            'status': 'submitted',
            'saved_at': '2026-04-18T16:30:00Z',
            'identity': {
                'name': 'PHẠM THU HÀ',
                'date_of_birth': '28/02/2002',
                'masked_id': '••••••••6194',
                'back_fields': {'Đặc điểm nhận dạng': 'Nốt ruồi 0.2cm đuôi lông mày trái', 'Ngày cấp': '10/08/2024'}
            },
            'images': {'front': front_img, 'back': back_img, 'selfie': selfie_img},
            'verification': {
                'ocr_status': 'complete',
                'pad_signal': True,
                'pad_score': 0.89,
                'similarity_percent': 84.5,
                'matched': True
            },
            'assigned_staff': 'Nguyễn Văn An',
            'messages': [
                {'id': 'm1', 'sender': 'Hệ thống', 'sender_type': 'system', 'time': '2026-04-18T16:30:00Z', 'type': 'system', 'content': 'Khách hàng nộp hồ sơ eKYC qua app di động.'}
            ],
            'history': [
                {'action': 'Nộp hồ sơ', 'by': 'Khách hàng', 'time': '2026-04-18T16:30:00Z', 'note': 'Hồ sơ chờ thẩm định.'}
            ],
            'answers': [NO, NO, NO, NO, NO],
            'analysis': {
                'result': 'HOÀN THÀNH LUỒNG MINH HỌA — CHỜ XÁC MINH BỔ SUNG',
                'checks': {'face_matched': True, 'face_similarity_percent': 84.5, 'passive_pad_signal': True, 'ocr_complete': True},
                'rules': {'score': 0, 'level': 'Thấp', 'has_flags': False, 'reasons': ['Không có câu trả lời nào ghi nhận nguy cơ bị dẫn dụ.']}
            }
        }
    ]
    
    for seed in seeds:
        target = folder / (seed['id'] + '.json')
        if not target.exists():
            target.write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding='utf-8')

def get_kpi_summary(directory=None):
    """Return KPI totals for metric cards."""
    seed_sample_profiles(directory)
    profiles = list_profiles(directory=directory)
    total = len(profiles)
    approved = sum(1 for p in profiles if p.get('status') == 'approved')
    needs_supp = sum(1 for p in profiles if p.get('status') == 'needs_supplement')
    rejected = sum(1 for p in profiles if p.get('status') == 'rejected')
    submitted = sum(1 for p in profiles if p.get('status') in ('submitted', 'under_review'))
    high_risk = sum(1 for p in profiles if (p.get('analysis') or {}).get('rules', {}).get('level') == 'Cao')
    return {
        'total': total,
        'approved': approved,
        'needs_supp': needs_supp,
        'rejected': rejected,
        'submitted': submitted,
        'high_risk': high_risk
    }

def render_metric_cards_html(directory=None):
    """Render 4 rounded KPI Metric Cards matching the SaaS dashboard screenshot with crisp SVG icons."""
    kpi = get_kpi_summary(directory)
    return f'''
    <div class="kc-metric-row" style="display:grid;grid-template-columns:repeat(auto-fit, minmax(220px, 1fr));gap:16px;margin-bottom:24px;">
        <!-- Card 1: Tổng hồ sơ -->
        <div class="kc-metric-card" style="background:#ffffff;border:1px solid #edf2f7;border-radius:14px;padding:18px 22px;display:flex;align-items:center;justify-content:space-between;box-shadow:0 1px 3px rgba(0,0,0,0.02);">
            <div>
                <div style="font-size:13px;color:#64748b;font-weight:600;letter-spacing:0.2px;">Tổng hồ sơ</div>
                <div style="font-size:32px;font-weight:800;color:#0f172a;line-height:1.1;margin-top:6px;">{kpi['total']}</div>
            </div>
            <div style="width:46px;height:46px;border-radius:12px;background:#eff6ff;color:#2563eb;display:flex;align-items:center;justify-content:center;">
                {SVG_FOLDER}
            </div>
        </div>

        <!-- Card 2: Đã phê duyệt -->
        <div class="kc-metric-card" style="background:#ffffff;border:1px solid #edf2f7;border-radius:14px;padding:18px 22px;display:flex;align-items:center;justify-content:space-between;box-shadow:0 1px 3px rgba(0,0,0,0.02);">
            <div>
                <div style="font-size:13px;color:#64748b;font-weight:600;letter-spacing:0.2px;">Đã phê duyệt</div>
                <div style="font-size:32px;font-weight:800;color:#059669;line-height:1.1;margin-top:6px;">{kpi['approved']}</div>
            </div>
            <div style="width:46px;height:46px;border-radius:12px;background:#ecfdf5;color:#059669;display:flex;align-items:center;justify-content:center;">
                {SVG_CHECK_SHIELD}
            </div>
        </div>

        <!-- Card 3: Yêu cầu bổ sung -->
        <div class="kc-metric-card" style="background:#ffffff;border:1px solid #edf2f7;border-radius:14px;padding:18px 22px;display:flex;align-items:center;justify-content:space-between;box-shadow:0 1px 3px rgba(0,0,0,0.02);">
            <div>
                <div style="font-size:13px;color:#64748b;font-weight:600;letter-spacing:0.2px;">Yêu cầu bổ sung</div>
                <div style="font-size:32px;font-weight:800;color:#ea580c;line-height:1.1;margin-top:6px;">{kpi['needs_supp']}</div>
            </div>
            <div style="width:46px;height:46px;border-radius:12px;background:#fff7ed;color:#ea580c;display:flex;align-items:center;justify-content:center;">
                {SVG_CLOCK_WARN}
            </div>
        </div>

        <!-- Card 4: Cảnh báo rủi ro cao -->
        <div class="kc-metric-card" style="background:#ffffff;border:1px solid #edf2f7;border-radius:14px;padding:18px 22px;display:flex;align-items:center;justify-content:space-between;box-shadow:0 1px 3px rgba(0,0,0,0.02);">
            <div>
                <div style="font-size:13px;color:#64748b;font-weight:600;letter-spacing:0.2px;">Cảnh báo rủi ro cao</div>
                <div style="font-size:32px;font-weight:800;color:#dc2626;line-height:1.1;margin-top:6px;">{kpi['high_risk']}</div>
            </div>
            <div style="width:46px;height:46px;border-radius:12px;background:#fef2f2;color:#dc2626;display:flex;align-items:center;justify-content:center;">
                {SVG_ALERT_TRIANGLE}
            </div>
        </div>
    </div>
    '''

def render_metric_card_html(directory=None):
    """Render metric cards (backward compatible alias)."""
    return render_metric_cards_html(directory)

def _iter_filtered_profiles(filter_status="Tất cả", filter_risk="Tất cả", search_text="", directory=None):
    """Yield normalized profile metadata tuples matching status, risk, and search filters."""
    seed_sample_profiles(directory)
    profiles = list_profiles(directory=directory)
    search_norm = (search_text or "").strip().lower()

    for idx, p in enumerate(profiles):
        pid = p.get('id', '')
        code = get_profile_code(p, idx)
        identity = p.get('identity') or {}
        name = identity.get('name') or 'Chưa rõ'
        masked_id = identity.get('masked_id') or '—'
        status = p.get('status', 'draft')
        status_info = STATUS_METADATA.get(status, {'label': status, 'color': '#1d4ed8', 'bg': '#eff6ff', 'border': '#bfdbfe'})

        analysis = p.get('analysis') or {}
        rules = analysis.get('rules') or {}
        risk_level = rules.get('level', 'Chưa đánh giá')
        risk_info = RISK_METADATA.get(risk_level, {'label': risk_level, 'color': '#166534', 'bg': '#dcfce7', 'border': '#86efac'})

        if filter_status != "Tất cả" and status_info['label'] != filter_status:
            continue
        if filter_risk != "Tất cả" and risk_level != filter_risk and risk_info['label'] != filter_risk:
            continue
        if search_norm and (
            search_norm not in name.lower()
            and search_norm not in pid.lower()
            and search_norm not in code.lower()
            and search_norm not in masked_id.lower()
        ):
            continue

        yield p, pid, code, name, masked_id, status_info, risk_level, risk_info

def get_profile_choices(directory=None, filter_status="Tất cả", filter_risk="Tất cả", search_text=""):
    """Return list of (display_label, record_id) tuples for dropdown selectors."""
    return [
        (f"{code} — {name} ({status_info['label']})", pid)
        for _, pid, code, name, _, status_info, _, _ in _iter_filtered_profiles(
            filter_status=filter_status, filter_risk=filter_risk, search_text=search_text, directory=directory
        )
    ]

def get_profiles_table(filter_status="Tất cả", filter_risk="Tất cả", search_text="", directory=None):
    """Filter profiles and return table rows and list of profile IDs."""
    rows = []
    ids = []

    for p, pid, code, name, masked_id, status_info, risk_level, _ in _iter_filtered_profiles(
        filter_status=filter_status, filter_risk=filter_risk, search_text=search_text, directory=directory
    ):
        checks = (p.get('analysis') or {}).get('checks') or {}
        face_score = checks.get('face_similarity_percent')
        face_str = f"{display_face_score(face_score):.1f}%" if face_score is not None else "—"
        staff = p.get('assigned_staff') or 'Nguyễn Văn An'
        saved_time = format_local_time(p.get('saved_at'))

        rows.append([
            code,
            name,
            masked_id,
            status_info['label'],
            risk_level,
            face_str,
            staff,
            saved_time
        ])
        ids.append(pid)

    return rows, ids

def render_screenshot_table_html(filter_status="Tất cả", filter_risk="Tất cả", search_text="", directory=None):
    """Render the exact HTML table from the SaaS dashboard screenshot with 10 columns and soft action buttons."""
    rows_html = []

    samples_dir = ROOT / 'samples'
    fb_selfie = samples_dir / 'selfie_mau.png'
    fb_front = samples_dir / 'front_ekyc_demo.png'

    for p, pid, code, name, masked_id, status_info, risk_level, risk_info in _iter_filtered_profiles(
        filter_status=filter_status, filter_risk=filter_risk, search_text=search_text, directory=directory
    ):
        analysis = p.get('analysis') or {}
        checks = analysis.get('checks') or {}
        face_score = checks.get('face_similarity_percent')
        pad_signal = checks.get('passive_pad_signal')

        staff = p.get('assigned_staff') or 'Nguyễn Văn An'
        if '-' in staff:
            staff_display = staff.split('-', 1)[1].strip()
        else:
            staff_display = staff

        ymd = format_date_ymd(p.get('saved_at'))
            
        # Image thumbnail (compact base64 data URI so it always renders cleanly)
        images = p.get('images', {})
        selfie_p = images.get('selfie', '')
        front_p = images.get('front', '')
        img_url = _resolve_img_src(selfie_p or front_p, ('selfie_mau.png', 'front_ekyc_demo.png'), max_dim=80)
                
        if img_url:
            thumb_html = f'''
            <div style="width:40px;height:40px;border-radius:8px;overflow:hidden;background:#f1f5f9;display:flex;align-items:center;justify-content:center;border:1px solid #e2e8f0;box-shadow:0 1px 2px rgba(0,0,0,0.04);flex-shrink:0;">
                <img src="{img_url}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="Avatar"/>
            </div>
            '''
        else:
            initials = "".join([part[0] for part in name.split() if part])[:2].upper() or "HS"
            thumb_html = f'''
            <div style="width:40px;height:40px;border-radius:8px;background:linear-gradient(135deg, #3b82f6, #1d4ed8);color:#ffffff;font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center;border:1px solid #2563eb;flex-shrink:0;">
                {initials}
            </div>
            '''
            
        if face_score is not None:
            f_val = display_face_score(face_score)
            f_color = "#15803d" if f_val >= 75.0 else "#dc2626"
            face_display = f'<span style="font-weight:700;color:{f_color};font-size:13px;">{f_val:.1f}%</span>'
        else:
            face_display = '<span style="color:#94a3b8;font-size:12px;">—</span>'
            
        if pad_signal is True:
            pad_display = '<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600;color:#15803d;background:#f0fdf4;border:1px solid #bbf7d0;">🟢 Hợp lệ</span>'
        elif pad_signal is False:
            pad_display = '<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11px;font-weight:600;color:#dc2626;background:#fef2f2;border:1px solid #fecaca;">🔴 Nghi vấn</span>'
        else:
            pad_display = '<span style="color:#94a3b8;font-size:12px;">—</span>'
            
        rows_html.append(f'''
        <tr class="kc-table-row">
            <td style="padding:11px 8px 11px 14px;width:48px;vertical-align:middle;border:none;border-bottom:1px solid #f1f5f9;">
                {thumb_html}
            </td>
            <td class="kc-code-col" style="font-weight:700;color:#0f172a;padding:11px 8px;font-size:13px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                {esc(code)}
            </td>
            <td style="color:#0f172a;font-weight:600;font-size:13px;padding:11px 8px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                {esc(name)}
            </td>
            <td style="color:#475569;font-family:monospace;font-size:12.5px;padding:11px 8px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                {esc(masked_id)}
            </td>
            <td style="padding:11px 8px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                <span style="display:inline-block;padding:3px 9px;border-radius:14px;font-size:11px;font-weight:700;white-space:nowrap;color:{risk_info['color']};background:{risk_info['bg']};border:1px solid {risk_info['border']};">
                    {esc(risk_info['label'])}
                </span>
            </td>
            <td style="padding:11px 8px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                <span style="display:inline-block;padding:3px 9px;border-radius:14px;font-size:11px;font-weight:600;white-space:nowrap;color:{status_info['color']};background:{status_info['bg']};border:1px solid {status_info['border']};">
                    {esc(status_info['label'])}
                </span>
            </td>
            <td class="kc-date-col" style="color:#64748b;font-size:12.5px;padding:11px 8px;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                {esc(ymd)}
            </td>
            <td style="padding:11px 14px 11px 8px;text-align:right;vertical-align:middle;white-space:nowrap;border:none;border-bottom:1px solid #f1f5f9;">
                <div class="kc-action-cell" style="display:flex;align-items:center;justify-content:flex-end;gap:5px;flex-wrap:nowrap;">
                    <button type="button" class="kc-soft-action-btn kc-btn-view" title="Xem chi tiết hồ sơ thẩm định" onclick="window.triggerEkycAction && window.triggerEkycAction('{esc(pid)}', 'view_detail')">
                        {SVG_EYE}
                    </button>
                    <button type="button" class="kc-soft-action-btn kc-btn-chat" title="Yêu cầu bổ sung & Chat" onclick="window.triggerEkycAction && window.triggerEkycAction('{esc(pid)}', 'chat')">
                        {SVG_CHAT}
                    </button>
                    <button type="button" class="kc-soft-action-btn kc-btn-approve" title="Phê duyệt nhanh eKYC" onclick="window.triggerEkycAction && window.triggerEkycAction('{esc(pid)}', 'approve')">
                        {SVG_APPROVE}
                    </button>
                    <button type="button" class="kc-soft-action-btn kc-btn-reject" title="Từ chối hồ sơ eKYC" onclick="window.triggerEkycAction && window.triggerEkycAction('{esc(pid)}', 'reject')">
                        {SVG_REJECT}
                    </button>
                </div>
            </td>
        </tr>
        ''')
        
    table_content = ''.join(rows_html) if rows_html else '''
    <tr>
        <td colspan="8" style="padding:40px;text-align:center;color:#94a3b8;font-size:14px;border:none;">
            Không tìm thấy hồ sơ nào phù hợp với điều kiện tìm kiếm.
        </td>
    </tr>
    '''
    
    return f'''
    <div class="kc-table-box" style="background:#ffffff;border:1px solid #edf2f7;border-radius:14px;overflow-x:auto;width:100%;box-shadow:0 1px 3px rgba(0,0,0,0.02);">
        <table class="kc-table" style="width:100%;border-collapse:collapse;border:none;">
            <thead>
                <tr style="border-bottom:1px solid #edf2f7;background:#ffffff;">
                    <th style="padding:13px 8px 13px 14px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;width:48px;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">ẢNH</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">MÃ HS</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">HỌ VÀ TÊN</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">SỐ CCCD</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">MỨC RỦI RO</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">TRẠNG THÁI</th>
                    <th style="padding:13px 8px;text-align:left;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">NGÀY NỘP</th>
                    <th style="padding:13px 14px 13px 8px;text-align:right;font-size:11px;font-weight:700;color:#8c9ba5;letter-spacing:0.4px;text-transform:uppercase;white-space:nowrap;border:none;border-bottom:1px solid #edf2f7;">THAO TÁC</th>
                </tr>
            </thead>
            <tbody>
                {table_content}
            </tbody>
        </table>
    </div>
    '''

def render_users_management_html():
    """Render the user management tab matching Supervisor & Staff roster."""
    cards = []
    for s in STAFF_ACCOUNTS:
        is_owner = (s['id'] == 'NV01')
        cards.append(f'''
        <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:20px;display:flex;align-items:center;justify-content:space-between;">
            <div style="display:flex;align-items:center;gap:16px;">
                <div style="font-size:30px;width:50px;height:50px;border-radius:50%;background:#eff6ff;display:flex;align-items:center;justify-content:center;">
                    {s['avatar']}
                </div>
                <div>
                    <div style="display:flex;align-items:center;gap:8px;">
                        <strong style="font-size:15px;color:#0f172a;">{esc(s['name'])}</strong>
                        <span style="font-size:11px;color:#64748b;">({s['id']})</span>
                        {f'<span class="kc-badge-owner">Trưởng bộ phận</span>' if is_owner else '<span style="background:#f1f5f9;color:#475569;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:600;">Cán bộ</span>'}
                    </div>
                    <div style="font-size:13px;color:#2563eb;font-weight:500;margin-top:2px;">{esc(s['role'])}</div>
                    <div style="font-size:12px;color:#64748b;margin-top:1px;">{esc(s['department'])}</div>
                </div>
            </div>
            <div>
                <span style="font-size:12px;padding:4px 10px;border-radius:12px;background:#f0fdf4;color:#16a34a;font-weight:600;">🟢 Đang hoạt động</span>
            </div>
        </div>
        ''')
    return f'''
    <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;padding:24px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;border-bottom:1px solid #f1f5f9;padding-bottom:14px;">
            <div>
                <h2 style="margin:0;font-size:20px;color:#0f172a;">👤 Quản lý người dùng & Phân quyền cán bộ</h2>
                <div style="font-size:12px;color:#64748b;margin-top:3px;">Danh sách cán bộ thẩm định, chuyên viên kiểm soát rủi ro và Giám sát trưởng</div>
            </div>
            <div style="padding:6px 14px;background:#eff6ff;border:1px solid #bfdbfe;border-radius:20px;font-size:12px;color:#1d4ed8;font-weight:700;">
                🛡️ Vai trò: Trưởng bộ phận Thẩm định eKYC
            </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:14px;">
            {''.join(cards)}
        </div>
    </div>
    '''

def render_profile_detail_html(record_id, directory=None):
    """Render comprehensive staff view for a profile."""
    if not record_id:
        return '<div class="staff-empty-box">Vui lòng chọn một hồ sơ từ danh sách phía trên để xem chi tiết.</div>'
    
    try:
        p = load_profile(record_id, directory)
    except Exception as exc:
        return f'<div class="staff-error-box">Không thể đọc hồ sơ: {esc(exc)}</div>'
    
    identity = p.get('identity', {})
    name = esc(identity.get('name') or 'Chưa xác định')
    dob = esc(identity.get('date_of_birth') or '—')
    masked_id = esc(identity.get('masked_id') or '—')
    back_fields = identity.get('back_fields', {})
    id_marks = esc(back_fields.get('Đặc điểm nhận dạng') or 'Không có')
    issue_date = esc(back_fields.get('Ngày cấp') or '—')
    
    status = p.get('status', 'draft')
    s_meta = STATUS_METADATA.get(status, {'label': status, 'color': '#333', 'bg': '#eee', 'border': '#ccc'})
    
    analysis = p.get('analysis', {})
    rules = analysis.get('rules', {})
    risk_level = rules.get('level', 'Chưa đánh giá')
    r_meta = RISK_METADATA.get(risk_level, {'label': risk_level, 'color': '#333', 'bg': '#eee', 'border': '#ccc'})
    risk_score = rules.get('score', 0)
    risk_reasons = rules.get('reasons', [])
    
    checks = analysis.get('checks', {})
    face_sim = checks.get('face_similarity_percent')
    face_display = f"{display_face_score(face_sim):.2f}%" if face_sim is not None else "Chưa có"
    face_passed = checks.get('face_matched', False)
    pad_signal = checks.get('passive_pad_signal')
    pad_str = 'Thuận lợi (Không phát hiện dấu hiệu giả)' if pad_signal is True else ('Có dấu hiệu nghi vấn' if pad_signal is False else 'Chưa kiểm tra')
    
    staff = esc(p.get('assigned_staff') or 'Nguyễn Văn An')
    saved_time = format_local_time(p.get('saved_at'))
    
    # Images
    images = p.get('images', {})
    front_path = images.get('front', '')
    back_path = images.get('back', '')
    selfie_path = images.get('selfie', '')
    
    front_url = _resolve_img_src(front_path, ('front_ekyc_demo.png',), max_dim=520)
    back_url = _resolve_img_src(back_path, ('back_ekyc_demo.png',), max_dim=520)
    selfie_url = _resolve_img_src(selfie_path, ('selfie_mau.png',), max_dim=520)
    
    # Questions
    answers = p.get('answers', [None]*5)
    questions_html = []
    for idx, (qid, text, weight) in enumerate(QUESTION_LABELS):
        ans = answers[idx] if idx < len(answers) else None
        ans_str = 'CÓ' if ans == YES else ('KHÔNG' if ans == NO else 'Chưa trả lời')
        is_bad = (ans == YES)
        color = '#dc2626' if is_bad else '#16a34a'
        bg = '#fef2f2' if is_bad else '#f0fdf4'
        badge = f'<span style="background:{bg};color:{color};padding:3px 8px;border-radius:6px;font-weight:700;font-size:12px;">{ans_str} (+{weight if is_bad else 0}đ)</span>'
        questions_html.append(f'''
        <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 14px;border-bottom:1px solid #f1f5f9;">
            <div style="font-size:13px;color:#334155;"><b>{qid}:</b> {esc(text)}</div>
            <div>{badge}</div>
        </div>
        ''')
    
    # History timeline
    history = p.get('history', [])
    timeline_html = []
    for h in reversed(history[-6:]):
        t_time = format_local_time(h.get('time'))
        t_act = esc(h.get('action'))
        t_by = esc(h.get('by'))
        t_note = esc(h.get('note'))
        timeline_html.append(f'''
        <div style="display:flex;gap:12px;margin-bottom:10px;font-size:12px;">
            <div style="color:#64748b;min-width:110px;">{t_time}</div>
            <div>
                <strong style="color:#1e293b;">{t_act}</strong> <span style="color:#64748b;">({t_by})</span>
                {f'<div style="color:#475569;margin-top:2px;">{t_note}</div>' if t_note else ''}
            </div>
        </div>
        ''')

    code_display = p.get('code') or record_id[:8].upper()

    html_out = f'''
    <div class="staff-profile-card">
        <!-- Header Banner -->
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding:18px 22px;background:#f8fafc;border-bottom:2px solid #e2e8f0;border-radius:12px 12px 0 0;">
            <div>
                <div style="font-size:11px;color:#64748b;letter-spacing:1px;text-transform:uppercase;">MÃ HỒ SƠ: {esc(code_display)}</div>
                <h2 style="margin:4px 0 0;font-size:22px;color:#0f172a;display:flex;align-items:center;gap:10px;">
                    {name}
                    <span style="font-size:12px;font-weight:600;padding:4px 10px;border-radius:20px;color:{s_meta['color']};background:{s_meta['bg']};border:1px solid {s_meta['border']};">{s_meta['label']}</span>
                    <span style="font-size:12px;font-weight:700;padding:4px 10px;border-radius:20px;color:{r_meta['color']};background:{r_meta['bg']};border:1px solid {r_meta['border']};">{r_meta['label']} (Điểm: {risk_score})</span>
                </h2>
            </div>
            <div style="text-align:right;">
                <div style="font-size:12px;color:#64748b;">Cán bộ phụ trách: <b style="color:#1e293b;">{staff}</b></div>
                <div style="font-size:12px;color:#64748b;margin-top:3px;">Thời gian nộp: <span style="color:#1e293b;">{saved_time}</span></div>
            </div>
        </div>

        <div style="padding:22px;">
            <!-- 3 Columns Images -->
            <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(260px, 1fr));gap:18px;margin-bottom:24px;">
                <!-- Front -->
                <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
                    <div style="font-weight:600;font-size:13px;color:#1e293b;margin-bottom:8px;">1. CCCD Mặt Trước</div>
                    <div style="height:170px;background:#e2e8f0;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center;">
                        {f'<img src="{front_url}" style="width:100%;height:100%;object-fit:cover;" alt="Mặt trước"/>' if front_url else '<span style="color:#94a3b8;">Chưa có ảnh</span>'}
                    </div>
                    <div style="margin-top:10px;font-size:12px;color:#475569;text-align:left;">
                        <div><b>Số CCCD:</b> {masked_id}</div>
                        <div><b>Họ tên:</b> {name}</div>
                        <div><b>Ngày sinh:</b> {dob}</div>
                    </div>
                </div>

                <!-- Back -->
                <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
                    <div style="font-weight:600;font-size:13px;color:#1e293b;margin-bottom:8px;">2. CCCD Mặt Sau</div>
                    <div style="height:170px;background:#e2e8f0;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center;">
                        {f'<img src="{back_url}" style="width:100%;height:100%;object-fit:cover;" alt="Mặt sau"/>' if back_url else '<span style="color:#94a3b8;">Chưa có ảnh</span>'}
                    </div>
                    <div style="margin-top:10px;font-size:12px;color:#475569;text-align:left;">
                        <div><b>Ngày cấp:</b> {issue_date}</div>
                        <div><b>Đặc điểm nhận dạng:</b> {id_marks}</div>
                    </div>
                </div>

                <!-- Selfie & Matching -->
                <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px;text-align:center;">
                    <div style="font-weight:600;font-size:13px;color:#1e293b;margin-bottom:8px;">3. Chân dung Webcam & Đối chiếu</div>
                    <div style="height:170px;background:#e2e8f0;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center;">
                        {f'<img src="{selfie_url}" style="width:100%;height:100%;object-fit:cover;" alt="Chân dung"/>' if selfie_url else '<span style="color:#94a3b8;">Chưa có ảnh</span>'}
                    </div>
                    <div style="margin-top:10px;font-size:12px;text-align:left;">
                        <div><b>Điểm tương đồng:</b> <span style="font-weight:700;color:{'#15803d' if face_passed else '#dc2626'};">{face_display}</span> ({'Đạt chuẩn' if face_passed else 'Chưa đạt'})</div>
                        <div><b>Chống giả mạo (PAD):</b> <span style="color:#334155;">{pad_str}</span></div>
                    </div>
                </div>
            </div>

            <!-- Two Columns: Risk Questions vs Audit Trail -->
            <div style="display:grid;grid-template-columns:3fr 2fr;gap:20px;">
                <!-- Risk Evaluation -->
                <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;">
                    <h3 style="margin:0 0 12px;font-size:15px;color:#0f172a;display:flex;align-items:center;gap:8px;">
                        🛡️ Đánh giá nguy cơ dẫn dụ (Bộ câu hỏi Q1 - Q5)
                    </h3>
                    <div style="border:1px solid #f1f5f9;border-radius:8px;overflow:hidden;">
                        {''.join(questions_html)}
                    </div>
                    {f'<div style="margin-top:12px;padding:10px 14px;background:#fef2f2;border-left:4px solid #ef4444;border-radius:4px;font-size:12px;color:#991b1b;"><b>Lý do cảnh báo:</b> {" ".join(risk_reasons)}</div>' if risk_reasons and risk_score > 0 else ''}
                </div>

                <!-- Audit Timeline -->
                <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;">
                    <h3 style="margin:0 0 12px;font-size:15px;color:#0f172a;display:flex;align-items:center;gap:8px;">
                        🕒 Lịch sử xử lý & Audit Trail
                    </h3>
                    <div style="max-height:220px;overflow-y:auto;padding-right:6px;">
                        {''.join(timeline_html) if timeline_html else '<div style="color:#94a3b8;font-size:12px;">Chưa có nhật ký ghi nhận.</div>'}
                    </div>
                </div>
            </div>
        </div>
    </div>
    '''
    return html_out

def render_chat_html(record_id, directory=None):
    """Render conversation log and interaction panel."""
    if not record_id:
        return '<div class="staff-empty-box">Vui lòng chọn một hồ sơ để xem hội thoại trao đổi.</div>'
    
    try:
        p = load_profile(record_id, directory)
    except Exception as exc:
        return f'<div class="staff-error-box">Không thể tải tin nhắn: {esc(exc)}</div>'
    
    messages = p.get('messages', [])
    identity = p.get('identity', {})
    cust_name = esc(identity.get('name') or 'Khách hàng')
    status = p.get('status', 'draft')
    status_label = STATUS_METADATA.get(status, {}).get('label', status)
    code_display = p.get('code') or record_id[:8].upper()
    
    bubbles = []
    for m in messages:
        sender = esc(m.get('sender', ''))
        sender_type = m.get('sender_type', 'staff')
        m_type = m.get('type', 'chat')
        content = esc(m.get('content', ''))
        time_str = format_local_time(m.get('time'))
        
        if sender_type == 'system':
            bubbles.append(f'''
            <div style="text-align:center;margin:12px 0;">
                <span style="display:inline-block;background:#f1f5f9;color:#64748b;padding:4px 12px;border-radius:14px;font-size:11px;">
                    ℹ️ {content} — <small>{time_str}</small>
                </span>
            </div>
            ''')
        elif sender_type == 'customer':
            bubbles.append(f'''
            <div style="display:flex;justify-content:flex-start;margin-bottom:14px;">
                <div style="max-width:75%;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:12px 12px 12px 2px;padding:12px 16px;box-shadow:0 1px 2px rgba(0,0,0,0.04);">
                    <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:4px;">
                        <strong style="color:#15803d;font-size:12px;">👤 {sender}</strong>
                        <span style="font-size:10px;color:#64748b;">{time_str}</span>
                    </div>
                    <div style="font-size:13px;color:#1e293b;line-height:1.5;">{content}</div>
                </div>
            </div>
            ''')
        else: # staff
            is_supplement = (m_type == 'supplement_request')
            is_decision = (m_type == 'decision')
            is_internal = (m_type == 'internal_note')
            
            bg = '#fff7ed' if is_supplement else ('#f8fafc' if is_internal else '#eff6ff')
            border = '#fed7aa' if is_supplement else ('#e2e8f0' if is_internal else '#bfdbfe')
            tag = '⚠️ YÊU CẦU BỔ SUNG' if is_supplement else ('📋 QUYẾT ĐỊNH' if is_decision else ('🔒 GHI CHÚ NỘI BỘ' if is_internal else '💬 PHẢN HỒI'))
            tag_color = '#c2410c' if is_supplement else ('#1d4ed8' if is_decision else '#475569')
            
            bubbles.append(f'''
            <div style="display:flex;justify-content:flex-end;margin-bottom:14px;">
                <div style="max-width:75%;background:{bg};border:1px solid {border};border-radius:12px 12px 2px 12px;padding:12px 16px;box-shadow:0 1px 2px rgba(0,0,0,0.04);">
                    <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:4px;">
                        <span style="font-size:10px;font-weight:700;color:{tag_color};background:rgba(255,255,255,0.7);padding:2px 6px;border-radius:4px;">{tag}</span>
                        <div style="text-align:right;">
                            <strong style="color:#1e293b;font-size:12px;">{sender}</strong>
                            <span style="font-size:10px;color:#64748b;margin-left:6px;">{time_str}</span>
                        </div>
                    </div>
                    <div style="font-size:13px;color:#0f172a;line-height:1.5;white-space:pre-line;">{content}</div>
                </div>
            </div>
            ''')

    chat_stream = ''.join(bubbles) if bubbles else '<div style="text-align:center;color:#94a3b8;padding:24px;">Chưa có trao đổi nào trong hồ sơ này.</div>'
    
    return f'''
    <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
        <div style="padding:14px 18px;background:#f8fafc;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;">
            <div>
                <strong style="color:#0f172a;font-size:15px;">Hội thoại hồ sơ: {cust_name}</strong>
                <span style="font-size:12px;color:#64748b;margin-left:8px;">(Mã: {esc(code_display)})</span>
            </div>
            <div>
                <span style="font-size:12px;padding:4px 10px;border-radius:14px;background:#e2e8f0;color:#334155;">Trạng thái: <b>{status_label}</b></span>
            </div>
        </div>
        <div style="padding:18px;min-height:280px;max-height:420px;overflow-y:auto;background:#fafafa;">
            {chat_stream}
        </div>
    </div>
    '''

def add_chat_message(record_id, staff_id, message_text, msg_type="chat", directory=None):
    if not record_id or not message_text.strip():
        return "Vui lòng nhập nội dung tin nhắn."
    record = load_profile(record_id, directory)
    staff = get_staff_by_id(staff_id)
    
    now = datetime.now(timezone.utc).isoformat()
    new_msg = {
        'id': uuid.uuid4().hex[:8],
        'sender': staff['name'],
        'sender_type': 'staff',
        'time': now,
        'type': msg_type,
        'content': message_text.strip()
    }
    
    messages = record.get('messages', [])
    messages.append(new_msg)
    record['messages'] = messages
    
    history = record.get('history', [])
    history.append({
        'action': 'Gửi tin nhắn' if msg_type == 'chat' else ('Yêu cầu bổ sung' if msg_type == 'supplement_request' else 'Ghi chú nội bộ'),
        'by': staff['name'],
        'time': now,
        'note': message_text.strip()[:80] + ('...' if len(message_text.strip()) > 80 else '')
    })
    record['history'] = history
    
    save_updated_record(record, directory)
    return "Đã gửi tin nhắn thành công."

def request_supplement_action(record_id, staff_id, category, details, directory=None):
    if not record_id:
        return "Vui lòng chọn hồ sơ cần yêu cầu bổ sung."
    record = load_profile(record_id, directory)
    staff = get_staff_by_id(staff_id)
    
    content = f"⚠️ YÊU CẦU BỔ SUNG THÔNG TIN / GIẤY TỜ\n- Danh mục: {category}\n- Nội dung yêu cầu: {details.strip()}"
    now = datetime.now(timezone.utc).isoformat()
    
    record['status'] = 'needs_supplement'
    messages = record.get('messages', [])
    messages.append({
        'id': uuid.uuid4().hex[:8],
        'sender': staff['name'],
        'sender_type': 'staff',
        'time': now,
        'type': 'supplement_request',
        'content': content
    })
    record['messages'] = messages
    
    history = record.get('history', [])
    history.append({
        'action': 'Yêu cầu bổ sung hồ sơ',
        'by': staff['name'],
        'time': now,
        'note': f"Danh mục: {category}"
    })
    record['history'] = history
    
    save_updated_record(record, directory)
    return f"Đã chuyển hồ sơ sang trạng thái 'Yêu cầu bổ sung' và gửi thông báo."

def customer_reply_action(record_id, reply_text, directory=None):
    if not record_id or not reply_text.strip():
        return "Vui lòng nhập nội dung phản hồi."
    record = load_profile(record_id, directory)
    identity = record.get('identity', {})
    cust_name = identity.get('name') or 'Khách hàng'
    
    now = datetime.now(timezone.utc).isoformat()
    messages = record.get('messages', [])
    messages.append({
        'id': uuid.uuid4().hex[:8],
        'sender': f"Khách hàng ({cust_name})",
        'sender_type': 'customer',
        'time': now,
        'type': 'chat',
        'content': reply_text.strip()
    })
    record['messages'] = messages
    
    history = record.get('history', [])
    history.append({
        'action': 'Khách hàng phản hồi',
        'by': f"Khách hàng ({cust_name})",
        'time': now,
        'note': reply_text.strip()[:60]
    })
    record['history'] = history
    
    save_updated_record(record, directory)
    return "Đã ghi nhận phản hồi từ khách hàng."

def change_status_action(record_id, new_status, staff_id, note="", directory=None):
    if not record_id:
        return "Vui lòng chọn hồ sơ cần cập nhật."
    record = load_profile(record_id, directory)
    staff = get_staff_by_id(staff_id)
    
    record['status'] = new_status
    now = datetime.now(timezone.utc).isoformat()
    status_label = STATUS_METADATA.get(new_status, {}).get('label', new_status)
    
    messages = record.get('messages', [])
    action_text = f"Quyết định thẩm định: {status_label.upper()}."
    if note:
        action_text += f"\nGhi chú: {note.strip()}"
    messages.append({
        'id': uuid.uuid4().hex[:8],
        'sender': staff['name'],
        'sender_type': 'staff',
        'time': now,
        'type': 'decision',
        'content': action_text
    })
    record['messages'] = messages
    
    history = record.get('history', [])
    history.append({
        'action': f'Đổi trạng thái -> {status_label}',
        'by': staff['name'],
        'time': now,
        'note': note.strip() or f'Chuyển sang {status_label}'
    })
    record['history'] = history
    
    save_updated_record(record, directory)
    return f"Đã chuyển hồ sơ sang trạng thái: {status_label}."

def assign_staff_action(record_id, target_staff_id, current_staff_id, directory=None):
    if not record_id:
        return "Vui lòng chọn hồ sơ."
    record = load_profile(record_id, directory)
    target_staff = get_staff_by_id(target_staff_id)
    cur_staff = get_staff_by_id(current_staff_id)
    
    new_assign = f"{target_staff['id']} - {target_staff['name']}"
    record['assigned_staff'] = new_assign
    now = datetime.now(timezone.utc).isoformat()
    
    history = record.get('history', [])
    history.append({
        'action': 'Phân công cán bộ xử lý',
        'by': f"{cur_staff['id']} - {cur_staff['name']}",
        'time': now,
        'note': f"Gán hồ sơ cho {new_assign}"
    })
    record['history'] = history
    
    save_updated_record(record, directory)
    return f"Đã phân công hồ sơ cho: {new_assign}."

def render_reports_dashboard_html(directory=None):
    """Generate comprehensive KPI, Risk Breakdown and Staff Performance report."""
    seed_sample_profiles(directory)
    profiles = list_profiles(directory=directory)
    
    total = len(profiles)
    approved = sum(1 for p in profiles if p.get('status') == 'approved')
    rejected = sum(1 for p in profiles if p.get('status') == 'rejected')
    needs_supp = sum(1 for p in profiles if p.get('status') == 'needs_supplement')
    submitted = sum(1 for p in profiles if p.get('status') in ('submitted', 'under_review'))
    drafts = sum(1 for p in profiles if p.get('status') == 'draft')
    
    # Risk counts
    high_risk = 0
    med_risk = 0
    low_risk = 0
    
    q_counts = [0, 0, 0, 0, 0]
    face_sim_list = []
    staff_stats = {}
    for s in STAFF_ACCOUNTS:
        staff_stats[s['name']] = {'total': 0, 'approved': 0, 'needs_supp': 0, 'rejected': 0}
        
    for p in profiles:
        analysis = p.get('analysis', {})
        rules = analysis.get('rules', {})
        level = rules.get('level', 'Thấp')
        if level == 'Cao':
            high_risk += 1
        elif level == 'Trung bình':
            med_risk += 1
        else:
            low_risk += 1
            
        answers = p.get('answers', [])
        for idx in range(min(5, len(answers))):
            if answers[idx] == YES:
                q_counts[idx] += 1
                
        checks = analysis.get('checks', {})
        sim = checks.get('face_similarity_percent')
        if sim is not None and isinstance(sim, (int, float)):
            face_sim_list.append(display_face_score(sim))
            
        assigned = p.get('assigned_staff') or 'Nguyễn Văn An'
        if '-' in assigned:
            assigned = assigned.split('-', 1)[1].strip()
        if assigned not in staff_stats:
            staff_stats[assigned] = {'total': 0, 'approved': 0, 'needs_supp': 0, 'rejected': 0}
        staff_stats[assigned]['total'] += 1
        st = p.get('status')
        if st == 'approved':
            staff_stats[assigned]['approved'] += 1
        elif st == 'needs_supplement':
            staff_stats[assigned]['needs_supp'] += 1
        elif st == 'rejected':
            staff_stats[assigned]['rejected'] += 1

    avg_face_sim = sum(face_sim_list) / len(face_sim_list) if face_sim_list else 0.0
    approved_rate = (approved / total * 100) if total else 0.0
    high_risk_rate = (high_risk / total * 100) if total else 0.0
    
    # Bars for questions
    q_bars_html = []
    for idx, (qid, text, _) in enumerate(QUESTION_LABELS):
        count = q_counts[idx]
        pct = (count / total * 100) if total else 0.0
        bar_color = '#ef4444' if idx in (0, 2) else '#f59e0b'
        q_bars_html.append(f'''
        <div style="margin-bottom:12px;">
            <div style="display:flex;justify-content:space-between;font-size:12px;color:#334155;margin-bottom:4px;">
                <span><b>{qid}:</b> {esc(text)}</span>
                <strong>{count} hồ sơ ({pct:.1f}%)</strong>
            </div>
            <div style="height:8px;background:#e2e8f0;border-radius:4px;overflow:hidden;">
                <div style="width:{min(100, pct)}%;height:100%;background:{bar_color};border-radius:4px;"></div>
            </div>
        </div>
        ''')
        
    # Staff performance rows
    staff_rows_html = []
    for s_name, data in staff_stats.items():
        staff_rows_html.append(f'''
        <tr style="border-bottom:1px solid #e2e8f0;font-size:13px;text-align:center;">
            <td style="padding:10px 12px;text-align:left;font-weight:600;color:#1e293b;">{esc(s_name)}</td>
            <td style="padding:10px 12px;color:#334155;">{data['total']}</td>
            <td style="padding:10px 12px;color:#15803d;font-weight:600;">{data['approved']}</td>
            <td style="padding:10px 12px;color:#c2410c;">{data['needs_supp']}</td>
            <td style="padding:10px 12px;color:#b91c1c;">{data['rejected']}</td>
        </tr>
        ''')

    return f'''
    <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:24px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;border-bottom:2px solid #f1f5f9;padding-bottom:14px;">
            <div>
                <h2 style="margin:0;font-size:20px;color:#0f172a;">📊 BÁO CÁO THỐNG KÊ & PHÂN TÍCH RỦI RO ĐỊNH DANH (eKYC)</h2>
                <div style="font-size:12px;color:#64748b;margin-top:4px;">Thời gian tạo báo cáo: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</div>
            </div>
            <div style="text-align:right;">
                <span style="display:inline-block;padding:6px 14px;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;border-radius:20px;font-size:12px;font-weight:700;">
                    TỔNG HỒ SƠ: {total}
                </span>
            </div>
        </div>

        <!-- Metric Cards (5 balanced columns on 1 horizontal row) -->
        <div class="kc-report-kpi-grid" style="display:grid;grid-template-columns:repeat(5, minmax(0, 1fr));gap:14px;margin-bottom:24px;">
            <div style="padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <div style="font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;">ĐÃ PHÊ DUYỆT</div>
                <div style="font-size:26px;font-weight:800;color:#16a34a;margin:6px 0 2px;">{approved}</div>
                <div style="font-size:11px;color:#64748b;">Tỷ lệ: <b>{approved_rate:.1f}%</b></div>
            </div>
            <div style="padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <div style="font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;">YÊU CẦU BỔ SUNG</div>
                <div style="font-size:26px;font-weight:800;color:#ea580c;margin:6px 0 2px;">{needs_supp}</div>
                <div style="font-size:11px;color:#64748b;">Chờ khách gửi lại ảnh/giấy tờ</div>
            </div>
            <div style="padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <div style="font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;">TỪ CHỐI eKYC</div>
                <div style="font-size:26px;font-weight:800;color:#dc2626;margin:6px 0 2px;">{rejected}</div>
                <div style="font-size:11px;color:#64748b;">Do rủi ro dẫn dụ hoặc giả mạo</div>
            </div>
            <div style="padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <div style="font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;">CẢNH BÁO RỦI RO CAO</div>
                <div style="font-size:26px;font-weight:800;color:#991b1b;margin:6px 0 2px;">{high_risk}</div>
                <div style="font-size:11px;color:#991b1b;font-weight:600;">{high_risk_rate:.1f}% tổng hồ sơ</div>
            </div>
            <div style="padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
                <div style="font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;">ĐIỂM KHỚP MẶT TB</div>
                <div style="font-size:26px;font-weight:800;color:#2563eb;margin:6px 0 2px;">{avg_face_sim:.1f}%</div>
                <div style="font-size:11px;color:#64748b;">Ngưỡng đạt: >{DISPLAY_MATCH_THRESHOLD:.0f}%</div>
            </div>
        </div>

        <!-- 2 Grid Sections -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:20px;">
            <!-- Risk Questionnaire Breakdown -->
            <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:18px;">
                <h3 style="margin:0 0 14px;font-size:15px;color:#0f172a;display:flex;align-items:center;gap:8px;">
                    ⚠️ Thống kê tiêu chí bị dẫn dụ (Q1 - Q5)
                </h3>
                {''.join(q_bars_html)}
                <div style="margin-top:14px;padding:10px;background:#fffbeb;border-radius:6px;font-size:12px;color:#92400e;">
                    💡 <b>Quy tắc rủi ro:</b> Trả lời Có cho Q1 (Giao tài khoản) hoặc Q3 (Cung cấp OTP) lập tức phân loại Rủi ro Cao, cần thẩm định viên kiểm soát trực tiếp.
                </div>
            </div>

            <!-- Staff Workload Table -->
            <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:18px;">
                <h3 style="margin:0 0 14px;font-size:15px;color:#0f172a;display:flex;align-items:center;gap:8px;">
                    👥 Hiệu suất thẩm định theo Cán bộ
                </h3>
                <table style="width:100%;border-collapse:collapse;">
                    <thead>
                        <tr style="background:#f1f5f9;font-size:12px;color:#475569;text-align:center;">
                            <th style="padding:8px 10px;text-align:left;">Thẩm định viên</th>
                            <th style="padding:8px 10px;">Tiếp nhận</th>
                            <th style="padding:8px 10px;">Đã duyệt</th>
                            <th style="padding:8px 10px;">Yêu cầu BS</th>
                            <th style="padding:8px 10px;">Từ chối</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(staff_rows_html)}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    '''

def export_profiles_csv(directory=None):
    """Export profiles to a CSV file for download."""
    import csv, tempfile
    profiles = list_profiles(directory=directory)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.csv', mode='w', encoding='utf-8-sig')
    writer = csv.writer(tmp)
    writer.writerow(['Mã phiếu', 'Mã hồ sơ', 'Họ và tên', 'Ngày sinh', 'Số CCCD', 'Trạng thái', 'Mức rủi ro', 'Điểm rủi ro', 'Điểm khớp mặt (%)', 'Cán bộ phụ trách', 'Thời gian nộp'])
    for idx, p in enumerate(profiles):
        code = get_profile_code(p, idx)
        identity = p.get('identity', {})
        analysis = p.get('analysis', {})
        rules = analysis.get('rules', {})
        checks = analysis.get('checks', {})
        sim = checks.get('face_similarity_percent')
        sim_str = f"{display_face_score(sim):.2f}%" if sim is not None else ""
        status_label = STATUS_METADATA.get(p.get('status'), {}).get('label', p.get('status'))
        writer.writerow([
            code,
            p.get('id', ''),
            identity.get('name', ''),
            identity.get('date_of_birth', ''),
            identity.get('masked_id', ''),
            status_label,
            rules.get('level', ''),
            rules.get('score', 0),
            sim_str,
            p.get('assigned_staff', 'Nguyễn Văn An'),
            format_local_time(p.get('saved_at'))
        ])
    tmp.close()
    return tmp.name
