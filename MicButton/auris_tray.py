"""AURIS Quick Toggle for Windows. Settings disappear into the tray on close."""
from pathlib import Path
import json, os, sys, re, time
from PySide6.QtCore import Qt, QProcess, QTimer, QLockFile, QSize, QRectF
from PySide6.QtGui import QColor,QFont,QIcon,QPainter,QPixmap,QLinearGradient,QPen
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QPushButton,QCheckBox,QSystemTrayIcon,QMenu,QMessageBox)
HERE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LOCALAPPDATA',str(HERE)))/'AurisQuick'
DATA.mkdir(parents=True,exist_ok=True)
CONFIG=DATA/'settings.json'
OFF='off'
# A microphone glyph that stays legible at tray-icon sizes.
def micglyph(p, rect, col, mute=False):
    p.save()
    p.translate(rect.left(),rect.top())
    p.scale(rect.width()/24.,rect.height()/24.)
    p.setPen(Qt.NoPen);p.setBrush(col)
    p.drawRoundedRect(QRectF(8.25,1.5,7.5,13.5),3.75,3.75)
    def pen(c,w):
        p.setPen(QPen(c,w,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    pen(col,2.2)
    p.drawArc(QRectF(4.5,3.2,15,15),180*16,180*16)
    p.drawLine(12,19,12,22);p.drawLine(8,22,16,22)
    if mute:
        pen(QColor('#15172a'),4.6);p.drawLine(3,3,21,21)
        pen(col,2.2);p.drawLine(3,3,21,21)
    p.restore()

def mark(mode):
    active = mode in ('waiting', 'listening', 'paused')
    color = '#00E676' if active else '#FF303F'

    if mode == 'starting':
        color = '#FFD740'
    elif mode == 'brand':
        color = '#A855F7'

    p = QPixmap(96, 96)
    p.fill(Qt.transparent)

    q = QPainter(p)
    q.setRenderHint(QPainter.Antialiasing)

    q.setPen(Qt.NoPen)
    q.setBrush(QColor(color))
    q.drawEllipse(QRectF(0, 0, 96, 96))

    ink = QColor('#071A10' if active else '#FFFFFF')

    q.setBrush(ink)
    q.drawRoundedRect(QRectF(35, 13, 26, 43), 13, 13)

    q.setBrush(Qt.NoBrush)
    q.setPen(QPen(ink, 8, Qt.SolidLine, Qt.RoundCap))

    q.drawArc(QRectF(23, 22, 50, 46), 2880, 2880)
    q.drawLine(48, 68, 48, 80)
    q.drawLine(33, 80, 63, 80)

    if mode in ('off', 'error'):
        q.setPen(QPen(QColor(color), 15, Qt.SolidLine, Qt.RoundCap))
        q.drawLine(20, 20, 76, 76)
        q.setPen(QPen(ink, 8, Qt.SolidLine, Qt.RoundCap))
        q.drawLine(20, 20, 76, 76)

    q.end()
    return QIcon(p)

tones={'brand':'#c8acff','off':'#d3cbf4','starting':'#ffda7a','waiting':'#8bd1ff',
       'listening':'#6cf5b3','paused':'#f4afff','error':'#ff878b'}
class MicButton(QWidget):
    """Always visible even if Explorer puts the tray icon in overflow."""
    def __init__(self,panel):
        super().__init__(None,Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.panel=panel
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(135,33)
        self.setCursor(Qt.PointingHandCursor)
        self.down=None
        self.drag=False
        self.home()
    def home(self,*_):
        rect=QApplication.primaryScreen().availableGeometry()
        self.move(rect.right()-self.width()-10,rect.bottom()-self.height()-8)
    def show_button(self):
        self.show();self.raise_()
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.down=e.globalPosition().toPoint()
            self.origin=self.pos()
            self.drag=False
    def mouseMoveEvent(self,e):
        if self.down is None:return
        g=e.globalPosition().toPoint()
        delta=g-self.down
        if not self.drag and delta.manhattanLength()<QApplication.startDragDistance():return
        self.drag=True
        r=(QApplication.screenAt(g) or QApplication.primaryScreen()).availableGeometry()
        at=self.origin+delta
        self.move(max(r.left(),min(r.right()-self.width()+1,at.x())),
                  max(r.top(),min(r.bottom()-self.height()+1,at.y())))
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton and self.down is not None:
            self.down=None
            if not self.drag and self.rect().contains(e.position().toPoint()):self.panel.quick()
    def contextMenuEvent(self,e):
        self.panel.menu.popup(e.globalPos())
    def closeEvent(self,e):
        e.ignore()
        if QSystemTrayIcon.isSystemTrayAvailable():self.hide()
        else:self.panel.menu.popup(self.mapToGlobal(self.rect().center()))
    def paintEvent(self, e):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)

        m = self.panel.mode
        on = m in ('listening', 'waiting', 'paused')
        starting = m == 'starting' or self.panel.stopping

        tone = QColor('#38F5A0' if on else '#FF626D')
        bg = QColor('#19392D' if on else '#352329')

        if starting:
            tone = QColor('#FFD740')

        q.setBrush(bg)
        q.setPen(QPen(tone, 1.2))
        q.drawRoundedRect(QRectF(1, 1, 133, 31), 8, 8)

        micglyph(q, QRectF(8, 5, 23, 23), tone, not on)

        font = QFont('Segoe UI')
        font.setPixelSize(13)
        font.setBold(True)

        q.setFont(font)
        q.setPen(QColor('#FFFFFF'))
        q.drawText(QRectF(35, 0, 53, 33), Qt.AlignCenter, 'AURIS')

        font.setPixelSize(11)
        q.setFont(font)
        q.setPen(tone)

        status = '...' if starting else ('ON' if on else 'OFF')
        q.drawText(QRectF(93, 0, 34, 33), Qt.AlignCenter, status)

        q.end()
    def enterEvent(self,e):self.update()
    def leaveEvent(self,e):self.update()

def startup(enabled):
    if sys.platform!='win32':return
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
        if enabled:
            python=Path(sys.executable).with_name('pythonw.exe')
            winreg.SetValueEx(key,'AurisQuick',0,winreg.REG_SZ,f'"{python}" "{HERE / "auris_tray.py"}" --background')
        else:
            try:winreg.DeleteValue(key,'AurisQuick')
            except FileNotFoundError:pass

class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('AURIS Mic  |  Name and settings')
        self.setWindowIcon(mark('brand'))
        self.setFixedWidth(472);self.setMinimumHeight(600)
        self.setStyleSheet("""
        QWidget{background:#0c0c19;color:#f4f3ff;font:14px 'Segoe UI','DejaVu Sans'}
        QLabel#brand{font-size:19px;font-weight:700;letter-spacing:3px}
        QLabel#heading{font-size:26px;font-weight:600;letter-spacing:-0.7px}
        QLabel#copy{color:#b7b7d1;font-size:14px}
        QLabel#status{border-radius:13px;background:#1b1b32;color:#d7ceff;padding:12px}
        QLabel#label{font-size:14px;font-weight:600}
        QLineEdit{background:#18192c;border-radius:10px;border:1px solid #3a3b56;padding:12px;color:white;font-size:16px}
        QLineEdit:focus{border-color:#ab95ff}
        QPushButton{border:1px solid #43435e;padding:12px 14px;border-radius:12px;font-weight:600;color:#deddfc}
        QPushButton:hover{background:#212139}
        QPushButton#primary{background:#bca6ff;color:#170e2b;border:none}
        QPushButton#primary:hover{background:#d2c3ff}
        QPushButton:disabled{color:#888599}
        QCheckBox{spacing:9px;color:#cccce2;padding:5px 0}
        QCheckBox::indicator{width:17px;height:17px;border:1px solid #615a8b;border-radius:5px;background:#171729}
        QCheckBox::indicator:checked{background:#bca6ff;border:3px solid #513e77;width:13px;height:13px}
        """)
        self.cfg={}
        try:
            saved=json.loads(CONFIG.read_text(encoding='utf8'))
            if saved.get('name') and 'sound' in saved:self.cfg=saved
        except (OSError,ValueError,AttributeError):pass
        self.proc=None;self.mode=OFF;self.stopping=False;self.exiting=False;self.lastClick=0
        box=QVBoxLayout(self);box.setContentsMargins(28,27,28,26);box.setSpacing(10)
        def label(text,ident,layout=box):
            item=QLabel(text);item.setObjectName(ident);item.setWordWrap(True);item.setTextFormat(Qt.PlainText)
            layout.addWidget(item);return item
        logo=QHBoxLayout();box.addLayout(logo)
        emblem=QLabel();emblem.setPixmap(mark('brand').pixmap(38,38));logo.addWidget(emblem)
        label('AURIS','brand',logo);logo.addStretch()
        self.chip=label('OFF','label',logo)
        box.addSpacing(4)
        label('Which name should I hear?','heading')
        label('Pause music when someone says your name. Resume after two quiet seconds.','copy')
        box.addSpacing(6)
        label('Your name','label')
        self.name=QLineEdit(self.cfg.get('name',''));self.name.setPlaceholderText('e.g. Oishi');self.name.setMaxLength(32)
        box.addWidget(self.name)
        label('Pronunciation in English letters  (optional)','label')
        self.sound=QLineEdit(self.cfg.get('sound',''));self.sound.setPlaceholderText('e.g. Oy shee');self.sound.setMaxLength(36);box.addWidget(self.sound)
        self.login=QCheckBox('Open AURIS at sign-in with listening off')
        self.login.setChecked(self.cfg.get('login',False));box.addWidget(self.login)
        self.detail=label('','status');self.detail.setFixedHeight(76)
        box.addSpacing(4);self.detail.setAccessibleName('Listening status')
        btns=QHBoxLayout();box.addLayout(btns)
        self.savebtn=QPushButton('Save && hide');self.savebtn.clicked.connect(self.save)
        self.power=QPushButton('Save and turn on');self.power.setObjectName('primary');self.power.clicked.connect(self.toggle)
        btns.addWidget(self.savebtn);btns.addWidget(self.power,1)
        box.addSpacing(3)
        label('Click the AURIS button above the clock to switch on or off. Drag to move it. Right-click for options.','copy')
        self.button=MicButton(self)
        self.tray=QSystemTrayIcon(mark(OFF),self)
        self.menu=QMenu()
        self.powerAction=self.menu.addAction('Turn on',self.quick)
        self.menu.addAction('Name and settings',self.reveal)
        self.menu.addAction('Move button back near clock',self.reset_button)
        self.floatAction=self.menu.addAction('Hide floating button',self.show_hide)
        self.menu.aboutToShow.connect(self.menu_labels)
        self.menu.addSeparator()
        self.menu.addAction('Quit AURIS',self.quit_app)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.activated)
        self.tray.show()
        self.button.show_button()
        QApplication.primaryScreen().availableGeometryChanged.connect(self.button.home)
        QApplication.instance().primaryScreenChanged.connect(self.button.home)
        self.set_state(OFF,'Microphone off. Your name stays on this PC.')
        self.poll=QTimer(self);self.poll.timeout.connect(self.check_open);self.poll.start(600)
        self.name.returnPressed.connect(self.toggle);self.sound.returnPressed.connect(self.toggle)
    def reset_button(self):
        self.button.home()
        self.button.show_button()
    def show_hide(self):
        if self.button.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.button.hide()
        else:self.reset_button()
    def menu_labels(self):
        self.floatAction.setText('Hide floating button' if self.button.isVisible() else 'Show floating button')
        self.floatAction.setEnabled(QSystemTrayIcon.isSystemTrayAvailable() or not self.button.isVisible())
    def check_open(self):
        f=DATA/'open'
        if f.exists():
            f.unlink(missing_ok=True)
            self.reset_button()
            (DATA/'mic-ready').touch()
    def reveal(self):
        self.showNormal();self.raise_();self.activateWindow()
    def closeEvent(self,e):
        if self.exiting:e.accept();return
        e.ignore();self.hide()
        if not self.cfg:self.tray.showMessage('AURIS','Click the tray icon to set your name.')
    def set_state(self,mode,msg):
        self.mode=mode
        self.detail.setText(msg)
        self.chip.setText({'listening':'ON','paused':'PAUSED','waiting':'READY','starting':'STARTING','off':'OFF','error':'OFF'}[mode])
        self.chip.setStyleSheet('color:'+dict(off='#b0b3c6',error='#ff9388',listening='#6bedbb',waiting='#92caff',starting='#f4cf84',paused='#eab1fc')[mode])
        self.tray.setIcon(mark(mode))
        tip='AURIS | '+self.chip.text()+' | '+msg
        self.button.setToolTip(tip+'\nClick to toggle. Right-click for options.')
        self.button.setAccessibleName(tip)
        self.button.update()
        self.tray.setToolTip(('AURIS | '+self.chip.text()+' | '+msg)[:120])
        busy=self.proc is not None
        self.powerAction.setText('Turn off' if busy else 'Turn on')
        self.power.setText('Turn off' if busy else 'Save and turn on')
        for widget in (self.name,self.sound,self.login):widget.setEnabled(not busy)
        self.savebtn.setText('Hide' if busy else 'Save && hide')
    def commit(self):
        name=' '.join(self.name.text().split())
        sound=' '.join(self.sound.text().split())
        if not (2<=sum(s.isalpha() for s in name)<=32) or any(not (s.isalpha() or s in " -'" or 0x900<=ord(s)<0xa00) for s in name):
            self.detail.setText('Enter a name with at least two letters.');return False
        if sound and (not re.fullmatch("[a-zA-Z -]+",sound) or sum(s.isalpha() for s in sound)<2):
            self.detail.setText('Use English letters for the pronunciation.');return False
        if not name.isascii() and not sound and not any(0x900<=ord(s)<0xa00 for s in name):
            self.detail.setText('Add the pronunciation in English letters.');return False
        cfg=dict(name=name,sound=sound,login=self.login.isChecked())
        try:
            if cfg.get('login')!=self.cfg.get('login',False):startup(cfg['login'])
            f=CONFIG.with_suffix('.tmp');f.write_text(json.dumps(cfg),encoding='utf8');f.replace(CONFIG)
            if name!=self.cfg.get('name') or sound!=self.cfg.get('sound'):
                (DATA/'profile.npz').unlink(missing_ok=True)
        except OSError as exc:
            self.detail.setText(str(exc));return False
        self.cfg=cfg
        return True
    def save(self):
        if self.proc or self.commit():self.hide()
    def toggle(self):
        if self.proc:self.shutdown()
        elif self.commit():
            self.hide()
            self.start()
    def quick(self):
        if self.proc:self.shutdown()
        elif not self.cfg:self.reveal()
        else:self.start()
    def activated(self,reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger and time.monotonic()-self.lastClick>.42:
            self.lastClick=time.monotonic()
            self.quick()
    def start(self):
        if self.proc or not self.cfg:return
        self.stopping=False
        proc=QProcess(self);self.proc=proc
        proc.setWorkingDirectory(str(HERE))
        self.child_error=''
        proc.readyReadStandardOutput.connect(self.read)
        proc.readyReadStandardError.connect(self.read_error)
        proc.finished.connect(self.finished)
        proc.errorOccurred.connect(self.process_error)
        proc.started.connect(self.send_settings)
        self.set_state('starting','Preparing the detector. You can close this window.')
        python=Path(sys.executable)
        if python.name.lower()=='pythonw.exe':python=python.with_name('python.exe')
        proc.start(str(python),['-u',str(HERE/'listener.py')])
    def send_settings(self):
        if self.proc and not self.stopping:self.proc.write((json.dumps(self.cfg)+'\n').encode())
    def read(self):
        while self.proc and self.proc.canReadLine():
            line=bytes(self.proc.readLine())
            if self.stopping:continue
            try:
                v=json.loads(line)
                self.set_state(v['mode'],v['msg'])
            except (KeyError,ValueError):continue
    def read_error(self):
        if self.proc:self.child_error=(self.child_error+bytes(self.proc.readAllStandardError()).decode(errors='replace'))[-800:]
    def process_error(self,error):
        if error==QProcess.ProcessError.FailedToStart:self.finished(1,None)
    def finished(self,code,status):
        if not self.proc:return
        self.read();self.read_error()
        self.proc.deleteLater();self.proc=None
        if not self.stopping and (code!=0 or self.mode=='error'):
            msg=self.detail.text() if self.mode=='error' else (self.child_error.strip().splitlines() or ['Could not start the listener. Check your microphone and setup.'])[-1]
            self.set_state('error',msg[:210])
            self.reveal()
        else:self.set_state(OFF,'Microphone off. Resume manually if the music is paused.')
        self.stopping=False
        if self.exiting:QApplication.quit()
    def shutdown(self):
        if not self.proc or self.stopping:return
        self.stopping=True
        self.detail.setText('Switching off...')
        self.button.update()
        p=self.proc
        p.closeWriteChannel()
        QTimer.singleShot(1700,lambda:p.kill() if self.proc is p else None)
    def quit_app(self):
        self.exiting=True;self.tray.hide();self.button.hide()
        if self.proc:self.shutdown()
        else:QApplication.quit()

def main():
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AURIS.MicToggle.1')
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName('AURIS')
    app.setStyle('Fusion')
    if '--icon' in sys.argv:
        mark('brand').pixmap(96,96).save(str(HERE/'auris-mic.ico'),'ICO')
        return
    lock=QLockFile(str(DATA/'session.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if '--ready' in sys.argv:(DATA/'mic-ready').unlink(missing_ok=True)
        (DATA/'open').touch()
        if '--ready' in sys.argv:
            for _ in range(35):
                if (DATA/'mic-ready').exists():
                    Path(sys.argv[sys.argv.index('--ready')+1]).write_text('visible')
                    break
                time.sleep(.1)
        return
    panel=Panel()
    # The compact control is the entire launch screen, even on first use.
    if '--ready' in sys.argv:
        ready=Path(sys.argv[sys.argv.index('--ready')+1])
        QTimer.singleShot(250,lambda:ready.write_text('visible') if panel.button.isVisible() else None)
    if panel.cfg.get('login'):
        try:startup(True)
        except OSError:panel.tray.showMessage('AURIS','Could not update the sign-in shortcut.')
    app.exec()
    if panel.proc:
        p=panel.proc;p.closeWriteChannel()
        if not p.waitForFinished(1200):p.kill();p.waitForFinished(1500)
    lock.unlock()
if __name__=='__main__':main()

