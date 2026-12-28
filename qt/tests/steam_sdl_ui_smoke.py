"""Real Overview UI, isolated native Steam fixture, no real launch/config."""
from pathlib import Path
import os,sys,tempfile,time
from unittest import mock
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
import shiboken6
from vader5qt.bridge import Bridge
from vader5qt.i18n import I18n
from test_steam_sdl_fix import SteamFixture
from ux_smoke import OfflineReader,OfflineFirmware

app=QGuiApplication([])
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as root:
    f=SteamFixture(root);p=Path(root)
    b=Bridge(prefs_path=p/'prefs.json',reader=OfflineReader(),steam_fix=f.fix)
    fw=OfflineFirmware(terminal_state_dir=p/'active');fw.bind_bridge(b)
    i18n=I18n(app);eng=QQmlApplicationEngine()
    for key,val in (('bridge',b),('firmwareController',fw),('i18n',i18n)):eng.rootContext().setContextProperty(key,val)
    eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
    w=eng.rootObjects()[0];assert isinstance(w,QQuickWindow);w.resize(1000,660);w.show();b.setReducedMotion(True)
    def wait():
        end=time.monotonic()+5
        while b.busy and time.monotonic()<end:app.processEvents();time.sleep(.005)
        assert not b.busy
        for _ in range(10):app.processEvents();time.sleep(.015)
    def item(name):return w.findChild(QQuickItem,name)
    wait();check=item('steamSdlCheck');install=item('steamSdlInstall');restore=item('steamSdlRestore');card=item('steamSdlFixCard')
    assert card and card.isVisible() and check.isVisible() and not install.isVisible() and not restore.isVisible()
    assert not f.fix.state.exists();assert QMetaObject.invokeMethod(check,'clicked');wait();assert install.isVisible() and install.property('enabled');assert not f.fix.state.exists()
    assert QMetaObject.invokeMethod(install,'clicked');wait();assert restore.isVisible() and restore.property('enabled') and not install.isVisible();assert f.fix.launcher.is_file()
    for language,width in [('ru',1000),('en',1200)]:
        b.setLanguage(language);w.resize(width,660);wait();scroll=item('overviewScroll').property('contentItem');scroll.setProperty('contentY',max(0,card.y()-80));wait();assert w.grabWindow().save(str(out/('steam-'+language+'.png')))
    with mock.patch('vader5qt.bridge.sys.platform','win32'):
        b.steamFixChanged.emit();wait();assert not card.isVisible()
    b.steamFixChanged.emit();wait();assert card.isVisible();assert QMetaObject.invokeMethod(restore,'clicked');wait();assert not f.fix.launcher.exists() and not restore.isVisible() and install.isVisible()
    w.close();b.shutdown();shiboken6.delete(eng)
print('PASS Overview Steam SDL check/install/restore in isolated root, RU/EN and hidden Windows UI.')
