"""AURIS Control Centre for Windows. Settings disappear into the tray on close."""

from pathlib import Path
import json, os, sys, re, time
from modes import MODES,BLOCKED,Duck,sessions
from PySide6.QtCore import Qt, QProcess, QTimer, QLockFile, QSize, QRectF
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap, QLinearGradient, QPen
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QSystemTrayIcon,
    QMenu,
    QMessageBox,
    QDialog,
)

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(HERE))) / "AurisQuick"
DATA.mkdir(parents=True, exist_ok=True)
CONFIG = DATA / "settings.json"
OFF = "off"


# A microphone glyph that stays legible at tray-icon sizes.
def micglyph(p, rect, col, mute=False):
    p.save()
    p.translate(rect.left(), rect.top())
    p.scale(rect.width() / 24.0, rect.height() / 24.0)
    p.setPen(Qt.NoPen)
    p.setBrush(col)
    p.drawRoundedRect(QRectF(8.25, 1.5, 7.5, 13.5), 3.75, 3.75)

    def pen(c, w):
        p.setPen(QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    p.setBrush(Qt.NoBrush)
    pen(col, 2.2)
    p.drawArc(QRectF(4.5, 3.2, 15, 15), 180 * 16, 180 * 16)
    p.drawLine(12, 19, 12, 22)
    p.drawLine(8, 22, 16, 22)
    if mute:
        pen(QColor("#151811"), 4.6)
        p.drawLine(3, 3, 21, 21)
        pen(col, 2.2)
        p.drawLine(3, 3, 21, 21)
    p.restore()


def mark(mode):
    p = QPixmap(96, 96)
    p.fill(Qt.transparent)
    q = QPainter(p)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor("#151811"))
    q.drawRoundedRect(QRectF(0, 0, 96, 96), 24, 24)
    micglyph(q, QRectF(3, 3, 90, 90), QColor(tones[mode]), mode == "off")
    q.end()
    return QIcon(p)


tones = {
    "brand": "#d7fa76",
    "off": "#d3cbf4",
    "starting": "#ffda7a",
    "waiting": "#8bd1ff",
    "listening": "#d7fa76",
    "paused": "#f4afff",
    "error": "#ff878b",
}


class MicButton(QWidget):
    """Always visible even if Explorer puts the tray icon in overflow."""

    def __init__(self, panel):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.panel = panel
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(102, 27)
        self.setCursor(Qt.PointingHandCursor)
        self.down = None
        self.drag = False
        self.home()

    def home(self, *_):
        rect = QApplication.primaryScreen().availableGeometry()
        self.move(rect.right() - self.width() - 10, rect.bottom() - self.height() - 8)

    def show_button(self):
        self.show()
        self.raise_()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.down = e.globalPosition().toPoint()
            self.origin = self.pos()
            self.drag = False

    def mouseMoveEvent(self, e):
        if self.down is None:
            return
        g = e.globalPosition().toPoint()
        delta = g - self.down
        if not self.drag and delta.manhattanLength() < QApplication.startDragDistance():
            return
        self.drag = True
        r = (
            QApplication.screenAt(g) or QApplication.primaryScreen()
        ).availableGeometry()
        at = self.origin + delta
        self.move(
            max(r.left(), min(r.right() - self.width() + 1, at.x())),
            max(r.top(), min(r.bottom() - self.height() + 1, at.y())),
        )

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.down is not None:
            self.down = None
            if not self.drag and self.rect().contains(e.position().toPoint()):
                self.panel.quick()

    def contextMenuEvent(self, e):
        self.panel.menu.popup(e.globalPos())

    def closeEvent(self, e):
        e.ignore()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
        else:
            self.panel.menu.popup(self.mapToGlobal(self.rect().center()))

    def paintEvent(self, e):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.scale(0.5, 0.5)
        m = self.panel.mode
        on = self.panel.proc is not None and not self.panel.stopping
        tone = QColor(tones[m])
        q.setBrush(QColor("#151811"))
        q.setPen(QPen(tone if self.underMouse() else QColor("#5c5b7b"), 1.5))
        q.drawRoundedRect(QRectF(2, 2, 200, 50), 25, 25)
        micglyph(q, QRectF(14, 14, 26, 26), tone, not on)
        font = QFont("Segoe UI")
        font.setPixelSize(15)
        font.setBold(True)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.1)
        q.setFont(font)
        q.setPen(QColor("#f3f1ff"))
        q.drawText(QRectF(45, 1, 60, 52), Qt.AlignCenter, "AURIS")
        font.setPixelSize(12)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 0.25)
        q.setFont(font)
        q.setPen(tone)
        text = (
            "..." if self.panel.stopping or m == "starting" else ("ON" if on else "OFF")
        )
        q.drawText(QRectF(104, 1, 39, 52), Qt.AlignCenter, text)
        q.setPen(Qt.NoPen)
        q.setBrush(tone if on else QColor("#50526c"))
        q.drawRoundedRect(QRectF(145, 15, 44, 24), 12, 12)
        q.setBrush(QColor("#151811" if on else "#ffffff"))
        q.drawEllipse(QRectF(168 if on else 148, 18, 18, 18))
        q.end()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()


from PySide6.QtWidgets import QComboBox, QSlider, QFrame, QGridLayout, QScrollArea
from PySide6.QtGui import QShortcut, QKeySequence
from conversation import names

ROOT = DATA.parent / "AurisCentre"
ROOT.mkdir(parents=True, exist_ok=True)
PREF = ROOT / "modes21.json"


def prefs():
    for f in [PREF, ROOT / "instant.json", ROOT / "centre.json", CONFIG]:
        try:
            return json.loads(f.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            pass
    return {}


def theme(light):
    bg, card, fg, soft, line, acid = (
        ("#f2f4ed", "#ffffff", "#151b10", "#53614a", "#d4dbc9", "#426400")
        if light
        else ("#10120f", "#191d17", "#f3f5eb", "#aeb8a6", "#343b2f", "#d7fa76")
    )
    return f"""
    QWidget {{background:{bg};color:{fg};font:14px 'Segoe UI'}}
    QFrame#card {{background:{card};border:1px solid {line};border-radius:17px}}
    QLabel,QCheckBox {{background:transparent;border:none}}
    QLabel#big {{font:600 30px 'Segoe UI';letter-spacing:-1px}}
    QLabel#tag {{color:{acid};font: bold 12px 'Segoe UI';letter-spacing:2px}}
    QLabel#small {{color:{soft};font-size:13px}}
    QPushButton,QComboBox,QLineEdit {{padding:8px 11px;border-radius:8px;border:1px solid {line};background:{bg};min-height:20px}}
    QPushButton:hover,QLineEdit:focus,QComboBox:focus {{border-color:{acid}}}
    QPushButton#go {{font-weight:bold;background:#d7fa76;color:#14180f;padding:11px 24px}}
    QCheckBox::indicator {{width:16px;height:16px;border-radius:5px;border:1px solid {soft}}}
    QCheckBox::indicator:checked {{background:{acid};border:3px solid {line};width:12px;height:12px}}
    QSlider {{background:transparent;min-height:22px}}
    QSlider::groove:horizontal {{height:4px;background:{line};border-radius:2px}}
    QSlider::sub-page:horizontal {{background:{acid}}}
    QSlider::handle:horizontal {{background:{acid};width:14px;margin:-5px 0;border-radius:7px}}
    QMenu::item {{padding:8px 20px}} QMenu::item:selected {{background:{line}}}
    """


class Wave(QWidget):
    def __init__(self):
        super().__init__()
        self.samples = [0] * 96
        self.setFixedHeight(82)

    def push(self, n):
        self.samples = self.samples[1:] + [n]
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        stride = self.width() / 96
        for i, v in enumerate(self.samples):
            h = 3 + min(76, 76 * v**0.65)
            p.setBrush(
                QColor("#91b84c" if i < 72 else "#bce94b") if v else QColor("#68735e")
            )
            p.drawRoundedRect(QRectF(i * stride, (82 - h) / 2, stride * 0.58, h), 2, 2)
        p.end()


def label(text, kind=""):
    w = QLabel(text)
    w.setObjectName(kind)
    w.setTextFormat(Qt.PlainText)
    return w


def button(text, slot):
    b = QPushButton(text)
    b.clicked.connect(lambda checked=False: slot())
    return b


def row(layout, *items):
    r = QHBoxLayout()
    r.setSpacing(10)
    for w in items:
        if w is None:
            r.addStretch()
        else:
            r.addWidget(w)
    layout.addLayout(r)
    return r


def card():
    frame = QFrame()
    frame.setObjectName("card")
    v = QVBoxLayout(frame)
    v.setContentsMargins(21, 17, 21, 18)
    v.setSpacing(10)
    return frame, v


def check(text, on):
    w = QCheckBox(text)
    w.setChecked(on)
    return w


def slider(v, title, value, lo, hi, fmt):
    control = QSlider(Qt.Horizontal)
    control.setRange(lo, hi)
    control.setValue(value)
    out = label(fmt(value), "tag")
    row(v, label(title), None, out)
    control.valueChanged.connect(lambda x: out.setText(fmt(x)))
    v.addWidget(control)
    return control



class EnrollmentDialog(QDialog):
    def __init__(self, parent, name, device):
        super().__init__(parent)
        self.setWindowTitle("AURIS ? Wake-name enrollment")
        self.resize(440, 270)
        self.device = device
        self.positive, self.negative = [], []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Choose the wake name or alias to enroll:"))
        self.target = QLineEdit(name)
        layout.addWidget(self.target)
        self.info = QLabel(
            "Record 8 positive samples: say the wake name clearly 2?3 times "
            "in each recording. Then record 8 negative samples of ordinary "
            "speech without saying that name."
        )
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.pos = QPushButton("Record wake-name sample (0/8)")
        self.neg = QPushButton("Record ordinary speech (0/8)")
        self.finish = QPushButton("Train and save profile")
        layout.addWidget(self.pos)
        layout.addWidget(self.neg)
        layout.addWidget(self.finish)
        self.pos.clicked.connect(lambda: self.record(True))
        self.neg.clicked.connect(lambda: self.record(False))
        self.finish.clicked.connect(self.train_profile)

    def record(self, positive):
        try:
            import sounddevice as sd
            import numpy as np
            self.info.setText("Recording? speak now.")
            self.repaint()
            audio = sd.rec(
                22400, samplerate=16000, channels=1,
                dtype="int16", device=self.device
            )
            sd.wait()
            samples = np.asarray(audio, dtype="int16").reshape(-1)
            target = self.positive if positive else self.negative
            if np.max(np.abs(samples.astype("float32"))) < 90:
                raise ValueError("Recording was too quiet. Please try again.")
            if len(target) < 8:
                target.append(samples)
            self.pos.setText(f"Record wake-name sample ({len(self.positive)}/8)")
            self.neg.setText(f"Record ordinary speech ({len(self.negative)}/8)")
            self.info.setText(
                "Good. Continue until you have 8 of each type."
            )
        except Exception as e:
            self.info.setText("Recording failed: " + str(e))

    def train_profile(self):
        if len(self.positive) < 8 or len(self.negative) < 8:
            self.info.setText("Please record all 8 positive and 8 negative samples.")
            return
        name = self.target.text().strip()
        if not name:
            self.info.setText("Enter a wake name or alias first.")
            return
        try:
            from enrollment import train
            result = train(self.positive, self.negative, name)
            QMessageBox.information(
                self, "Enrollment saved",
                "Profile saved locally. Restart listening to load it.\n"
                + result["profile"]
            )
            self.accept()
        except Exception as e:
            self.info.setText("Training/validation failed: " + str(e))

class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AURIS  /  2.1   /   Preview")
        self.setWindowIcon(mark("brand"))
        self.proc = None
        self.stopping = False
        self.mode = "off"
        self.count = self.resumes = 0
        self.events = []
        c = prefs()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidgetResizable(True)
        outer.addWidget(sc)
        page = QWidget()
        sc.setWidget(page)
        v = QVBoxLayout(page)
        v.setContentsMargins(28, 20, 28, 20)
        v.setSpacing(14)
        self.light = check("Light theme", c.get("light", False))
        self.light.toggled.connect(
            lambda x: QApplication.instance().setStyleSheet(theme(x))
        )
        QApplication.instance().setStyleSheet(theme(self.light.isChecked()))
        self.savebtn = button("Save settings", self.save)
        row(
            v,
            label("A U R I S  .", "tag"),
            label("   /   2.1   /   Preview", "small"),
            None,
            self.light,
            self.savebtn,
        )
        f, b = card()
        v.addWidget(f)
        self.head = label("Ready when you are", "big")
        self.go = button("Start listening", self.quick)
        self.go.setObjectName("go")
        self.hold = button("Keep paused", self.keep)
        self.hold.hide()
        self.testbtn = button("Test names", lambda: self.quick(True))
        row(b, self.head, None, self.testbtn, self.hold, self.go)
        self.target=QComboBox()
        self.target.addItems(["Auto","Spotify","Browser"])
        self.target.setCurrentText(c.get("target","Auto"))
        self.source=label("YouTube appears under the browser name.","small")
        self.source.setWordWrap(True)
        self.scanbtn=button("Scan players",self.probe)
        row(b,self.target,self.source,self.scanbtn).setStretch(1,1)
        self.preset=QComboBox()
        self.preset.addItems(list(MODES))
        self.preset.setCurrentText(c.get("preset","Music"))
        self.guide=label("","small")
        self.guide.setWordWrap(True)
        row(b,label("MODE","tag"),self.preset,self.guide).setStretch(2,1)
        self.focus=QLineEdit(c.get("focus",""))
        self.focus.setPlaceholderText("Study keywords, separated by commas")
        self.game=QComboBox()
        self.game.setMinimumWidth(185)
        self.game.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.findgame=button("Find audio apps",self.listgames)
        row(b,self.game,self.findgame)
        self.duck=Duck()
        self.fade=QTimer(self)
        self.fade.timeout.connect(self.fade_tick)
        self.meet_end=c.get("meet_end",0)
        self.active_game=None
        self.wave = Wave()
        b.addWidget(self.wave)
        self.detail = label(
            "Start listening to control playback. Test names only checks speech.", "small"
        )
        self.detail.setWordWrap(True)
        self.clock = label("MIC OFF", "tag")
        row(b, self.detail, self.clock).setStretch(0, 1)
        grid = QGridLayout()
        grid.setSpacing(14)
        v.addLayout(grid)
        left, l = card()
        right, r = card()
        grid.addWidget(left, 0, 0)
        grid.addWidget(right, 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        l.addWidget(label("01   /   LISTEN FOR", "tag"))

        def field(title, key, hint):
            caption = label(title)
            l.addWidget(caption)
            w = QLineEdit()
            w.setPlaceholderText(hint)
            w.setText(c.get(key, ""))
            setattr(self, key + "_caption", caption)
            l.addWidget(w)
            return w

        self.name = field("Your wake name", "name", "Choose your wake name")
        self.sound = field("Pronunciation (optional)", "sound", "How your name sounds in English")
        self.alias = field(
            "Nicknames - separate with commas", "nick", "Optional aliases"
        )
        self.enrollbtn = button("Enroll wake name / alias", self.enroll)
        l.addWidget(self.enrollbtn)
        self.focus_caption = label("STUDY KEYWORDS", "tag")
        l.addWidget(self.focus_caption)
        l.addWidget(self.focus)
        self.refreshbtn=button("Refresh",lambda:self.devices())
        row(l,label("Microphone"),None,self.refreshbtn)
        self.device = QComboBox()
        self.device.setMinimumWidth(180)
        self.device.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        l.addWidget(self.device)
        self.devices(c.get("mic", ""))
        r.addWidget(label("02   /   CONVERSATION", "tag"))
        self.adaptive = check(
            "Extend pauses during conversations", c.get("adaptive", True)
        )
        r.addWidget(self.adaptive)
        hint = label(
            "Speech restarts the quiet timer. Longer conversations add up to 3 seconds.",
            "small",
        )
        hint.setWordWrap(True)
        r.addWidget(hint)
        self.delay = slider(
            r, "Quiet time", round(c.get("delay", 2) * 2), 2, 20, lambda x: f"{x/2:g} s"
        )
        self.level = slider(
            r, "Name sensitivity", c.get("level", 70), 0, 100, lambda x: str(x)
        )
        self.login = label("Preview · Windows startup unchanged","small")
        self.floating = check("Show floating microphone", c.get("floating", True))
        r.addWidget(self.login)
        r.addWidget(self.floating)
        self.key = QComboBox()
        self.key.addItems(["Ctrl+Shift+M", "Ctrl+Alt+A", "Alt+M", "F8", "Disabled"])
        self.key.setCurrentText(c.get("key", "Ctrl+Shift+M"))
        row(r, label("Shortcut in this window"), None, self.key)
        self.shortcut = QShortcut(self)
        self.shortcut.activated.connect(self.quick)
        self.key.currentTextChanged.connect(self.setkey)
        self.setkey(self.key.currentText())
        self.editors = [self.game,self.findgame,self.target,self.device,self.refreshbtn,right]
        self.debounce=QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.save)
        def changed():
            self.debounce.start(550)
        self.name.textEdited.connect(lambda _:self.sound.clear())
        for edit in (self.name,self.sound,self.alias,self.focus):
            edit.textEdited.connect(changed)
            edit.returnPressed.connect(self.save)
        self.stats = label("0 pauses   /   0 resumes", "tag")
        self.history = label("Session history · no recordings", "small")
        row(v, self.stats, None, self.history, button("History", self.showlog))
        self.menu = QMenu()
        self.menu.addAction("Control Centre", self.reveal)
        self.menu.addAction("Toggle microphone", self.quick)
        self.menu.addAction("Keep paused", self.keep)
        self.menu.addAction("Quit AURIS", self.quit)
        self.tray = QSystemTrayIcon(mark("off"), self)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda reason: self.reveal() if reason == QSystemTrayIcon.Trigger else None
        )
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.mini = MicButton(self)
        self.floating.toggled.connect(self.mini.setVisible)
        if self.floating.isChecked():
            self.mini.show_button()
        self.resize(
            950,
            min(845, QApplication.primaryScreen().availableGeometry().height() - 55),
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_open)
        self.timer.start(650)
        self.preset.currentTextChanged.connect(self.switch)
        if self.preset.currentText()=="Meeting" and time.time()>=self.meet_end:
            self.preset.setCurrentText("Music")
        self.display_mode()

    def listgames(self):
        self.game.clear()
        self.game.addItem("Choose an audio app",None)
        try:
            for key,(name,session) in sessions().items():
                self.game.addItem(f"{name} · PID {session.ProcessId}",key)
            self.guide.setText(MODES["Gaming"] if self.game.count()>1 else "Start the game, then click Find audio apps.")
        except Exception as exc:
            self.guide.setText("Audio mixer unavailable · "+str(exc))

    def fade_tick(self,immediate=False):
        try:
            if not self.duck.restore(immediate):self.fade.stop()
        except Exception:
            self.fade.stop()
            self.detail.setText("Check the selected app in Windows Volume Mixer.")

    def display_mode(self):
        mode=self.preset.currentText()
        self.guide.setText(MODES[mode])
        study = mode == "Study"
        self.name.setVisible(True)
        self.name_caption.setVisible(True)
        for w in (self.sound, self.alias, self.sound_caption, self.nick_caption):
            w.setVisible(not study)
        self.focus_caption.setVisible(study)
        self.focus.setVisible(study)
        for w in (self.game,self.findgame):w.setVisible(mode=="Gaming")
        for w in (self.target,self.source,self.scanbtn):w.setVisible(mode!="Gaming")
        if mode=="Gaming" and not self.game.count():self.listgames()
        self.go.setEnabled(not self.stopping and mode not in BLOCKED)
        self.testbtn.setEnabled(mode not in BLOCKED)
        if mode in BLOCKED and not self.proc:self.state("off",MODES[mode])

    def switch(self,mode):
        if self.proc and not self.stopping:self.quick()
        self.fade_tick(True)
        self.meet_end=time.time()+1800 if mode=="Meeting" else 0
        self.display_mode()
        self.save()
        if mode in BLOCKED:self.detail.setText(MODES[mode])
        else:self.detail.setText("Mode selected · start listening when ready.")


    def setkey(self, s):
        self.shortcut.setKey(QKeySequence(s if s != "Disabled" else ""))

    def devices(self, preferred=""):
        preferred = preferred or self.device.currentText()
        self.device.clear()
        self.device.addItem("Windows default", (None, ""))
        try:
            import sounddevice as sd

            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"]:
                    title = d["name"] + " / " + sd.query_hostapis(d["hostapi"])["name"]
                    self.device.addItem(title, (i, d["name"]))
            if preferred and self.device.findText(preferred) >= 0:
                self.device.setCurrentText(preferred)
        except Exception as e:
            self.detail.setText(str(e))

    def probe(self):
        self.scanbtn.setEnabled(False)
        self.source.setText("Checking Windows media controls…")
        task=QProcess(self)
        task.setProcessChannelMode(QProcess.MergedChannels)
        def done(*_):
            text=bytes(task.readAllStandardOutput()).decode('utf8','replace').strip()
            self.source.setText(text[-240:] or "Scan unavailable · retry")
            self.scanbtn.setEnabled(True)
            task.deleteLater()
        task.finished.connect(done)
        task.errorOccurred.connect(lambda error:done() if error==QProcess.FailedToStart else None)
        exe=Path(sys.executable).with_name("python.exe") if sys.platform=="win32" else Path(sys.executable)
        task.start(str(exe),["-X","utf8",str(HERE/"media.py"),self.target.currentText()])
        QTimer.singleShot(9000,lambda: task.kill() if not self.scanbtn.isEnabled() and task in self.children() else None)


    def enroll(self):
        try:
            selected = self.device.currentData()
            if not selected:
                raise ValueError("Select a microphone first.")
            device_id, _device_name = selected
            dialog = EnrollmentDialog(self, self.name.text().strip(), device_id)
            dialog.exec()
            if dialog.result() == QDialog.Accepted:
                self.detail.setText(
                    "Enrollment saved. Restart listening to load the new profile."
                )
        except Exception as e:
            self.detail.setText("Enrollment unavailable: " + str(e))

    def save(self):
        self.debounce.stop()
        try:
            name = " ".join(self.name.text().split())
            sound = self.sound.text().strip()
            if not 2 <= sum(ch.isalpha() for ch in name) <= 32:
                raise ValueError("Enter a name with 2–32 letters.")
            if sound and not re.fullmatch("[a-zA-Z '-]{2,36}", sound):
                raise ValueError("Use English letters for pronunciation.")
            if not name.isascii() and not sound:
                raise ValueError("Please add an English pronunciation.")
            aliases = [
                a for a in names(self.alias.text()) if a.casefold() != name.casefold()
            ]
            cfg = dict(
                target=self.target.currentText(),
                instant=True,
                preset=self.preset.currentText(),
                focus=self.focus.text(),
                meet_end=self.meet_end,
                name=name,
                sound=sound,
                nick=", ".join(aliases),
                level=self.level.value(),
                delay=self.delay.value() / 2,
                adaptive=self.adaptive.isChecked(),

                light=self.light.isChecked(),
                key=self.key.currentText(),
                floating=self.floating.isChecked(),
                mic=self.device.currentText(),
            )
            temp = PREF.with_suffix(".tmp")
            temp.write_text(json.dumps(cfg), encoding="utf8")

            temp.replace(PREF)
            self.detail.setText("Settings saved on this computer.")
            i, n = self.device.currentData()
            payload=dict(cfg, aliases=aliases, device=i, device_name=n)
            if self.preset.currentText()=="Study" and (not names(self.focus.text())):
                raise ValueError("Enter at least one study keyword.")
            if self.proc and not self.stopping:
                self.proc.write(json.dumps(payload).encode()+b"\n")
                self.detail.setText("Updating names…")
            return payload
        except Exception as e:
            self.detail.setText(str(e))

    def keep(self):
        if self.proc and self.mode == "paused":
            self.proc.write(b"H\n")
            self.hold.hide()

    def showlog(self):
        QMessageBox.information(
            self, "This session", "\n".join(self.events[-15:]) or "No events yet."
        )

    def state(self, mode, msg):
        self.mode = mode
        self.head.setText(
            dict(
                off="Ready when you are",
                starting="Preparing",
                listening="Listening",
                waiting="Standing by",
                paused="In conversation",
                error="Check setup",
            )[mode]
        )
        self.hold.setVisible(mode == "paused")
        self.detail.setText(msg)
        self.clock.setText(
            {"listening": "MIC ON", "paused": "PAUSED", "starting": "SETUP"}.get(
                mode, "MIC OFF"
            )
        )
        if mode != "starting":
            self.events.append(time.strftime("%H:%M") + "  " + msg)
            self.events = self.events[-100:]
            self.history.setText(self.events[-1][:42])
        if mode != "listening" and mode != "paused":
            self.wave.samples = [0] * 96
            self.wave.update()
        self.mini.update()
        self.tray.setIcon(mark(mode))
        self.tray.setToolTip("AURIS · " + msg)

    def quick(self, testing=False):
        if self.proc:
            if self.stopping:
                return
            self.stopping = True
            self.fade_tick(True)
            self.go.setEnabled(False)
            p = self.proc
            p.write(b"X\n")
            p.closeWriteChannel()
            QTimer.singleShot(450, lambda: p.kill() if self.proc is p else None)
            return
        mode=self.preset.currentText()
        if mode in BLOCKED:
            self.reveal()
            self.detail.setText(MODES[mode])
            return
        if mode=="Gaming" and not testing:
            self.active_game=self.game.currentData()
            if not self.active_game:
                self.reveal()
                self.detail.setText("Start the game, find audio apps and select the game first.")
                return
        cfg = self.save()
        if not cfg:
            self.reveal()
            return
        cfg["test_names"] = bool(testing)
        self.testbtn.hide()
        self.err = ""
        (HERE / "listener-stderr.log").write_text("", encoding="utf-8")
        self.proc = p = QProcess(self)
        for w in self.editors:
            w.setEnabled(False)
        self.go.setText("Stop test" if testing else "Stop listening")
        self.state("starting", "Loading offline recognition…")
        p.readyReadStandardOutput.connect(self.read)
        p.readyReadStandardError.connect(self.stderr)
        p.finished.connect(self.done)
        p.errorOccurred.connect(
            lambda err: self.done() if err == QProcess.FailedToStart else None
        )
        p.started.connect(lambda: p.write(json.dumps(cfg).encode() + b"\n"))
        p.start(
            sys.executable,
            ["-X", "faulthandler", "-u", str(HERE / "listener.py")],
        )

    def stderr(self):
        if self.proc:
            chunk = bytes(self.proc.readAllStandardError()).decode(errors="replace")
            if chunk:
                self.err += chunk
                with open(HERE / "listener-stderr.log", "a", encoding="utf-8") as f:
                    f.write(chunk)

    def read(self):
        while self.proc and self.proc.canReadLine():
            try:
                event = json.loads(bytes(self.proc.readLine()))
            except ValueError:
                continue
            if self.stopping:
                continue
            if event["mode"]=="duck":
                try:
                    self.fade.stop()
                    title,session=sessions()[self.active_game]
                    self.duck.lower(session.SimpleAudioVolume)
                    self.detail.setText(title+" · reduced to 25% of previous volume")
                except Exception:
                    self.fade_tick(True)
                    self.quick()
                    self.guide.setText("App unavailable or muted. Refresh audio apps and select again.")
                continue
            if event["mode"]=="restore":
                self.fade.start(65)
                self.clock.setText("MIC ON")
                self.detail.setText("Gaming · restoring app volume")
                continue
            if event["mode"]=="media":
                self.source.setText(event["msg"])
                continue
            if event["mode"]=="update":
                self.detail.setText(event["msg"])
                continue
            if event["mode"] == "meter":
                self.wave.push(event["level"])
                if event["left"] is not None:
                    self.clock.setText(
                        "SPEECH"
                        if event["speech"]
                        else f"RESUME IN {event['left']:.1f} s"
                    )
                continue
            self.count += int(event.get("heard", False))
            self.resumes += int(event.get("resumed", False))
            self.stats.setText(f"{self.count} pauses   /   {self.resumes} resumes")
            self.state(event["mode"], event["msg"])

    def done(self, *_):
        if not self.proc:
            return
        self.read()
        self.stderr()
        failed = not self.stopping
        exit_code = self.proc.exitCode()
        exit_status = self.proc.exitStatus()
        error_text = self.err.strip()
        self.proc.deleteLater()
        self.proc = None
        self.stopping = False
        if not failed:
            self.state("off", "Microphone off. Any paused music stays paused.")
        elif self.mode != "error":
            detail = error_text or f"Listener exited unexpectedly. Exit code: {exit_code}; status: {exit_status}."
            self.state("error", detail[-450:])
        self.fade_tick(True)
        self.testbtn.show()
        self.go.setEnabled(True)
        self.go.setText("Start listening")
        for w in self.editors:
            w.setEnabled(True)
        self.display_mode()
        self.mini.update()
        if failed:
            self.reveal()

    def check_open(self):
        if self.preset.currentText()=="Meeting":
            left=int(self.meet_end-time.time())
            if left<=0:
                self.preset.setCurrentText("Music")
                self.detail.setText("Meeting ended · mic remains off until you turn it on.")
            else:self.clock.setText(f"MIC OFF · {left//60:02}:{left%60:02}")
        f = DATA / "open"
        if f.exists():
            f.unlink(missing_ok=True)
            self.reveal()

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if self.tray.isVisible():
            e.ignore()
            self.hide()
        else:
            self.quit()

    def quit(self):
        if self.proc:
            p = self.proc
            self.quick()
            if not p.waitForFinished(600):
                p.kill()
                p.waitForFinished(1000)
        self.fade_tick(True)
        self.tray.hide()
        QApplication.instance().quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(str(DATA / "session.lock"))
    if not lock.tryLock(0):
        # A stable instance may be active. Do not signal it.
        QMessageBox.information(
            None,
            "AURIS",
            "AURIS is already open. If the old version is running, quit it from the tray before opening Control Centre.",
        )
        sys.exit(0)
    panel = Panel()
    app.aboutToQuit.connect(lambda:panel.fade_tick(True))
    if "--background" not in sys.argv or not panel.tray.isVisible():
        panel.show()
    sys.exit(app.exec())

