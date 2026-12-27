@echo off
setlocal
cd /d "%~dp0"
set "A=%USERPROFILE%\AURIS"
set "PY="
for %%D in (".venv" "%A%\.venv" "%A%\InstantNames\.venv" "%A%\ControlCentre\.venv" "%A%\NicknameFix\.venv" "%A%\TeachNames\.venv" "%A%\MicButton\.venv" "%A%\QuickToggle\.venv" "%A%\.bootstrap") do (
 if not defined PY if exist "%%~D\Scripts\python.exe" (
   "%%~D\Scripts\python.exe" -c "import PySide6, sounddevice, numpy, webrtcvad, sentencepiece, sherpa_onnx, winrt.windows.media.control" >nul 2>&1
   if not errorlevel 1 set "PY=%%~D\Scripts\python.exe"
 )
)
if defined PY goto ready
echo Setting up a separate AURIS environment. Python 3.12 x64 is recommended.
if not exist ".venv\Scripts\python.exe" (
 py -3.12 -m venv .venv || python -m venv .venv || goto error
)
set "PY=%CD%\.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto error
:ready
set "MODEL=sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
for %%D in ("%A%\InstantNames" "%A%\ControlCentre" "%A%\NicknameFix" "%A%\TeachNames" "%A%\MicButton" "%A%" "%A%\QuickToggle") do (
 if not exist "%MODEL%\tokens.txt" if exist "%%~D\%MODEL%\tokens.txt" (
   if not exist "%MODEL%" mkdir "%MODEL%"
   for %%F in (tokens.txt bpe.model *.int8.onnx) do copy /Y "%%~D\%MODEL%\%%F" "%MODEL%\" >nul
 )
)
"%PY%" -m unittest -q test_auris test_nicknames test_instant test_media || goto error
echo Opening AURIS Control Centre. Leave this window open.
"%PY%" centre.py || goto error
exit /b 0
:error
echo AURIS could not start. Please keep the error above for troubleshooting.
pause
exit /b 1
