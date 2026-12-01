import unittest
from unittest.mock import patch
import test_portal as fixtures


class TestDocumentChanges(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.TestPortal();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.pid=self.f.complete();self.url=f'/api/profiles/{self.pid}'

    def remove(self,side='front',client=None,revision=None):
        if revision is None:revision=self.f.a.get(self.url).json()['revision']
        return (client or self.f.a).post(self.url+f'/document-preview/{side}/remove',json={'revision':revision})

    def test_removal_invalidates_results_and_replacement_reuses_other_side(self):
        result=self.remove();self.assertEqual(result.status_code,200,result.text)
        d=result.json()['draft']
        self.assertEqual(d['step'],1);self.assertFalse(d['analysis']['checks']['information_reviewed'])
        self.assertNotIn('front',d['document_previews']);self.assertIn('back',d['document_previews'])
        self.assertNotIn('Họ và tên',d['fields']);self.assertNotIn('Số định danh',d['fields']);self.assertIsNone(d['matching'])
        self.assertEqual(self.f.cmd(self.f.a,self.pid,'review',agreed=True).status_code,400)
        self.assertEqual(self.f.cmd(self.f.a,self.pid,'submit',agreed=True).status_code,400)
        self.assertEqual(self.f.a.get(self.url+'/document-preview/front').status_code,404)
        self.assertEqual(self.f.a.get(self.url+'/document-preview/back').status_code,200)
        with patch('workflow.inspect_document',side_effect=[fixtures.OCR,fixtures.BACK]):
            r=self.f.a.post(self.url+'/images/documents',data={'revision':result.json()['revision']},files={'front':('new.png',self.f.image('white'),'image/png')})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['draft']['document_status'],'complete')
        self.assertFalse(r.json()['draft']['analysis']['checks']['information_reviewed'])

    def test_remove_authorization_revision_and_missing_images(self):
        revision=self.f.a.get(self.url).json()['revision']
        for client in [self.f.b,self.f.staff]:self.assertEqual(self.remove(client=client).status_code,404)
        self.assertEqual(self.f.a.post(self.url+'/document-preview/front/remove',json={'revision':revision},headers={'X-CSRF-Token':'invalid'}).status_code,403)
        self.assertEqual(self.remove('other').status_code,422)
        self.assertEqual(self.remove(revision=revision).status_code,200)
        self.assertEqual(self.remove('back',revision=revision).status_code,409)
        r=self.remove('back');self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['draft']['document_previews'],{})
        r=self.f.a.post(self.url+'/images/documents',data={'revision':r.json()['revision']},files={'front':('new.png',self.f.image('white'),'image/png')})
        self.assertEqual(r.status_code,400)


if __name__=='__main__':unittest.main()
