"""AURIS desktop controller. All audio processing uses the local auris_anywhere module."""
import asyncio, json, os, secrets, subprocess, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

here=Path(__file__).resolve().parent
os.chdir(here)
lock=threading.Lock()
listen=threading.Event()
close=threading.Event()
base="/"+secrets.token_urlsafe(24)+"/"
status=dict(mode="idle",message="Microphone off",source="",last="",count=0)
touch=time.monotonic()
clients=0

def update(**kw):
    with lock:status.update(kw)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def valid(self):
        return self.headers.get("Host")==self.server.address and self.path.startswith(base)
    def reply(self,data=b'',mime="text/plain"):
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        global clients,touch
        if not self.valid():return self.send_error(404)
        if self.path==base:
            return self.reply((here/"auris_ui.html").read_bytes(),"text/html; charset=utf-8")
        if self.path!=base+"events":return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        with lock:clients+=1
        try:
            while not close.is_set():
                with lock:data=json.dumps(status)
                self.wfile.write(("data: "+data+"\n\n").encode())
                self.wfile.flush()
                time.sleep(.33)
        except OSError:pass
        finally:
            with lock:
                clients-=1
                touch=time.monotonic()
                if not clients:listen.clear()
    def do_POST(self):
        if not self.valid() or self.headers.get("Origin")!="http://"+self.server.address:
            return self.send_error(403)
        action=self.path[len(base):]
        if action=="start":
            with lock:
                if not clients:return self.send_error(409)
                status.update(mode="loading",message="Checking playback...")
                listen.set()
        elif action=="stop":listen.clear()
        else:return self.send_error(404)
        self.reply()

async def monitor(a):
    mic=next((i for i,m in enumerate(a.sd.query_devices())
        if m["max_input_channels"] and "Microphone Array" in m["name"]
        and a.sd.query_hostapis(m["hostapi"])["name"]=="MME"),None)
    if mic is None:raise RuntimeError("Laptop microphone unavailable. Check Windows microphone settings.")
    manager=await a.Manager.request_async()
    sessions=[s for s in manager.get_sessions() if s.get_playback_info().playback_status==a.Status.PLAYING]
    if len(sessions)!=1:raise RuntimeError("Start one song or video, then press the microphone again.")
    player=sessions[0]
    name=player.source_app_user_model_id
    detector=a.Calls()
    paused=False
    if not listen.is_set():return
    with a.sd.InputStream(device=mic,samplerate=16000,channels=1,dtype="int16") as stream:
        update(mode="listening",message="Microphone on. Say a sentence with Oishi.",source=name)
        while listen.is_set() and not close.is_set():
            await asyncio.sleep(0)
            x,gap=stream.read(1600)
            if not listen.is_set():break
            if gap:detector=a.Calls()
            if detector.feed(x):
                with lock:
                    status['count']+=1
                    status['last']="Oishi at "+time.strftime("%H:%M:%S")
                detector.quiet=0
                if not paused and player.get_playback_info().playback_status==a.Status.PLAYING:
                    paused=await player.try_pause_async()
                    if not paused:update(message="Name detected. The player declined the pause request.")
            if paused:
                if detector.quiet>=20:
                    if player.get_playback_info().playback_status==a.Status.PAUSED:
                        ok=await player.try_play_async()
                        msg="Music resumed. Listening for Oishi." if ok else "Press play in your player to resume."
                    else:msg="Listening for Oishi."
                    paused=False
                    update(mode="listening",message=msg)
                else:
                    remaining=2-detector.quiet/10
                    update(mode="paused",message=f"Resuming after {remaining:.1f}s more quiet." if detector.quiet else "Waiting for two quiet seconds.")
    update(mode="idle",source="",message="Microphone off. Resume in your player." if paused else "Microphone off")

def launch(url):
    for root in ["ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"]:
        for path in ["Microsoft/Edge/Application/msedge.exe","Google/Chrome/Application/chrome.exe"]:
            exe=Path(os.environ.get(root,"."))/path
            if exe.is_file():
                subprocess.Popen([str(exe),"--app="+url,"--window-size=1040,805"])
                return
    webbrowser.open(url)

def main():
    import base64,zlib
    (here/'auris_ui.ico').write_bytes(zlib.decompress(base64.b64decode('eJzt2a0OwjAUBeCLn0YhEJAg90i8Ck+CQeDwJEg8nidBXRpImqZd2E/p7b3L6XImWrHvbKZZiRbualty9zWdt0RLItq5uCna03f+MzaUjFXTzDmsJFbdU3rUNuZ0qG3L6fD35/D15iPQoZi9UAexdy/wDeCHX9zP96OPNX9o7+owxM+Xp481f2jP6AA//MX8/Dj41PDz6eUz1h/auzqU9of2Hx3ghx9++OGHH35F/rhDsqZ8/9MXC/tP+OHX6o87TDHk+OMOyZry/z+93eCHH34pP86/5DO381MrHSyfwQ+xa+wx1m0mGHXHG9zehmY=')))
    global touch
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        server.address="127.0.0.1:"+str(server.server_port)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        launch("http://"+server.address+base)
        touch=time.monotonic()+45
        try:
            while not close.is_set():
                if not clients and time.monotonic()-touch>5:break
                if not listen.wait(.1):continue
                try:
                    import auris_anywhere as a
                    asyncio.run(monitor(a))
                    if status["mode"]=="loading":update(mode="idle",message="Microphone off")
                except (Exception,SystemExit) as e:
                    update(mode="idle",message=str(e) or "Could not start listening.",source="")
                finally:listen.clear()
        finally:
            close.set()
            server.shutdown()
if __name__=="__main__":
    main()
