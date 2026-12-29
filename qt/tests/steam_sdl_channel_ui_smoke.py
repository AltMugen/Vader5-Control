"""Actual Overview QML retirement/restore lifecycle, both platforms simulated."""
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
from vader5qt import steam_sdl_channel as channel
from test_steam_sdl_channel import Publisher
from test_steam_sdl_fix import SteamFixture
from test_steam_sdl_windows import WindowsFixture
from ux_smoke import OfflineReader,OfflineFirmware

app=QGuiApplication([])
with tempfile.TemporaryDirectory() as keydir:
    publisher=Publisher(keydir)
    for platform,system in (('linux-x86_64','linux'),('windows-x64','win32')):
        with tempfile.TemporaryDirectory() as root:
            publisher.assets.clear();publisher.reads.clear()
            p=Path(root)
            f=SteamFixture(root) if system=='linux' else WindowsFixture(root)
            facade=channel.ChannelSteamFix(platform,channel.Catalog(p/'channel',n=publisher.n,read=publisher.read),bundled=f.fix)
            b=Bridge(prefs_path=p/'prefs.json',reader=OfflineReader(),steam_fix=facade)
            fw=OfflineFirmware(terminal_state_dir=p/'active');fw.bind_bridge(b)
            i18n=I18n(app);eng=QQmlApplicationEngine()
            for key,val in (('bridge',b),('firmwareController',fw),('i18n',i18n)):eng.rootContext().setContextProperty(key,val)
            eng.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
            w=eng.rootObjects()[0];assert isinstance(w,QQuickWindow);w.resize(1100,700);w.show();b.setReducedMotion(True)
            def wait():
                end=time.monotonic()+5
                while (b.busy or b.steamFix['busy']) and time.monotonic()<end:app.processEvents();time.sleep(.005)
                assert not b.busy and not b.steamFix['busy']
                for _ in range(10):app.processEvents();time.sleep(.015)
            def item(name):return w.findChild(QQuickItem,name)
            with mock.patch('vader5qt.bridge.sys.platform',system):
                b.steamFixChanged.emit();wait()
                card=item('steamSdlFixCard');check=item('steamSdlCheck');install=item('steamSdlInstall');restore=item('steamSdlRestore')
                assert card.isVisible() and check.isVisible() and not install.isVisible()
                b.startupSteamFix(False);wait()
                assert install.isVisible() and not restore.isVisible()
                assert publisher.reads==[]
                QMetaObject.invokeMethod(install,'clicked');wait();assert restore.isVisible()
                publisher.send(1)   # signed retire both
                QMetaObject.invokeMethod(check,'clicked');wait()
                assert card.isVisible() and restore.isVisible() and not install.isVisible()
                b.setLanguage('en');wait();assert restore.property('text')=='Restore stock SDL'
                QMetaObject.invokeMethod(restore,'clicked');wait()
                assert not card.isVisible() and not restore.isVisible()
            w.close();b.shutdown();shiboken6.delete(eng)
            print('PASS',platform,'Overview startup, explicit install, signed retirement, restore then hide')
