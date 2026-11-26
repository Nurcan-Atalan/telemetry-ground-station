"""Minimal receiver to verify the simulator works (week 2 will replace this)."""
import json
import socket

HOST, PORT = "127.0.0.1", 5005

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
print(f"Listening on {HOST}:{PORT} ...")

try:
    while True:
        data, _ = sock.recvfrom(4096)
        packet = json.loads(data.decode("utf-8"))
        print(f"#{packet['seq']}  alt={packet['altitude_m']} m  "
              f"speed={packet['speed_ms']} m/s  batt={packet['battery_pct']}%")
except KeyboardInterrupt:
    print("\nReceiver stopped.")
finally:
    sock.close()
