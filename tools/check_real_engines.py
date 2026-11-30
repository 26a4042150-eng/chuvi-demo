"""Smoke checks on public demo assets, real models; never a real identity test."""
import json
import socket
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
socket.setdefaulttimeout(25)
import engines
import workflow
from test_portal import TestPortal

out = Path('.venv/ui-check/main-flow-10/real-engines.json')
out.parent.mkdir(parents=True, exist_ok=True)
results = []


def run(name, fn):
    started = time.perf_counter()
    try:
        result = {'name': name, 'result': 'EXECUTED', 'output': fn()}
    except Exception as exc:
        result = {'name': name, 'result': 'ERROR', 'error_type': type(exc).__name__, 'error': str(exc)}
    result['seconds'] = round(time.perf_counter()-started, 2)
    results.append(result)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)


def document_api():
    fixture = TestPortal()
    fixture.setUp()
    try:
        pid = fixture.new()
        fixture.cmd(fixture.a, pid, 'consent', agreed=True)
        response = fixture.a.post(f'/api/profiles/{pid}/images/documents', data={'revision': 1}, files={
            'front': ('front.png', Path('samples/front_ekyc_demo.png').read_bytes(), 'image/png'),
            'back': ('back.png', Path('samples/back_ekyc_demo.png').read_bytes(), 'image/png')})
        data = response.json()
        return {'http_status': response.status_code, 'draft': data.get('draft'),
                'review_status': fixture.cmd(fixture.a, pid, 'review', agreed=True).status_code}
    finally:
        fixture.doCleanups()


run('Actual portal document upload with non-ID demo cards', document_api)
run('Actual portrait PAD with public NASA sample', lambda: engines.inspect_portrait('samples/selfie_mau.png'))
run('Actual face match with demo front and public NASA sample', lambda: engines.compare_faces('samples/front_ekyc_demo.png', 'samples/selfie_mau.png'))
