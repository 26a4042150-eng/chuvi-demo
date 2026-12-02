"""Integration checks for the selected Vanh features on the real main API/SQLite."""
import csv
import io
import json
import unittest
import test_portal as fixtures


class TestStaffReports(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.TestPortal();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def test_reports_share_queue_scope_and_protect_customer_identity(self):
        f=self.f
        hidden=f.new()
        own=f.submitted();other=f.submitted();queued=f.submitted()
        f.cmd(f.staff,own,'receive');f.cmd(f.staff2,other,'receive')
        stats=f.staff.get('/api/staff/stats').json()
        self.assertEqual((stats['total'],stats['assigned_to_me'],stats['unassigned_queue']),(2,1,1))
        self.assertEqual(stats['by_status']['in_review'],1)
        rows=f.staff.get('/api/profiles').json()['profiles']
        self.assertEqual({r['id'] for r in rows},{own,queued})
        self.assertEqual(next(r for r in rows if r['id']==queued)['customer_name'],'')
        self.assertEqual(next(r for r in rows if r['id']==own)['customer_name'],fixtures.FIELDS['Họ và tên'])
        for url in ['/api/staff/stats','/api/staff/report.csv']:
            self.assertEqual(f.a.get(url).status_code,403)
        report=f.staff.get('/api/staff/report.csv')
        self.assertIn('no-store',report.headers['cache-control'])
        self.assertNotIn(other.upper(),report.text);self.assertNotIn(hidden.upper(),report.text)
        records=list(csv.reader(io.StringIO(report.content.decode('utf-8-sig'))))
        self.assertEqual(len(records),3)
        self.assertIn('UTC+07:00',records[0][-1])
        filtered=f.staff.get('/api/staff/report.csv',params={'q':'nguoi mau','status':'in_review','risk':'Thấp'})
        self.assertIn(own.upper(),filtered.text);self.assertNotIn(queued.upper(),filtered.text)
        self.assertEqual(f.staff.get('/api/staff/report.csv?status=bogus').status_code,400)

    def test_csv_neutralizes_untrusted_name_and_preserves_vietnamese(self):
        f=self.f;pid=f.submitted();f.cmd(f.staff,pid,'receive')
        with f.store.connection() as c:
            row=c.execute('SELECT snapshot FROM versions WHERE profile_id=?',(pid,)).fetchone()
            snapshot=json.loads(row['snapshot']);snapshot['identity']['name']=' =1+1, Nguyễn Văn Mẫu'
            c.execute('UPDATE versions SET snapshot=? WHERE profile_id=?',(json.dumps(snapshot),pid))
        report=f.staff.get('/api/staff/report.csv')
        records=list(csv.reader(io.StringIO(report.content.decode('utf-8-sig'))))
        self.assertEqual(records[1][1],"' =1+1, Nguyễn Văn Mẫu")

    def test_decisions_require_assignment_reason_revision_and_notify_customer(self):
        f=self.f
        for action,status in [('approve','approved'),('reject','rejected')]:
            with self.subTest(action=action):
                pid=f.submitted()
                self.assertEqual(f.cmd(f.a,pid,action,note='Không có quyền').status_code,403)
                self.assertEqual(f.cmd(f.staff,pid,action,note='Chưa nhận').status_code,404)
                f.cmd(f.staff,pid,'receive')
                self.assertEqual(f.cmd(f.staff2,pid,action,note='Khác người phụ trách').status_code,404)
                self.assertEqual(f.cmd(f.staff,pid,action,note='  ').status_code,403)
                revision=f.staff.get('/api/profiles/'+pid).json()['revision']
                self.assertEqual(f.staff.post('/api/profiles/'+pid+'/action',json={'action':action,'revision':revision-1,'note':'Cũ'}).status_code,409)
                note='Đã xem xét giấy tờ và nội dung khai báo.'
                result=f.cmd(f.staff,pid,action,note=note)
                self.assertEqual(result.status_code,200,result.text)
                detail=f.a.get('/api/profiles/'+pid).json()
                self.assertEqual(detail['status'],status);self.assertEqual(detail['result'],note)
                self.assertEqual(detail['events'][-1]['kind'],status)
                with f.store.connection() as c:
                    event=c.execute('SELECT actor_id FROM events WHERE profile_id=? AND kind=?',(pid,status)).fetchone()
                    self.assertEqual(event['actor_id'],f.actor(f.staff)['id'])
                    notice=c.execute('SELECT text FROM notifications WHERE profile_id=? AND user_id=? ORDER BY created DESC',(pid,f.actor(f.a)['id'])).fetchone()
                    self.assertIn(note,notice['text'])
                self.assertEqual(f.cmd(f.a,pid,'withdraw').status_code,403)
                self.assertEqual(f.cmd(f.staff,pid,action,note=note).status_code,403)
                self.assertEqual(f.cmd(f.a,pid,'submit',agreed=True).status_code,409)
                self.assertEqual(f.staff.get('/api/staff/stats').json()['by_status'][status],1)


if __name__=='__main__':unittest.main()
