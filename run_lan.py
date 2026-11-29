#!/usr/bin/env python3
"""One command to run the Freshers Desk so other devices on the same Wi-Fi/LAN can open it.

    python run_lan.py            # serves on port 8000
    python run_lan.py 9000       # custom port
"""
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
os.chdir(BASE)
port = sys.argv[1] if len(sys.argv) > 1 else "8000"


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packets are sent
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


env = BASE / ".env"
if not env.exists():
    env.write_text(
        "DJANGO_DEBUG=1\n"
        f"DJANGO_SECRET_KEY={secrets.token_urlsafe(50)}\n"
        "GROQ_API_KEY=\nGROQ_MODEL=llama-3.3-70b-versatile\n"
    )
    print("Created .env (add your GROQ_API_KEY to it to switch the AI assistant on).")

py = sys.executable
subprocess.check_call([py, "manage.py", "migrate", "--verbosity", "0"])
subprocess.check_call([py, "manage.py", "seed_admins"])

ip = lan_ip()
print(f"""
================================================================
  UI'SU Freshers Desk is starting

  On this computer : http://localhost:{port}/
  On other devices : http://{ip}:{port}/      (same Wi-Fi / network)

  Executive sign in: /desk/login/
  Accounts         : admin1, admin2, admin3, admin4
  Password         : 12345678   (testing only, change before real use)

  If other devices can't connect, allow Python through your
  firewall (Windows: "Allow access" when prompted).
  Stop the server with Ctrl+C.
================================================================
""")
os.execv(py, [py, "manage.py", "runserver", f"0.0.0.0:{port}"])
