"""Stable application release parser and bounded public GitHub request."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vader5qt import app_updates as updates


def payload(tag='v2.10.1',**extra):
    return json.dumps({'tag_name':tag,'draft':False,'prerelease':False,**extra}).encode()


class ApplicationUpdateTests(unittest.TestCase):
    def test_numeric_version_order_and_strict_stable_tags(self):
        self.assertGreater(updates.version_key('v2.10.0'),updates.version_key('2.2.9'))
        self.assertLess(updates.version_key('2.1.10'),updates.version_key('2.2.0'))
        self.assertEqual(updates.version_key('v2.2.1'),updates.version_key('2.2.1'))
        for invalid in ('v2.2','2.3.0-rc.1','2.3.0+build','02.0.0','v2.3.0/next','https://bad.example/x','',None):
            self.assertIsNone(updates.version_key(invalid))

    def test_release_url_is_constructed_for_fixed_repository(self):
        result=updates.parse_release(payload(html_url='https://malicious.example/files/run.exe'))
        self.assertEqual(result.version,'2.10.1')
        self.assertEqual(result.url,updates.RELEASE_PREFIX+'v2.10.1')

    def test_ignore_unstable_draft_and_malformed_tags(self):
        self.assertIsNone(updates.parse_release(payload(prerelease=True)))
        self.assertIsNone(updates.parse_release(payload(draft=True)))
        self.assertIsNone(updates.parse_release(payload('v9.0.0-preview')))
        self.assertIsNone(updates.parse_release(payload('v9.0.0/path')))
        self.assertIsNone(updates.parse_release(b'{"tag_name":"v9.0.0"}'))
        with self.assertRaises((ValueError,TypeError)):
            updates.parse_release(b'[]')
        with self.assertRaises(ValueError):
            updates.parse_release(b'x'*(updates.MAX_RESPONSE+1))

    def test_fetch_bounded_explicit_tls_endpoint(self):
        fake=MagicMock()
        response=fake.open.return_value.__enter__.return_value
        response.geturl.return_value=updates.API
        response.read.return_value=payload()
        with patch.object(updates.urllib.request,'build_opener',return_value=fake):
            self.assertEqual(updates.fetch_latest(),payload())
            req=fake.open.call_args.args[0]
            self.assertEqual(req.full_url,updates.API)
            self.assertEqual(fake.open.call_args.kwargs['timeout'],5)
            response.read.assert_called_with(updates.MAX_RESPONSE+1)
            response.geturl.return_value='https://malicious.example/'
            with self.assertRaises(ValueError): updates.fetch_latest()
        self.assertIsNone(updates.NoRedirect().redirect_request(None,None,302,'',None,'https://other.example/'))

    def test_local_stamp_compares_base_but_remote_local_tags_remain_invalid(self):
        for stamp in ('2.2.2-local.040', '2.2.2-local.041', '2.2.2-local.999'):
            with self.subTest(stamp=stamp), patch.object(Path,'read_text',return_value=stamp+'\n'):
                self.assertEqual(updates.current_version(),'2.2.2')
                self.assertEqual(updates.current_version(display=True),stamp)
                self.assertIsNone(updates.version_key(stamp))
                self.assertIsNone(updates.parse_release(payload('v'+stamp)))
        for stamp in ('2.2.2-local.04', '2.2.2-local.0041', '2.2.2-local.abc', '2.2.2-local.041-extra'):
            with self.subTest(stamp=stamp), patch.object(Path,'read_text',return_value=stamp+'\n'):
                self.assertEqual(updates.current_version(),'')
                self.assertEqual(updates.current_version(display=True),'')

    def test_version_packaging_source(self):
        self.assertIsNotNone(updates.version_key(updates.current_version()))
        script=Path(__file__).resolve().parents[2]/'packaging'/'bundle.sh'
        if not script.is_file():
            # Packaged releases intentionally omit build scripts, but carry a
            # stamped version and source revision instead.
            stamp=script.parents[1]/'BUILD-COMMIT'
            self.assertRegex(stamp.read_text().strip(),r'^[a-f0-9]{40}$')
            return
        text=script.read_text()
        self.assertIn('cat qt/APP-VERSION',text)
        self.assertIn('"$dest/qt/APP-VERSION"',text)
