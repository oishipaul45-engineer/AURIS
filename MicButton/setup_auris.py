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
app=root/'MicButton'
app.mkdir(parents=True,exist_ok=True)
files=['listener.py','train_name.py','auris_tray.py','requirements.txt','setup_auris.py']
if app.resolve()!=HERE:
    for f in files:shutil.copyfile(HERE/f,app/f)
os.chdir(app)
exe=root/'.venv'/'Scripts'/'python.exe'
if not exe.is_file():
    exe=app/'.venv'/'Scripts'/'python.exe'
    if not exe.exists():run([sys.executable,'-m','venv',app/'.venv'])
print("Setting up the AURIS microphone button. Leave this window open.",flush=True)
run([exe,'-m','pip','install','--disable-pip-version-check','--only-binary=:all:','-r','requirements.txt'])
run([exe,'-m','py_compile','listener.py','train_name.py','auris_tray.py'])
model='sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01'
old=next((p for p in [root/model,root/'QuickToggle'/model] if (p/'tokens.txt').is_file()),root/model)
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
$shell=New-Object -ComObject WScript.Shell
$button=Join-Path $env:AURIS_DIR 'auris_tray.py'
$root=Split-Path -Parent $env:AURIS_DIR
function Set-AurisMicShortcut([string]$path) {
    $sc=$shell.CreateShortcut($path)
    $sc.TargetPath=$env:AURIS_GUI
    $sc.Arguments='"'+$button+'"'
    $sc.WorkingDirectory=$env:AURIS_DIR
    $sc.IconLocation=(Join-Path $env:AURIS_DIR 'auris-mic.ico')+',0'
    $sc.Description='AURIS microphone button - click to switch on or off'
    $sc.Save()
    $test=$shell.CreateShortcut($path)
    if ($test.Arguments.Trim('"') -ne $button) { throw 'AURIS shortcut could not be verified.' }
}
Set-AurisMicShortcut (Join-Path $desktop 'AURIS Mic.lnk')
$oldNames=@{'AURIS Listener.lnk'='auris_ui.py'; 'AURIS Quick Toggle.lnk'='QuickToggle\auris_tray.py'}
foreach ($item in $oldNames.GetEnumerator()) {
    $path=Join-Path $desktop $item.Key
    if (!(Test-Path -LiteralPath $path)) { continue }
    $old=$shell.CreateShortcut($path)
    if (($old.Arguments.Trim().Trim('"') -eq (Join-Path $root $item.Value)) -and ((Split-Path $old.TargetPath -Leaf) -in @('pythonw.exe','python.exe'))) {
        $backup=Join-Path $env:AURIS_DIR 'Previous shortcuts'
        New-Item -Path $backup -ItemType Directory -Force | Out-Null
        $copy=Join-Path $backup $item.Key
        if (!(Test-Path -LiteralPath $copy)) { Copy-Item -LiteralPath $path -Destination $copy }
        Set-AurisMicShortcut $path
        Write-Host ('Updated '+$item.Key)
    }
}
"""
subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',shortcut],env=env,check=True)
import time, tempfile
with tempfile.TemporaryDirectory(dir=app) as temp:
    ready=Path(temp)/'ready'
    log=app/'launcher.log'
    with log.open('wb') as errors:
        launch=subprocess.Popen([str(gui),str(app/'auris_tray.py'),'--ready',str(ready)],
            cwd=app,stdin=subprocess.DEVNULL,stdout=errors,stderr=errors)
        for _ in range(180):
            if ready.exists() or launch.poll() is not None:break
            time.sleep(.1)
    if not ready.exists():
        if launch.poll()==0:
            sys.exit("An older AURIS toggle is running. Right-click its wave icon under hidden icons and choose Quit AURIS, then double-click AURIS Mic. Signing out and back in also closes older instances.")
        if launch.poll() is None:
            sys.exit("The window is still starting. Look for AURIS Mic above the clock. If missing, open the desktop shortcut.")
        sys.exit("AURIS did not start. "+log.read_text(errors='replace')[-500:])
print('AURIS Mic is running. Click the AURIS button above the clock. Right-click for settings.')