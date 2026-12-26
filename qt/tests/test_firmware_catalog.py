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
        self.assertEqual(len(cat.stock_assets()),8)
        for a in cat.stock_assets():
            self.assertTrue(a.url.startswith('https://github.com/'+cat.STOCK_REPO+'/releases/download/stock-'))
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
        self.assertEqual(len(kits),2);self.assertEqual(kits[0]['missing'],[])
        self.assertEqual(len(kits[0]['components']),4)
        self.assertTrue(kits[1]['rollback']);self.assertEqual(kits[1]['missing'],[])
        self.assertEqual({x['role'] for x in kits[1]['components']},{'main','si-target'})
        self.assertEqual({x['role'] for x in kits[1]['referenceComponents']},{'rf','dongle'})
        other=replace(stock[0],source='fork',release='foreign',url='https://example.test/other')
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock+[other],'stock',stock[0].release,[stock[0].url,other.url],d)
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock,'stock',stock[0].release,[stock[0].url,stock[0].url],d)
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock,'stock',kits[1]['key'],[kits[1]['referenceComponents'][0]['key']],d)
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock,'stock',kits[1]['key'],[kits[1]['components'][0]['key'],stock[0].url],d)
            with self.assertRaises(cat.CatalogError):cat.download_kit(stock,'stock',kits[1]['key'],[kits[1]['components'][0]['key']],d,include_factory_si=True)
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

    def test_upstream_note_requires_all_exact_audited_pins(self):
        tag='v0.1.0';base='https://github.com/'+cat.REPOS['upstream']+'/releases/'
        rows=[cat.Asset('upstream',tag,role,version,name,base+'download/'+tag+'/'+name,
                        base+'tag/'+tag,size,sha) for name,(sha,size,role,version) in cat.UPSTREAM_PIN.items()]
        self.assertTrue(cat.kit_groups(rows)[0]['auditedUpstreamRelease'])
        self.assertFalse(cat.kit_groups(rows[:-1])[0]['auditedUpstreamRelease'])
        # Different bytes under same name/version cannot inherit audit claims.
        self.assertFalse(cat.kit_groups(rows[:-1]+[replace(rows[-1],sha256='0'*64)])[0]['auditedUpstreamRelease'])
        self.assertFalse(cat.kit_groups([replace(a,release='v0.1.1') for a in rows])[0]['auditedUpstreamRelease'])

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

class CatalogRetryTest(unittest.TestCase):
    def test_transient_retries_bounded_and_progress(self):
        import threading,ssl
        from urllib.error import URLError
        from unittest.mock import Mock
        events=[];cancel=threading.Event()
        read=Mock(side_effect=[URLError(TimeoutError('TLS timeout')),URLError(ssl.SSLEOFError(8,'EOF')),b'good'])
        with patch.object(cat,'RETRY_DELAYS',(0,0)):
            self.assertEqual(cat.retry_read(read,cancel,lambda *x:events.append(x))('url',100,'stock'),b'good')
            self.assertEqual(read.call_count,3);self.assertEqual(events,[(2,3),(3,3),(0,3)])
            read=Mock(side_effect=URLError(TimeoutError('timeout')))
            with self.assertRaises(URLError):cat.retry_read(read,cancel)('url',100,'stock')
            self.assertEqual(read.call_count,3)

    def test_no_retry_validation_http_certificate_or_bad_redirect(self):
        import threading,ssl
        from urllib.error import URLError,HTTPError
        from unittest.mock import Mock
        for error in (cat.CatalogError('SHA-256 mismatch'),cat.CatalogError('Unexpected download size'),cat.CatalogError('Unexpected redirect'),ValueError('bad schema'),URLError(ssl.SSLCertVerificationError(1,'cert invalid')),HTTPError('url',503,'service unavailable',{},None),URLError('unknown')):
            read=Mock(side_effect=error)
            with self.assertRaises(type(error)):cat.retry_read(read,threading.Event())('url',100,'stock')
            self.assertEqual(read.call_count,1)

    def test_cancel_before_request_wait_or_return(self):
        import threading
        from urllib.error import URLError
        from unittest.mock import Mock
        cancelled=threading.Event();cancelled.set();read=Mock()
        with self.assertRaises(cat.DownloadCancelled):cat.retry_read(read,cancelled)('url',100,'stock')
        read.assert_not_called();cancelled.clear()
        read=Mock(side_effect=URLError(TimeoutError('timeout')))
        with self.assertRaises(cat.DownloadCancelled):cat.retry_read(read,cancelled,lambda *_:cancelled.set())('url',100,'stock')
        self.assertEqual(read.call_count,1);cancelled.clear()
        read=Mock(side_effect=lambda *_:(cancelled.set(),b'good')[1])
        with self.assertRaises(cat.DownloadCancelled):cat.retry_read(read,cancelled)('url',100,'stock')
        self.assertEqual(read.call_count,1)

    def test_catalog_cancelled_worker_never_adds_results(self):
        import threading,time
        from PySide6.QtCore import QCoreApplication
        from vader5qt.firmware_catalog_qt import CatalogController
        app=QCoreApplication.instance() or QCoreApplication([])
        entered=threading.Event();release=threading.Event()
        def read(*_):
            entered.set();release.wait(3);return listing(fake_asset())
        ctl=CatalogController(read=read);ctl.selectSource('fork');ctl.refresh()
        self.assertTrue(entered.wait(2));ctl.cancel();self.assertEqual(ctl.status,'cancelling')
        self.assertTrue(ctl.busy);release.set()
        end=time.monotonic()+3
        while ctl.busy and time.monotonic()<end:app.processEvents();time.sleep(.01)
        self.assertFalse(ctl.busy);self.assertEqual(ctl.status,'cancelled');self.assertEqual(ctl.result,{});self.assertFalse(ctl.kits)

class FactorySIMirrorTest(unittest.TestCase):
    def test_exact_mirror_pin_and_default_off(self):
        a=cat.factory_si_mirror()
        self.assertEqual(a.url,'https://github.com/AltMugen/flydigi-vader-5-pro-stock-firmware/releases/download/stock-7.2.2.8/SI-3.6.0.5.ufw')
        self.assertEqual(a.sha256,'4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53')
        self.assertEqual((a.size,a.role,a.version),(355104,'si-target','3.6.0.5'))
        self.assertEqual(cat.native.KNOWN[a.sha256][:3],('si-target','3.6.0.5',355104))
        self.assertFalse(cat.kit_groups(cat.stock_assets())[0]['factoryMirrorAvailable'])
        self.assertFalse(cat.kit_groups([a])[0]['factoryMirrorAvailable'])

    def test_explicit_mirror_only_and_no_arbitrary_mixing(self):
        data=b'factory fixture'+b'\0'*(355104-len(b'factory fixture'));digest=hashlib.sha256(data).hexdigest()
        main=b'main fixture';mainsha=hashlib.sha256(main).hexdigest();calls=[]
        stock=cat.Asset('stock','stock-fixture','main','7.2.2.8','main.bin',cat.STOCK_BASE+'main.bin',cat.STOCK_DOC,len(main),mainsha)
        upstream=replace(stock,source='upstream',name='F5-Main.bin',release='v1',url='https://github.com/'+cat.REPOS['upstream']+'/releases/download/v1/F5-Main.bin')
        def read(url,*_):
            calls.append(url)
            if url==cat.FACTORY_SI_MIRROR_URL:return data
            if url in (stock.url,upstream.url):return main
            raise AssertionError('unexpected URL '+url)
        known={digest:('si-target','3.6.0.5',len(data),'fake','current'),mainsha:('main','7.2.2.8',len(main),'fake','current')}
        with tempfile.TemporaryDirectory() as d,patch.object(cat,'FACTORY_SI_HASH',digest),patch.dict(cat.UPSTREAM_RELEASES,{'v1':('a'*40,{'F5-Main.bin':(mainsha,len(main),'main','7.2.2.8')})}),patch.dict(cat.native.KNOWN,known),patch.object(cat,'stock_assets',lambda:[stock]):
            for a in (stock,upstream):
                calls.clear();res=cat.download_kit([a],a.source,a.release,[a.url],d,read)
                self.assertEqual(calls,[a.url]);self.assertIn('si-target',res['missing']);self.assertFalse(res['factoryMirror'])
                calls.clear();res=cat.download_kit([a],a.source,a.release,[a.url],d,read,include_factory_si=True)
                self.assertEqual(calls,[a.url,cat.FACTORY_SI_MIRROR_URL]);self.assertNotIn('si-target',res['missing']);self.assertTrue(res['factoryMirror']);self.assertEqual(len(res['paths']),2)
                grouped=cat.native.group_files({},res['paths']);self.assertEqual(grouped['si-target'].sha256,digest)
            with self.assertRaises(cat.CatalogError):cat.download_kit([stock,upstream],'stock',stock.release,[stock.url,upstream.url],d,read,include_factory_si=True)
            fork=replace(upstream,source='fork',url='https://github.com/'+cat.REPOS['fork']+'/releases/download/v1/F5-Main.bin')
            with self.assertRaises(cat.CatalogError):cat.download_kit([fork],fork.source,fork.release,[fork.url],d,read,include_factory_si=True)
            with self.assertRaises(cat.CatalogError):cat.download_kit([stock],stock.source,stock.release,[stock.url],d,lambda url,*_:b'x'*len(data) if url==cat.FACTORY_SI_MIRROR_URL else main,include_factory_si=True)
