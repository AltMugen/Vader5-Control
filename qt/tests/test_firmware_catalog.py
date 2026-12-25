import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from dataclasses import replace

from vader5qt import firmware_catalog as cat


def fake_asset(name='F5-Main.bin',data=b'firmware',digest=True,**kw):
    fields = {'name': name, 'state':'uploaded','size':len(data),
              'digest':'sha256:'+hashlib.sha256(data).hexdigest() if digest else None,
              'browser_download_url':'https://github.com/'+cat.REPOS['fork']+'/releases/download/v1/'+name}
    fields.update(kw)
    return fields


def listing(*assets):
    return json.dumps([{'tag_name':'v1','prerelease':True,'draft':False,'assets':list(assets)}]).encode()


class CatalogTest(unittest.TestCase):
    def test_upstream_pin_and_stock(self):
        self.assertEqual(len(cat.stock_assets()),3)
        for a in cat.stock_assets():
            self.assertTrue(a.url.startswith(cat.STOCK_BASE))
            self.assertEqual(cat.native.KNOWN[a.sha256][2],a.size)

    def test_list_filters_unsafe_unknown_and_archive(self):
        calls=[]
        def read(url,cap,mode):
            calls.append(url)
            return listing(fake_asset(),fake_asset('x.zip'),fake_asset('../F5-RF.bin'),
                           fake_asset('F5-Dongle.bin',browser_download_url='https://evil.example/x'),
                           fake_asset('SI-3.6.0.5.ufw',digest=False))
        a=cat.github_assets('fork',read)
        self.assertEqual(len(a),2)
        self.assertEqual(a[1].role,'si-target')
        self.assertFalse(a[1].sha256)
        self.assertEqual(calls,['https://api.github.com/repos/'+cat.REPOS['fork']+'/releases?per_page=10'])

    def test_unverified_never_ready_even_if_planner_accepts(self):
        asset=cat.github_assets('fork',lambda *_:listing(fake_asset(digest=False)))[0]
        with tempfile.TemporaryDirectory() as d, patch.object(cat.native,'classify_file') as classify:
            r=cat.download(asset,d,lambda *_:b'firmware')
            self.assertFalse(r['ready']); self.assertFalse(r['verified']); classify.assert_not_called()
            self.assertEqual(Path(r['path']).read_bytes(),b'firmware')

    def test_digest_mismatch_and_path_rejected(self):
        a=cat.github_assets('fork',lambda *_:listing(fake_asset()))[0]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(cat.CatalogError):cat.download(a,d,lambda *_:b'FirmWare')
            self.assertFalse(list(Path(d).iterdir()))
            with self.assertRaises(cat.CatalogError):cat.download(replace(a,url='https://evil.example/F5-Main.bin'),d)

    def test_download_matching_digest_does_not_assert_compatibility(self):
        a=cat.github_assets('fork',lambda *_:listing(fake_asset()))[0]
        with tempfile.TemporaryDirectory() as d:
            r=cat.download(a,d,lambda *_:b'firmware')
            self.assertTrue(r['verified']); self.assertFalse(r['ready'])

    def test_verified_sidecar_requires_native_classifier(self):
        data=b'\x00'*32
        digest=hashlib.sha256(data).hexdigest()
        side=json.dumps({'schema':'vader5-native-image-v1','model':'Flydigi Vader 5 Pro','target':'main','version':'7.2.2.8','sha256':digest,'size':len(data),'source_commit':'0'*40}).encode()
        a=cat.github_assets('fork',lambda *_:listing(fake_asset(data=data),fake_asset('F5-Main.bin.json',side)))[0]
        with tempfile.TemporaryDirectory() as d:
            r=cat.download(a,d,lambda url,*_:side if url.endswith('.json') else data)
            self.assertTrue(r['ready']);self.assertEqual(r['version'],'7.2.2.8')
            self.assertTrue(Path(r['path']+'.json').is_file())

    def test_upstream_local_declaration_only_exact_pin(self):
        sha,size,role,version=cat.UPSTREAM_PIN['F5-Main.bin']
        self.assertEqual(cat._upstream_version('upstream','v0.1.0','F5-Main.bin',sha,size,role),version)
        self.assertEqual(cat._upstream_version('upstream','v0.1.1','F5-Main.bin',sha,size,role),'')
        self.assertEqual(cat._upstream_version('upstream','v0.1.0','F5-Main.bin','0'*64,size,role),'')
        self.assertEqual(cat._upstream_version('upstream','v0.1.0','F5-Main.bin',sha,size+1,role),'')

    def test_kit_groups_never_invent_missing_si_or_mix_sources(self):
        stock=cat.stock_assets(); kits=cat.kit_groups(stock)
        self.assertEqual(len(kits),1);self.assertEqual(kits[0]['missing'],['si-target'])
        self.assertEqual(len(kits[0]['components']),3)
        other=replace(stock[0],source='fork',release='foreign',url='https://example.test/other')
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock+[other],'stock',stock[0].release,[stock[0].url,other.url],d)
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock,'stock',stock[0].release,[stock[0].url,stock[0].url],d)
        duplicate=cat.kit_groups(stock+[replace(stock[0],url=stock[0].url+'2')])[0]
        self.assertIn('main',duplicate['missing'])

    def test_complete_download_kit_requires_all_classifications(self):
        rows=[];content={};native_known={}
        for role,version in [('main','7.2.2.8'),('rf','1.0.4.8'),('si-target','3.6.0.5'),('dongle','0.4.8.5')]:
            data=role.encode();sha=hashlib.sha256(data).hexdigest();url=cat.STOCK_BASE+role
            rows.append(cat.Asset('stock','fixture',role,version,role,url,cat.STOCK_DOC,len(data),sha))
            content[url]=data;native_known[sha]=(role,version,len(data),'fake','current')
        with tempfile.TemporaryDirectory() as d,patch.object(cat,'stock_assets',lambda:rows),patch.dict(cat.native.KNOWN,native_known):
            result=cat.download_kit(rows,'stock','fixture',[x.url for x in rows],d,lambda url,*_:content[url])
            self.assertEqual(len(result['paths']),4);self.assertEqual(result['missing'],[])
            with self.assertRaises(cat.CatalogError):cat.download_kit(rows,'stock','fixture',[x.url for x in rows],d,lambda url,*_:b'bad')

    def test_release_review_assigned_only_exact_artifact_digest(self):
        for tag,(level,commit,roles) in cat.FORK_PREVIEWS.items():
            for role,digest in roles.items():
                self.assertEqual(cat.fork_review('fork',tag,role,digest),(level,commit))
                self.assertEqual(cat.fork_review('fork',tag,role,'0'*64),(0,''))
                self.assertEqual(cat.fork_review('fork','future-tag',role,digest),(0,''))
                self.assertEqual(cat.fork_review('upstream',tag,role,digest),(0,''))
        self.assertEqual(cat.fork_review('fork','future-tag','si-target',cat.FACTORY_SI_HASH),(-1,''))
        self.assertEqual(cat.fork_review('fork','future-tag','si-target','0'*64),(0,''))

    def test_no_redirect_to_other_host_or_http(self):
        from urllib.request import Request
        for url in ('https://evil.example/test','http://release-assets.githubusercontent.com/test','https://user@release-assets.githubusercontent.com/test','https://release-assets.githubusercontent.com:444/test'):
            with self.assertRaises(cat.CatalogError):cat._Redirect('github-asset').redirect_request(Request('https://github.com/a'),None,302,'',{},url)
        with self.assertRaises(cat.CatalogError):cat._Redirect('stock').redirect_request(Request(cat.STOCK_BASE),None,302,'',{},'https://release-assets.githubusercontent.com/test')


if __name__ == '__main__':unittest.main()
