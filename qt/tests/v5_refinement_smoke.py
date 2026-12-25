"""Actual QML + Bridge, responsive lighting/tester, controlled offline fixture."""
import os,sys,tempfile
from pathlib import Path
import shiboken6
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QMetaObject,Q_ARG,QUrl,QPointF
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow,QQuickItem
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from vader5qt.bridge import Bridge
from vader5qt import service
from vader5qt.i18n import I18n
from ux_smoke import OfflineReader,OfflineFirmware
import synthetic

def main(output):
 output=Path(output);output.mkdir(parents=True,exist_ok=True)
 app=QGuiApplication([])
 with tempfile.TemporaryDirectory() as d:
  bridge=Bridge(prefs_path=Path(d)/'prefs.json',reader=OfflineReader())
  firmware=OfflineFirmware(terminal_state_dir=Path(d)/'active')
  firmware.bind_bridge(bridge)
  bridge.setExperimental(True)
  transport=synthetic.FakeGpa6Transport(synthetic.make_blocks(include_kind10=True,include_kind11=True))
  bridge._on_read_finished({'ok':True,'snapshot':service.read_device_snapshot(receiver_factory=synthetic.session_factory(transport))})
  engine=QQmlApplicationEngine()
  i18n=I18n(app)
  for n,v in [('bridge',bridge),('firmwareController',firmware),('i18n',i18n)]:
   engine.rootContext().setContextProperty(n,v)
  engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1]/'qml'/'Main.qml')))
  w=engine.rootObjects()[0];assert isinstance(w,QQuickWindow);w.show()
  def go(page):
   assert QMetaObject.invokeMethod(w,'navigate',Q_ARG('QVariant',page));QTest.qWait(290)
  def visual(item,name):
   if item.objectName()==name:return item
   for c in item.childItems():
    r=visual(c,name)
    if r:return r
   return None
  def right(item):return item.mapToScene(QPointF(item.width(),0)).x()
  def bottom(item):return item.mapToScene(QPointF(0,item.height())).y()
  for width,height in [(1280,840),(1920,1080),(1000,660)]:
   w.setWidth(width);w.setHeight(height);QTest.qWait(250)
   for lang in ('ru','en'):
    bridge.setLanguage(lang);QTest.qWait(120)
    bridge.selectMode('ours_static_neon');go(1)
    rail=w.findChild(QQuickItem,'lightingEffectRail')
    assert rail and rail.isVisible()==(width>=1280)
    channel=w.findChild(QQuickItem,'lightingChannelColor')
    assert channel and channel.isVisible()
    # Real binding: alter exactly channel 4 of existing frame or LTCF background.
    bar=visual(w.contentItem(),'previewChannel3');assert bar
    # Invoke selectable PreviewBar signal directly (no on-device I/O).
    parent=bar.parentItem().parentItem()
    assert QMetaObject.invokeMethod(parent,'channelSelected',Q_ARG(int,3))
    QTest.qWait(100)
    before=list(bridge.draft['frames'][bridge.draft['frameIndex']]) if bridge.draft['selectedKind']=='standard' else list(bridge.ltcDraft['background'])
    assert QMetaObject.invokeMethod(channel,'edited',Q_ARG(str,'#28b6fe'))
    QTest.qWait(130)
    after=list(bridge.draft['frames'][bridge.draft['frameIndex']]) if bridge.draft['selectedKind']=='standard' else list(bridge.ltcDraft['background'])
    assert after[3]=='#28b6fe' and all(before[i]==after[i] for i in range(10) if i!=3),(before,after)
    assert w.grabWindow().save(str(output/f'lighting-{width}-{lang}.png'))
    bridge.selectMode('stock_solid');QTest.qWait(120);assert not channel.isVisible()
    bridge.selectMode('ours_frames_wave');QTest.qWait(120);assert channel.isVisible()
    assert w.grabWindow().save(str(output/f'animation-{width}-{lang}.png'))
    go(4)
    bridge._tester_buttons=['a','m1','lt'];bridge._tester_axes=[.34,-.42,-.22,.16,.42,.18]
    bridge.testerChanged.emit();QTest.qWait(120)
    diagram=w.findChild(QQuickItem,'testerDiagramPanel');sticks=w.findChild(QQuickItem,'testerStickPanel');motion=w.findChild(QQuickItem,'testerMotionPanel')
    assert diagram and sticks and motion
    assert max(map(right,[diagram,sticks,motion]))<=width-12
    if width>=1280:
     assert abs(diagram.mapToScene(QPointF()).y()-sticks.mapToScene(QPointF()).y())<=2
     assert right(diagram)<=sticks.mapToScene(QPointF()).x()+2
     assert bottom(motion)<=height-28, (width,height,bottom(motion))
    assert diagram.width()<=760 and sticks.width()<=380, (diagram.width(),sticks.width())
    assert w.grabWindow().save(str(output/f'tester-{width}-{lang}.png'))
  catalog=bridge.mappingCatalog
  assert [row['label'] for row in catalog['sources']]==['A','B','X','Y','LB','RB','Select','Start','LS','RS','D-pad ↑','D-pad ↓','D-pad ←','D-pad →','C','Z','M1','M2','M3','M4','M5','M6','LT','RT']
  keys={row['label']:row['id'] for row in catalog['keys']}
  assert {key:keys[key] for key in ('W','A','S','D')}=={'W':26,'A':4,'S':22,'D':7}
  assert not transport.writes and not transport.saves
  w.close();shiboken6.delete(engine)
 print('PASS: responsive actual QML 1000/1280/1920 RU/EN; real channel edits, no writes, compact tester.')
if __name__=='__main__':main(sys.argv[1])
