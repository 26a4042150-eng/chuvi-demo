"""Unit tests for staff portal operations."""
import tempfile
import unittest
from pathlib import Path
import staff_portal as sp

class TestStaffPortal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        sp.seed_sample_profiles(directory=self.tmp.name)

    def test_sample_seeding(self):
        rows, ids = sp.get_profiles_table(directory=self.tmp.name)
        self.assertGreaterEqual(len(rows), 4)
        self.assertGreaterEqual(len(ids), 4)

    def test_filter_by_status(self):
        rows, ids = sp.get_profiles_table(filter_status="Đã phê duyệt", directory=self.tmp.name)
        self.assertTrue(all(r[3] == "Đã phê duyệt" for r in rows))
        self.assertGreaterEqual(len(rows), 1)

    def test_filter_by_risk(self):
        rows, ids = sp.get_profiles_table(filter_risk="Cao", directory=self.tmp.name)
        self.assertTrue(all(r[4] == "Cao" for r in rows))
        self.assertGreaterEqual(len(rows), 1)

    def test_get_profile_choices_filters(self):
        all_choices = sp.get_profile_choices(directory=self.tmp.name)
        self.assertGreaterEqual(len(all_choices), 4)

        approved_choices = sp.get_profile_choices(directory=self.tmp.name, filter_status="Đã phê duyệt")
        self.assertGreaterEqual(len(approved_choices), 1)
        self.assertTrue(all("Đã phê duyệt" in label for label, _ in approved_choices))

        high_risk_choices = sp.get_profile_choices(directory=self.tmp.name, filter_risk="Cao")
        self.assertGreaterEqual(len(high_risk_choices), 1)
        _, risk_ids = sp.get_profiles_table(filter_risk="Cao", directory=self.tmp.name)
        self.assertEqual([pid for _, pid in high_risk_choices], risk_ids)

        first_label, first_pid = all_choices[0]
        first_code = first_label.split(" — ", 1)[0]
        code_choices = sp.get_profile_choices(directory=self.tmp.name, search_text=first_code)
        self.assertEqual(len(code_choices), 1)
        self.assertEqual(code_choices[0][1], first_pid)

        empty_choices = sp.get_profile_choices(directory=self.tmp.name, search_text="__khong_ton_tai__")
        self.assertEqual(empty_choices, [])

    def test_render_detail_html(self):
        _, ids = sp.get_profiles_table(directory=self.tmp.name)
        first_id = ids[0]
        html = sp.render_profile_detail_html(first_id, directory=self.tmp.name)
        self.assertIn('staff-profile-card', html)
        self.assertIn('CCCD Mặt Trước', html)
        self.assertIn('CCCD Mặt Sau', html)
        self.assertIn('Chân dung Webcam & Đối chiếu', html)
        self.assertIn('Đánh giá nguy cơ dẫn dụ', html)

    def test_render_chat_and_send_message(self):
        _, ids = sp.get_profiles_table(directory=self.tmp.name)
        first_id = ids[0]
        chat_html = sp.render_chat_html(first_id, directory=self.tmp.name)
        self.assertIn('Hội thoại hồ sơ', chat_html)
        
        # Add message
        msg_result = sp.add_chat_message(first_id, 'NV01', 'Kiểm tra bổ sung thông tin.', 'chat', directory=self.tmp.name)
        self.assertIn('thành công', msg_result)
        
        updated_chat = sp.render_chat_html(first_id, directory=self.tmp.name)
        self.assertIn('Kiểm tra bổ sung thông tin.', updated_chat)

    def test_request_supplement(self):
        _, ids = sp.get_profiles_table(directory=self.tmp.name)
        first_id = ids[0]
        result = sp.request_supplement_action(
            first_id, 'NV01', 'Ảnh CCCD mờ / lóa / mất góc',
            'Vui lòng chụp lại ảnh mặt trước',
            directory=self.tmp.name
        )
        self.assertIn('Yêu cầu bổ sung', result)
        
        # Verify status is now needs_supplement
        record = sp.load_profile(first_id, directory=self.tmp.name)
        self.assertEqual(record['status'], 'needs_supplement')

    def test_status_change_and_assign(self):
        _, ids = sp.get_profiles_table(directory=self.tmp.name)
        first_id = ids[0]
        
        sp.change_status_action(first_id, 'approved', 'NV02', 'Đạt yêu cầu', directory=self.tmp.name)
        record = sp.load_profile(first_id, directory=self.tmp.name)
        self.assertEqual(record['status'], 'approved')
        
        sp.assign_staff_action(first_id, 'NV03', 'NV02', directory=self.tmp.name)
        record = sp.load_profile(first_id, directory=self.tmp.name)
        self.assertIn('NV03', record['assigned_staff'])

    def test_reports_dashboard_and_csv_export(self):
        report_html = sp.render_reports_dashboard_html(directory=self.tmp.name)
        self.assertIn('BÁO CÁO THỐNG KÊ & PHÂN TÍCH RỦI RO', report_html)
        self.assertIn('TỔNG HỒ SƠ', report_html)
        self.assertIn('Thống kê tiêu chí bị dẫn dụ', report_html)
        
        csv_path = sp.export_profiles_csv(directory=self.tmp.name)
        self.assertTrue(Path(csv_path).exists())
        content = Path(csv_path).read_text(encoding='utf-8-sig')
        self.assertIn('Mã hồ sơ', content)
        self.assertIn('Mức rủi ro', content)

    def test_portal_staff_stats_endpoint(self):
        from fastapi.testclient import TestClient
        from portal import create_app
        tmp_portal = tempfile.TemporaryDirectory()
        self.addCleanup(tmp_portal.cleanup)
        app = create_app(tmp_portal.name)
        store = app.state.store
        store.create_user('cust_stat', 'Pass!1234', 'Khách Thử', 'customer')
        store.create_user('staff_stat', 'Pass!1234', 'Cán Bộ Thử', 'staff')
        c_cust = TestClient(app)
        c_staff = TestClient(app)
        self.addCleanup(c_cust.close)
        self.addCleanup(c_staff.close)
        self.assertEqual(c_cust.post('/api/login', json={'username': 'cust_stat', 'password': 'Pass!1234'}).status_code, 200)
        self.assertEqual(c_staff.post('/api/login', json={'username': 'staff_stat', 'password': 'Pass!1234'}).status_code, 200)
        self.assertEqual(c_cust.get('/api/staff/stats').status_code, 403)
        res = c_staff.get('/api/staff/stats')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn('total', data)
        self.assertIn('by_status', data)
        self.assertIn('by_risk', data)
        self.assertIn('Báo cáo &amp; Thống kê', c_staff.get('/').text)

if __name__ == '__main__':
    unittest.main()
