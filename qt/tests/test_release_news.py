"""Offline feed/cache/network policy regressions; no public network or HID."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vader5qt import release_news as news
from vader5qt.release_news_qt import NewsController
from PySide6.QtCore import QCoreApplication


def release(id=1, tag='v2.2.2', date='2026-12-25T12:00:00Z', body='Hello', **extra):
    return dict(id=id,tag_name=tag,published_at=date,name=f'Release {tag}',body=body,
                draft=False,prerelease=False,**extra)


def raw(*items):
    return json.dumps(items,ensure_ascii=False).encode()


class NewsCoreTests(unittest.TestCase):
    def test_fixed_repository_network_bounded_and_no_redirect(self):
        fake=MagicMock();response=fake.open.return_value.__enter__.return_value
        for source,repo in news.REPOS.items():
            endpoint='https://api.github.com/repos/'+repo+'/releases?per_page=10'
            response.geturl.return_value=endpoint;response.read.return_value=raw(release())
            with patch.object(news.urllib.request,'build_opener',return_value=fake):
                self.assertEqual(news.fetch_releases(source),raw(release()))
                self.assertEqual(fake.open.call_args.args[0].full_url,endpoint)
                self.assertEqual(fake.open.call_args.kwargs['timeout'],5)
                response.read.assert_called_with(news.MAX_RESPONSE+1)
                response.geturl.return_value='https://evil.example/'
                with self.assertRaises(ValueError): news.fetch_releases(source)
        self.assertIsNone(news.NoRedirect().redirect_request(None,None,302,'',None,'https://evil.example/'))

    def test_parse_preview_date_ids_safe_links_and_limits(self):
        preview=release(2,'altmugen-0.1.0-lighting.4',date='2026-12-26T14:00:00Z',html_url='https://evil.example')
        preview['prerelease']=True
        draft=release(3,'v3.0.0');draft['draft']=True
        rows=news.parse_releases('firmware',raw(release(),draft,preview,preview))
        self.assertEqual([r.id for r in rows],[2,1])
        self.assertTrue(rows[0].preview)
        self.assertEqual(rows[0].url,'https://github.com/'+news.REPOS['firmware']+'/releases/tag/'+preview['tag_name'])
        self.assertEqual(rows[0].key,'firmware:2')
        altered=release(2,'other-tag')
        with self.assertRaises(ValueError): news.parse_releases('firmware',raw(preview,altered))
        for invalid in [release(0),release(tag='../evil'),release(tag='v1/path'),release(date='2026-99-99T00:00:00Z'),{'draft':False}]:
            with self.assertRaises(ValueError): news.parse_releases('app',raw(invalid))
        with self.assertRaises(ValueError): news.parse_releases('app',b'{}')
        with self.assertRaises(ValueError): news.parse_releases('app',b'x'*(news.MAX_RESPONSE+1))
        long=news.parse_releases('app',raw(release(body='A'*(news.MAX_BODY+1))))[0]
        self.assertTrue(long.truncated);self.assertEqual(len(long.body),news.MAX_BODY)

    def test_internal_sdl_channel_excluded_from_app_news_and_old_cache(self):
        channel=release(3,'steam-sdl-channel',date='2026-12-29T13:00:00Z');channel['prerelease']=True
        app=release(4,'v2.2.7',date='2026-12-29T14:00:00Z')
        self.assertEqual([e.id for e in news.parse_releases('app',raw(channel,app))],[4])
        # Ordinary app prerelease and firmware feed remain independent.
        preview=release(5,'v2.2.8-preview');preview['prerelease']=True
        self.assertEqual([e.id for e in news.parse_releases('app',raw(channel,preview))],[5])
        self.assertEqual([e.id for e in news.parse_releases('firmware',raw(channel))],[3])
        old=news.SourceState();old.merge((news._entry('app',release()),news._entry('app',channel)),100)
        old.unread={3}
        restored=news.SourceState.restore('app',old.record())
        self.assertEqual([e.id for e in restored.entries],[1])
        self.assertFalse(restored.unread)
        self.assertNotIn(3,restored.seen)
        self.assertEqual(restored.watermark,release()['published_at'])

    def test_first_history_dedup_old_reappears_and_same_date_new_id(self):
        state=news.SourceState();old=news.parse_releases('app',raw(release()))
        state.merge(old,100);self.assertTrue(state.initialized);self.assertFalse(state.unread)
        latest=news.parse_releases('app',raw(release(2,'v2.2.3',date='2026-12-26T12:00:00Z'),release()))
        state.merge(latest,200);self.assertEqual(state.unread,{2})
        state.unread.clear();state.merge(latest,220);self.assertFalse(state.unread)
        backdated=news.parse_releases('app',raw(release(3,'v1.0.0',date='2026-01-01T12:00:00Z'),release(4,'v2.2.4',date='2026-12-26T12:00:00Z'),release()))
        state.merge(backdated,230);self.assertEqual(state.unread,{4})
        state.merge(latest,240);self.assertFalse(state.unread)
        state.merge(backdated,250);self.assertFalse(state.unread)

    def test_explicit_language_sections_original_fallback(self):
        body='# Title\n[English](#english) | [Русский](#russian)\n\n## English\nNew controls for buttons.\n---\n<a id="russian"></a>\n## Русский\nНовые настройки кнопок.\n'
        self.assertEqual(news.localized_body(body,'en')[1],'en')
        self.assertNotIn('Новые',news.localized_body(body,'en')[0])
        self.assertEqual(news.localized_body(body,'ru'),('Новые настройки кнопок.','ru'))
        marker='# Release\nNew controls for buttons.\n---\n# Release (RU)\nНовые настройки кнопок.'
        self.assertEqual(news.localized_body(marker,'ru'),('Новые настройки кнопок.','ru'))
        uncertain='Important shared disclaimer.\n## English\nNew feature.\n## Русский\nНовая функция.'
        text,lang=news.localized_body(uncertain,'ru')
        self.assertIn('Important shared disclaimer.',text);self.assertIn('New feature.',text);self.assertIn('Новая функция.',text)
        self.assertEqual(news.localized_body('Only English release notes.','ru'),('Only English release notes.','en'))

    def test_plain_readable_links_and_images_no_external_resource(self):
        body = 'See [release](https://bad.example/x) and [details](#section).\n' \
               '![image](https://bad.example/p.png) <img src="https://bad.example/a.png">\n' \
               'More information.'
        text, lang = news.localized_body(body,'en')
        self.assertIn('See release and details.',text)
        self.assertIn('More information.',text)
        self.assertNotIn('bad.example',text)
        self.assertNotIn('<img',text)

    def test_cache_restore_bounds_corruption_and_independent_source(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'news.json';states=news.load_cache(path)
            states['app'].merge(news.parse_releases('app',raw(release())),100)
            states['app'].merge(news.parse_releases('app',raw(release(2,'v2.2.3',date='2026-12-26T12:00:00Z'))),200)
            news.save_cache(path,states);restored=news.load_cache(path)
            self.assertEqual(restored['app'].unread,{2});self.assertFalse(restored['firmware'].initialized)
            bad=json.loads(path.read_text());bad['sources']['app']['fetched']=1e90
            path.write_text(json.dumps(bad));self.assertFalse(news.load_cache(path)['app'].initialized)
            path.write_bytes(b'{' * (news.MAX_CACHE+1));self.assertFalse(news.load_cache(path)['app'].initialized)


class NewsControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'news.json';self.now=1000.;self.calls=[];self.opened=[]
        self.responses={'app':raw(release()),'firmware':raw(release(1,'altmugen-0.1.0-lighting.4'))}

    def read(self,source):
        self.calls.append(source)
        value=self.responses[source]
        if isinstance(value,Exception):raise value
        return value

    def controller(self):
        return NewsController(cache_path=self.path,clock=lambda:self.now,read=self.read,open_url=lambda url:self.opened.append(url) or True)

    def wait(self,c,timeout=3):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.app.processEvents()
            if not c.busy:return
            time.sleep(.005)
        self.fail('news discovery did not complete')

    def test_startup_optout_first_run_no_badge_manual_and_persistence(self):
        c=self.controller();c.checkAtStartup(False);self.assertFalse(c.busy);self.assertEqual(self.calls,[])
        c.refresh();self.wait(c);self.assertCountEqual(self.calls,['app','firmware']);self.assertEqual(c.unreadCount,0)
        self.now+=news.FRESH_SECONDS+1
        self.responses['app']=raw(release(2,'v2.2.3',date='2026-12-26T12:00:00Z'),release())
        c.refresh();self.wait(c);self.assertEqual(c.unreadCount,1)
        self.assertTrue(c.hasUnread)
        self.assertNotIn('bodyRu',c.entries[0]);self.assertEqual(c.details('app:2','ru')['body'],'Hello')
        reopened=self.controller();self.assertEqual(reopened.unreadCount,1)
        before=len(self.calls);reopened.checkAtStartup(True);self.assertFalse(reopened.busy);self.assertEqual(len(self.calls),before)
        reopened.markRead('app:2');self.assertEqual(reopened.unreadCount,0)
        self.assertFalse(self.controller().hasUnread)
        reopened.refresh();self.wait(reopened);self.assertEqual(reopened.unreadCount,0)
        self.assertFalse(reopened.openRelease('https://evil.example/'));self.assertTrue(reopened.openRelease('app:2'))
        self.assertEqual(self.opened,['https://github.com/'+news.REPOS['app']+'/releases/tag/v2.2.3'])

    def test_partial_failure_stale_badge_suppressed_but_state_preserved(self):
        c=self.controller();c.refresh();self.wait(c)
        self.now+=news.FRESH_SECONDS+1
        self.responses['app']=raw(release(2,'v2.2.3',date='2026-12-26T12:00:00Z'))
        c.refresh();self.wait(c);self.assertEqual(c.unreadCount,1)
        self.now+=news.FRESH_SECONDS+1
        self.responses['app']=OSError('offline')
        self.responses['firmware']=raw(release(2,'altmugen-0.2.0',date='2026-12-26T12:00:00Z'))
        reopened=self.controller();self.assertEqual(reopened.unreadCount,0);self.assertTrue(reopened.hasUnread)
        reopened.checkAtStartup(True);self.wait(reopened)
        self.assertEqual(reopened.sourceStates['app']['status'],'cached')
        self.assertEqual(reopened.sourceStates['firmware']['status'],'fresh')
        self.assertEqual(reopened.unreadCount,1)
        self.assertEqual(len(reopened.entries),2)
        self.responses['app']=raw(release(2,'v2.2.3',date='2026-12-26T12:00:00Z'))
        reopened.refresh();self.wait(reopened);self.assertEqual(reopened.unreadCount,2)
        reopened.markAllRead();self.assertEqual(reopened.unreadCount,0);self.assertFalse(self.controller().hasUnread)

    def test_timeout_and_late_worker_cannot_override_newer_check(self):
        blocker=threading.Event()
        original=self.read
        def slow(source):
            if source=='app':blocker.wait(1);return raw(release(9,'v9.0.0'))
            return original(source)
        c=NewsController(cache_path=self.path,clock=lambda:self.now,read=slow)
        c.DEADLINE_MS=25;c.refresh();self.wait(c)
        self.assertEqual(c.sourceStates['app']['status'],'unavailable')
        c._read=original;c.refresh();self.wait(c);blocker.set()
        for _ in range(30):self.app.processEvents();time.sleep(.005)
        self.assertIn('app:1',[r['key'] for r in c.entries]);self.assertNotIn('app:9',[r['key'] for r in c.entries])
