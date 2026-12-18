# 보드 A (플레이어 1 + 게임 서버)
# 프로세스 3개: 수신(top half, 이 파일) / 게임 계산(bottom half) / 웹 서버
import json
import multiprocessing as mp
import queue
import select
import socket

from game import run_game
from web import run_web

PORT_B = 5005  # 보드 B가 접속하는 포트


def main():
    ctx = mp.get_context("fork" if "fork" in mp.get_all_start_methods() else "spawn")
    events = ctx.Queue()           # top half -> bottom half
    sounds = ctx.Queue()           # bottom half -> 부저
    shared = ctx.Array("c", 16384)  # 게임 상태 공유 메모리
    ctx.Process(target=run_game, args=(events, sounds, shared), daemon=True).start()
    ctx.Process(target=run_web, args=(events, shared), daemon=True).start()

    # 자식 프로세스를 띄운 뒤에 Bridge를 불러온다 (PC 테스트에서는 없어도 동작)
    try:
        from arduino.app_utils import App, Bridge
    except ImportError:
        App = Bridge = None

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", PORT_B))
    server.listen(2)
    client = {"sock": None, "buf": b""}

    # --- top half: 받아서 큐에 넣기만 한다 ---
    if Bridge:
        def on_input(move, angle, power):
            events.put({"player": 1, "type": "input", "move": move,
                        "angle": angle, "power": power})

        def on_action(name):
            events.put({"player": 1, "type": "action", "name": name})

        Bridge.provide("input", on_input)
        Bridge.provide("action", on_action)

    def drop_client():
        if client["sock"]:
            client["sock"].close()
            client["sock"], client["buf"] = None, b""
            events.put({"player": 2, "type": "input", "move": 0})
            print("[A] 보드 B 연결 끊김", flush=True)

    def poll():
        socks = [server] + ([client["sock"]] if client["sock"] else [])
        readable, _, _ = select.select(socks, [], [], 0.01)
        for s in readable:
            if s is server:
                conn, addr = server.accept()
                first = conn.recv(4096, socket.MSG_PEEK) if select.select([conn], [], [], 0.5)[0] else b""
                if first.startswith(b"GET"):  # App Lab의 확인용 접속은 무시
                    conn.close()
                    continue
                drop_client()
                conn.settimeout(1)
                client["sock"] = conn
                print(f"[A] 보드 B 연결됨: {addr[0]}", flush=True)
            elif s is client["sock"]:
                try:
                    data = s.recv(4096)
                except OSError:
                    data = b""
                if not data:
                    drop_client()
                    continue
                *lines, client["buf"] = (client["buf"] + data).split(b"\n")
                for line in filter(None, lines):  # 빈 줄은 연결 확인용
                    try:
                        ev = json.loads(line)
                        ev["player"] = 2
                        events.put(ev)
                    except (ValueError, TypeError):
                        print(f"[A] 잘못된 메시지: {line!r}", flush=True)

        while True:  # 효과음 전달
            try:
                pid, name = sounds.get_nowait()
            except queue.Empty:
                break
            try:
                if pid == 1 and Bridge:
                    Bridge.notify("sound", name)
                elif pid == 2 and client["sock"]:
                    client["sock"].sendall((json.dumps({"sound": name}) + "\n").encode())
            except OSError:
                drop_client()

    print(f"[A] 보드 B 대기 중 (포트 {PORT_B})", flush=True)
    if App:
        App.run(user_loop=poll)
    else:
        while True:
            poll()


if __name__ == "__main__":
    main()
