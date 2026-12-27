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
def mark(mode):
    p=QPixmap(96,96);p.fill(Qt.transparent)
    q=QPainter(p);q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor('#14162d'))
    q.drawRoundedRect(QRectF(0,0,96,96),25,25)
    grad=QLinearGradient(10,0,84,0)
    colors={'off':['#818698','#b7bbc9'],'starting':['#fde99c','#ffc44c'],'waiting':['#86deff','#678dff'],'listening':['#76ffce','#24dc9d'],'paused':['#f7a5dd','#af81ff'],'error':['#ffbdab','#ff5866'],'brand':['#7fdcff','#d184ff']}
    lo,hi=colors.get(mode,colors['off'])
    grad.setColorAt(0,QColor(lo));grad.setColorAt(1,QColor(hi))
    q.setBrush(grad)
    for i,h in enumerate([24,48,73,43,26]):q.drawRoundedRect(QRectF(10+i*16,48-h/2,11,h),5.5,5.5)
    q.end()
    return QIcon(p)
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
        self.setWindowTitle('AURIS  |  Quick Toggle')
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
        label('Closing this window keeps AURIS in the tray. Click its icon to toggle. Right-click for settings or quit.','copy')
        self.tray=QSystemTrayIcon(mark(OFF),self)
        self.menu=QMenu()
        self.powerAction=self.menu.addAction('Turn on',self.quick)
        self.menu.addAction('Name and settings',self.reveal)
        self.menu.addSeparator()
        self.menu.addAction('Quit AURIS',self.quit_app)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.activated)
        self.tray.show()
        self.set_state(OFF,'Microphone off. Your name stays on this PC.')
        self.poll=QTimer(self);self.poll.timeout.connect(self.check_open);self.poll.start(600)
        self.name.returnPressed.connect(self.toggle);self.sound.returnPressed.connect(self.toggle)
    def check_open(self):
        f=DATA/'open'
        if f.exists():
            f.unlink(missing_ok=True)
            self.reveal()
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
        elif self.commit():self.start()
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
        p=self.proc
        p.closeWriteChannel()
        QTimer.singleShot(1700,lambda:p.kill() if self.proc is p else None)
    def quit_app(self):
        self.exiting=True;self.tray.hide()
        if self.proc:self.shutdown()
        else:QApplication.quit()

def main():
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName('AURIS')
    app.setStyle('Fusion')
    if '--icon' in sys.argv:
        mark('brand').pixmap(96,96).save(str(HERE/'auris.ico'),'ICO')
        return
    lock=QLockFile(str(DATA/'session.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        (DATA/'open').touch();return
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.warning(None,'AURIS','The Windows notification area is unavailable. Open AURIS again after the desktop loads.');return
    panel=Panel()
    if '--background' not in sys.argv or not panel.cfg:panel.show()
    app.exec()
    if panel.proc:
        p=panel.proc;p.closeWriteChannel()
        if not p.waitForFinished(1200):p.kill();p.waitForFinished(1500)
    lock.unlock()
if __name__=='__main__':main()