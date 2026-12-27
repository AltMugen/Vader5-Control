"""Actual Main.qml/NewsPage with offline public-release metadata fixtures only."""
import os,sys,tempfile,time,threading
from pathlib import Path
import shiboken6
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QPoint,QUrl,Qt
from PySide6.QtGui import QAccessible,QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from vader5qt.app_updates_qt import UpdateController
from vader5qt.release_news_qt import NewsController
from vader5qt import release_news as news
from ux_smoke import OfflineReader,OfflineFirmware
from test_release_news import release,raw


def main(output):
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    app=QGuiApplication([])
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);now=[time.time()];calls=[];opened=[];gate=threading.Event()
        replies={'app':raw(release()),'firmware':raw(release(1,'altmugen-0.1.0-lighting.4'))}
        def read(source):
            calls.append(source)
            if not gate.wait(5):raise TimeoutError()
            value=replies[source]
            if isinstance(value,Exception):raise value
            return value
        feed=NewsController(app,cache_path=d/'release-news.json',clock=lambda:now[0],read=read,open_url=lambda url:opened.append(url) or True)
        updater=UpdateController(app,prefs_path=d/'update-prefs.json',version='2.2.2',read=lambda:b'{"tag_name":"v2.2.2","draft":false,"prerelease":false}')
        bridge=Bridge(prefs_path=d/'prefs.json',reader=OfflineReader())
        firmware=OfflineFirmware(terminal_state_dir=d/'active');firmware.bind_bridge(bridge)
        engine=QQmlApplicationEngine();i18n=I18n(app)
        for name,value in [('bridge',bridge),('firmwareController',firmware),('i18n',i18n),('applicationUpdater',updater),('releaseNews',feed)]:
            engine.rootContext().setContextProperty(name,value)
        engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
        assert engine.rootObjects(); w=engine.rootObjects()[0];assert isinstance(w,QQuickWindow);w.show();QTest.qWait(170)
        def visual(item,name):
            if item.objectName()==name:return item
            for child in item.childItems():
                result=visual(child,name)
                if result:return result
            return None
        def find(name):return visual(w.contentItem(),name)
        def click(name):
            item=find(name);assert item and item.property('enabled'),name
            assert QMetaObject.invokeMethod(item,'clicked')
            QTest.qWait(100)
        def wait(predicate,seconds=4):
            deadline=time.monotonic()+seconds
            while not predicate() and time.monotonic()<deadline:QTest.qWait(20)
            assert predicate()
            QTest.qWait(150)
        def go(page):
            assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',page));QTest.qWait(300)
        def check_footer(lang,unread):
            gear,bell,footer,about=(find(name) for name in ('navButton9','navButton10','sidebarFooter','navButton3'))
            assert gear.isVisible() and bell.isVisible() and about.isVisible()
            assert gear.parentItem() is footer and bell.parentItem() is footer
            assert gear.activeFocusOnTab() and bell.activeFocusOnTab()
            g=gear.mapToScene(gear.boundingRect().topLeft())
            b=bell.mapToScene(bell.boundingRect().topLeft())
            a=about.mapToScene(about.boundingRect().bottomLeft())
            assert a.y() < g.y() and abs(g.y()-b.y()) < 1
            assert abs(g.x()+gear.width()+6-b.x()) < 1
            assert w.height()-25 < b.y()+bell.height() <= w.height()
            assert gear.width()>=32 and gear.height()>=32 and bell.width()>=32 and bell.height()>=32
            assert 0 < b.x()+bell.width() < 224
            assert QAccessible.queryAccessibleInterface(gear).text(QAccessible.Text.Name)==('Настройки' if lang=='ru' else 'Settings')
            expected='Что нового' if lang=='ru' else "What's new"
            if unread:
                expected+=' · '+('Непрочитанные новости' if lang=='ru' else 'Unread news')
            assert QAccessible.queryAccessibleInterface(bell).text(QAccessible.Text.Name)==expected
            assert find('newsUnreadDot').isVisible()==unread
        def mouse_click(name):
            item=find(name)
            assert item.isVisible() and item.property('enabled')
            point=item.mapToScene(item.boundingRect().center())
            QTest.mouseClick(w,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(round(point.x()),round(point.y())))
            QTest.qWait(260)
        assert not calls and find('navButton10') and not find('newsUnreadDot').isVisible()
        check_footer('ru',False)
        feed.checkAtStartup(True);wait(lambda:feed.busy and len(calls)==2)
        # Navigating the genuine QML window while both mocked public calls wait.
        go(10);assert find('releaseNewsPage').isVisible()
        gate.set();wait(lambda:not feed.busy)
        assert len(feed.entries)==2 and not find('newsUnreadDot').isVisible()
        # New app + fork release with clearly marked languages, and a malicious
        # link/image as release body text. Nothing opens or loads implicitly.
        now[0]+=news.FRESH_SECONDS+1
        bilingual='## English\nNew controls for profiles.\n## Русский\nНовые настройки профилей.'
        app_new=release(2,'v2.2.3',date='2026-12-26T12:00:00Z',body=bilingual,html_url='https://invalid.example')
        fw_new=release(2,'altmugen-0.2.0',date='2026-12-27T12:00:00Z',body='<img src="https://invalid.example/image.png"> Firmware release notes only.')
        fw_new['prerelease']=True
        replies['app']=raw(app_new,release());replies['firmware']=raw(fw_new,release(1,'altmugen-0.1.0-lighting.4'))
        click('newsRefreshButton');wait(lambda:not feed.busy and feed.unreadCount==2)
        assert find('newsUnreadDot').isVisible() and not opened
        go(0);assert find('newsUnreadDot').isVisible()
        mouse_click('navButton10');assert find('releaseNewsPage').isVisible() and feed.unreadCount==2
        assert find('navButton10').property('active')
        for width,height in ((1000,660),(1280,840),(1920,1080)):
            w.setWidth(width);w.setHeight(height);QTest.qWait(200)
            for lang in ('ru','en'):
                bridge.setLanguage(lang);QTest.qWait(180)
                check_footer(lang,True)
                assert w.grabWindow().save(str(out/f'news-{width}-{lang}.png'))
        # Extra sidebar rows fit at the minimum window with advanced controls on.
        bridge.setExperimental(True);w.setWidth(1000);w.setHeight(660);QTest.qWait(220)
        check_footer('en',True)
        assert w.grabWindow().save(str(out/'news-1000-advanced.png'))
        bridge.setLanguage('ru');QTest.qWait(140)
        click('newsRead_app:2');wait(lambda:feed.unreadCount==1)
        card=find('newsEntry_app:2');assert card.property('expanded') and 'Новые настройки' in card.property('bodyText')
        bridge.setLanguage('en');QTest.qWait(180)
        assert 'New controls for profiles.' in find('newsEntry_app:2').property('bodyText')
        assert w.grabWindow().save(str(out/'news-detail-en.png'))
        click('newsOpen_app:2');assert opened==['https://github.com/'+news.REPOS['app']+'/releases/tag/v2.2.3']
        # Cached feed stays visible without a stale 'new' dot on offline error.
        now[0]+=news.FRESH_SECONDS+1
        replies['app']=OSError('offline');replies['firmware']=TimeoutError('offline')
        click('newsRefreshButton');wait(lambda:not feed.busy)
        assert len(feed.entries)==4 and feed.hasUnread and feed.unreadCount==0 and not find('newsUnreadDot').isVisible()
        assert feed.sourceStates['firmware']['status']=='cached'
        assert w.grabWindow().save(str(out/'news-offline-en.png'))
        replies['app']=raw(app_new,release());replies['firmware']=raw(fw_new,release(1,'altmugen-0.1.0-lighting.4'))
        click('newsRefreshButton');wait(lambda:not feed.busy and feed.unreadCount==1)
        click('newsRead_firmware:2');wait(lambda:feed.unreadCount==0)
        assert 'Firmware release notes only.' in find('newsEntry_firmware:2').property('bodyText') and 'invalid.example' not in find('newsEntry_firmware:2').property('bodyText') and not find('newsUnreadDot').isVisible()
        assert len(opened)==1
        check_footer('en',False)
        find('navButton9').forceActiveFocus(Qt.FocusReason.TabFocusReason);QTest.qWait(70)
        assert find('navButton9').hasActiveFocus()
        QTest.keyClick(w,Qt.Key.Key_Space);QTest.qWait(260)
        assert find('applicationCheckUpdates').isVisible() and find('navButton9').property('active') and not find('navButton10').property('active')
        find('navButton10').forceActiveFocus(Qt.FocusReason.TabFocusReason);QTest.qWait(70)
        assert find('navButton10').hasActiveFocus()
        QTest.keyClick(w,Qt.Key.Key_Space);QTest.qWait(260)
        assert find('releaseNewsPage').isVisible()
        mouse_click('navButton9');assert find('applicationCheckUpdates').isVisible()
        click('applicationCheckUpdates');wait(lambda:updater.status=='current')
        w.close();shiboken6.delete(engine)
    print('PASS: actual Main.qml + NewsPage, nonblocking two-source feed, first-run baseline, unread bell/navigation/read, gear and keyboard focus, RU/EN, fixed footer geometry at compact widths, safe links, offline cache/retry, manual update unchanged; no hardware or network.')
if __name__=='__main__':main(sys.argv[1])
