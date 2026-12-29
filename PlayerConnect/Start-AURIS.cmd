@echo off
setlocal
cd /d "%~dp0"
set "A=%USERPROFILE%\AURIS"
set "PY=%CD%\.venv312\Scripts\python.exe"
if not exist "%PY%" (
  echo Creating a separate Python environment for the 2.1 preview...
  py -3.12 -m venv .venv || python -m venv .venv || goto error
)
"%PY%" -c "import PySide6,numpy,sounddevice,sherpa_onnx,sentencepiece,webrtcvad,winrt.windows.media.control,pycaw.utils,faster_whisper" >nul 2>&1
if errorlevel 1 (
  "%PY%" -m pip install -r requirements.txt || goto error
)
set "MODEL=sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
for %%D in ("%A%\PlayerConnect" "%A%\InstantNames" "%A%\ControlCentre" "%A%\MicButton" "%A%") do (
 if not exist "%MODEL%\tokens.txt" if exist "%%~D\%MODEL%\tokens.txt" (
   if not exist "%MODEL%" mkdir "%MODEL%"
   for %%F in (tokens.txt bpe.model *.int8.onnx) do copy /Y "%%~D\%MODEL%\%%F" "%MODEL%\" >nul
 )
)
"%PY%" -m unittest -q test_modes test_media test_auris test_nicknames test_instant || goto error
echo Starting AURIS 2.1 Preview. Leave this window open.
"%PY%" centre.py || goto error
exit /b 0
:error
echo AURIS preview stopped. Your previous app is still available.
pause
exit /b 1
