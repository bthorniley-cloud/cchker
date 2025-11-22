import threading
import time
import webbrowser
import uvicorn
import requests
import os
import sys

def start_server():
    """Start the FastAPI app."""
    print("🚀 Starting FastAPI server...")
    uvicorn.run(
        "app:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )

def wait_for_server(url: str, timeout: int = 20):
    """Wait until the server is available before opening browser."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(url)
            if r.status_code == 200 or r.status_code == 404:
                print("✅ Server is up!")
                return True
        except requests.ConnectionError:
            time.sleep(0.5)
    print("⚠️ Server didn't respond within timeout.")
    return False

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))

    print("🧠 Launching FastAPI application...")
    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    url = "http://127.0.0.1:8000"
    if wait_for_server(url):
        print(f"🌐 Opening browser at {url}")
        webbrowser.open(url)
    else:
        print("❌ Could not connect to the server automatically.")

    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped manually.")
