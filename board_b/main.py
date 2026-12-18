# 보드 B (플레이어 2): 내 MCU 입력을 보드 A로 보내고, 효과음 신호를 받는다.
import json
import os
import select
import socket
import time

HOST = os.environ.get("BOARD_A", "192.168.0.10")  # ← 보드 A의 IP로 바꾸기
PORT = 5005

try:
    from arduino.app_utils import App, Bridge
except ImportError:  # PC 테스트
    App = Bridge = None

link = {"sock": None, "buf": b""}


def close():
    if link["sock"]:
        link["sock"].close()
    link["sock"], link["buf"] = None, b""


def send(msg):
    sock = link["sock"]
    if not sock:
        return
    try:
        sock.sendall((json.dumps(msg) + "\n").encode())
    except OSError:
        close()


def on_input(move, angle, power):
    send({"type": "input", "move": move, "angle": angle, "power": power})


def on_action(name):
    send({"type": "action", "name": name})


def poll():
    if not link["sock"]:
        try:
            sock = socket.create_connection((HOST, PORT), timeout=3)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.sendall(b"\n")
            link["sock"] = sock
            print("[B] 보드 A에 연결됨", flush=True)
        except OSError as e:
            print(f"[B] 연결 실패, 1초 뒤 재시도: {e}", flush=True)
            time.sleep(1)
        return
    sock = link["sock"]
    if not select.select([sock], [], [], 0.01)[0]:
        return
    try:
        data = sock.recv(4096)
    except OSError:
        data = b""
    if not data:
        close()
        return
    *lines, link["buf"] = (link["buf"] + data).split(b"\n")
    for line in lines:
        name = json.loads(line)["sound"]
        print(f"[B] 효과음: {name}", flush=True)
        if Bridge:
            Bridge.notify("sound", name)


if App:
    Bridge.provide("input", on_input)
    Bridge.provide("action", on_action)
    App.run(user_loop=poll)
else:
    while True:
        poll()
