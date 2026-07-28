import socket
import sys
import uvicorn

def main():
    # Detect local network IP address
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Connect to Google DNS (doesn't send data) to resolve active interface IP
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = "127.0.0.1"
    finally:
        s.close()

    print("\n" + "="*80, flush=True)
    print(" [SYS] J.A.R.V.I.S. ASSISTANT CORE ONLINE", flush=True)
    print("="*80, flush=True)
    print(f" Laptop Link (Click this!):  http://127.0.0.1:8000/", flush=True)
    print("="*80 + "\n", flush=True)

    # Start uvicorn server programmatically on local loopback (127.0.0.1)
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)

if __name__ == "__main__":
    main()
