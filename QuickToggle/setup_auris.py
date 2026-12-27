"""Setup for Windows x64. Run from the unzipped folder or the PowerShell text."""
from pathlib import Path
import sys,os,subprocess,struct,shutil
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
def run(args):
    subprocess.run([str(a) for a in args],check=True)
if os.name!='nt' or sys.version_info[:2]!=(3,12) or struct.calcsize("P")!=8:
    raise SystemExit("Use 64-bit Python 3.12 on Windows.")
root=Path.home()/'AURIS'
app=root/'QuickToggle'
app.mkdir(parents=True,exist_ok=True)
files=['listener.py','train_name.py','auris_tray.py','requirements.txt','setup_auris.py']
if app.resolve()!=HERE:
    for f in files:shutil.copyfile(HERE/f,app/f)
os.chdir(app)
exe=root/'.venv'/'Scripts'/'python.exe'
if not exe.is_file() or exe.resolve()!=Path(sys.executable).resolve():
    exe=app/'.venv'/'Scripts'/'python.exe'
    if not exe.exists():run([sys.executable,'-m','venv',app/'.venv'])
print("Setting up AURIS Quick Toggle. Leave this window open.",flush=True)
run([exe,'-m','pip','install','--disable-pip-version-check','--only-binary=:all:','-r','requirements.txt'])
run([exe,'-m','py_compile','listener.py','train_name.py','auris_tray.py'])
model='sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01'
old=root/model
if (old/'tokens.txt').is_file():
    (app/model).mkdir(exist_ok=True)
    for item in [old/'tokens.txt',old/'bpe.model',*old.glob('*.int8.onnx')]:
        if item.is_file():shutil.copyfile(item,app/model/item.name)
run([exe,'listener.py','--prepare'])
run([exe,'auris_tray.py','--icon'])
gui=exe.with_name('pythonw.exe')
env=os.environ.copy()
env.update(AURIS_GUI=str(gui),AURIS_DIR=str(app))
shortcut=r"""
$ErrorActionPreference='Stop'
$desktop=[Environment]::GetFolderPath('Desktop')
$link=Join-Path $desktop 'AURIS Quick Toggle.lnk'
$shell=New-Object -ComObject WScript.Shell
$sc=$shell.CreateShortcut($link)
$sc.TargetPath=$env:AURIS_GUI
$sc.Arguments='"'+(Join-Path $env:AURIS_DIR 'auris_tray.py')+'"'
$sc.WorkingDirectory=$env:AURIS_DIR
$sc.IconLocation=(Join-Path $env:AURIS_DIR 'auris.ico')+',0'
$sc.Description='Set your name and control AURIS in the system tray'
$sc.Save()
"""
subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',shortcut],env=env,check=True)
subprocess.Popen([str(gui),str(app/'auris_tray.py')],cwd=app,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print('AURIS is ready. Use the AURIS Quick Toggle desktop shortcut next time.')