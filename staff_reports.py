"""Staff reports over the same authorized SQLite queue as the main portal.

Adapted from Vanh's dashboard/report concept; no separate archive or sample seeding.
"""
import csv
import io
from datetime import datetime, timezone, timedelta
from case_store import CaseError, STATUSES
from core import fold


def rows_for(store, user, query='', status='', risk=''):
    if user['role'] != 'staff':
        raise CaseError('Chỉ nhân viên được xem báo cáo hồ sơ.', 403)
    if status and status not in STATUSES:
        raise CaseError('Trạng thái lọc không hợp lệ.')
    if risk and risk not in ('Cao', 'Trung bình', 'Thấp', 'Chưa đánh giá'):
        raise CaseError('Mức cảnh báo không hợp lệ.')
    query=fold(query.strip()).lower()
    return [r for r in store.list_profiles(user)
            if (not status or r['status']==status)
            and (not risk or (r['risk_level'] or 'Chưa đánh giá')==risk)
            and (not query or query in fold('CV-'+r['id']+' '+r.get('customer_name','')).lower())]


def statistics(store, user):
    rows=rows_for(store,user)
    by_status={key:0 for key in STATUSES}
    by_risk={key:0 for key in ('Cao','Trung bình','Thấp','Chưa đánh giá')}
    for row in rows:
        by_status[row['status']]+=1
        level=row['risk_level'] if row['risk_level'] in by_risk else 'Chưa đánh giá'
        by_risk[level]+=1
    return {'total':len(rows), 'assigned_to_me':sum(r['assigned_id']==user['id'] for r in rows),
            'unassigned_queue':sum(r['assigned_id'] is None for r in rows),
            'by_status':by_status,'by_risk':by_risk,'statuses':STATUSES}


def csv_report(store,user,query='',status='',risk=''):
    rows=rows_for(store,user,query,status,risk)
    output=io.StringIO(newline='')
    writer=csv.writer(output)
    writer.writerow(['Mã hồ sơ','Khách hàng','Trạng thái','Mức cảnh báo','Phân công','Phiên bản','Cập nhật (UTC+07:00)'])
    def safe_cell(value):
        value=str(value)
        # CSV quoting alone does not neutralize spreadsheet formulas.
        return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value
    for row in rows:
        writer.writerow([safe_cell(v) for v in [
            'CV-'+row['id'].upper(),row.get('customer_name',''),STATUSES[row['status']],
            row['risk_level'] or 'Chưa đánh giá',
            'Được giao cho tôi' if row['assigned_id']==user['id'] else 'Chưa tiếp nhận',row['version'],
            datetime.fromtimestamp(row['updated'],timezone(timedelta(hours=7))).strftime('%d/%m/%Y %H:%M:%S')]])
    return '\ufeff'+output.getvalue()
