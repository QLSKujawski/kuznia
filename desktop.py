import threading,time,webview
from app import app
threading.Thread(target=lambda:app.run(host="127.0.0.1",port=5000,use_reloader=False),daemon=True).start()
time.sleep(1)
webview.create_window("Kuznia","http://127.0.0.1:5000",width=1280,height=820)
webview.start()
