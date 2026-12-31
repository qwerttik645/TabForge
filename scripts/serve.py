import json
import threading
import time
import urllib.request
import webbrowser
import uvicorn

url = "http://127.0.0.1:8765/"

def ready():
    try:
        with urllib.request.urlopen(url+"api/ready",timeout=.6) as r:
            return json.load(r).get("app")=="TabForge"
    except Exception:
        return False

def launch():
    for _ in range(100):
        if ready():
            webbrowser.open(url)
            return
        time.sleep(.25)
    print("Сервер не ответил. Проверьте порт 8765.")

if __name__=="__main__":
    if ready():
        webbrowser.open(url)
    else:
        threading.Thread(target=launch,daemon=True).start()
        uvicorn.run("backend.main:app",host="127.0.0.1",port=8765)
