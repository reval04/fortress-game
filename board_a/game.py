# 게임 계산 프로세스 (bottom half): 큐에서 이벤트를 꺼내 물리와 충돌을 처리한다.
import json
import math
import queue
import time

WIDTH, HEIGHT = 800, 400
GRAVITY = 200
MOVE_SPEED = 120
JUMP_SPEED = 130
HIT_RADIUS = 25
DAMAGE = 20
WIND_PUSH = 80
TICK = 1 / 30


def new_player(x):
    return {"x": x, "y": 0.0, "vy": 0.0, "hp": 100, "move": 0,
            "angle": 45, "power": 70, "loaded": False}


def new_state():
    return {"players": {1: new_player(100), 2: new_player(700)},
            "bullets": [], "winner": None}


def facing(pid):
    return 1 if pid == 1 else -1


def clamp(value, low, high):
    return max(low, min(high, value))


def apply_event(state, ev, sounds):
    """ev 예: {"player":1,"type":"input","move":-1,"angle":45,"power":70}
              {"player":2,"type":"action","name":"fire"}"""
    pid = ev["player"]
    p = state["players"][pid]
    if ev["type"] == "input":
        p["move"] = clamp(int(ev.get("move", p["move"])), -1, 1)
        p["angle"] = clamp(int(ev.get("angle", p["angle"])), 0, 90)
        p["power"] = clamp(int(ev.get("power", p["power"])), 0, 100)
        return

    name = ev["name"]
    if name == "reset":
        state.update(new_state())
    elif state["winner"]:
        return
    elif name == "load":
        p["loaded"] = True
        sounds.put((pid, "load"))
    elif name == "unload":  # MCU 타이머가 만료되면 보냄
        p["loaded"] = False
    elif name == "fire" and p["loaded"]:
        speed = p["power"] * 6
        rad = math.radians(p["angle"])
        state["bullets"].append({
            "x": p["x"], "y": p["y"] + 20,
            "vx": facing(pid) * speed * math.cos(rad),
            "vy": speed * math.sin(rad),
            "owner": pid,
        })
        p["loaded"] = False
        sounds.put((pid, "fire"))
    elif name == "jump" and p["y"] == 0:
        p["vy"] = JUMP_SPEED
    elif name == "blow":  # 날아오는 상대 포탄을 밀어냄
        for b in state["bullets"]:
            if b["owner"] != pid:
                b["vx"] += facing(pid) * WIND_PUSH


def step(state, dt, sounds):
    if state["winner"]:
        return
    for pid, p in state["players"].items():
        # 서로 넘어가지 못하게 각자 자기 진영에서만 이동
        low, high = (20, WIDTH / 2 - 40) if pid == 1 else (WIDTH / 2 + 40, WIDTH - 20)
        p["x"] = clamp(p["x"] + p["move"] * MOVE_SPEED * dt, low, high)
        p["vy"] -= GRAVITY * dt
        p["y"] = max(0.0, p["y"] + p["vy"] * dt)
        if p["y"] == 0:
            p["vy"] = 0.0

    alive = []
    for b in state["bullets"]:
        b["vy"] -= GRAVITY * dt
        b["x"] += b["vx"] * dt
        b["y"] += b["vy"] * dt
        target_id = 2 if b["owner"] == 1 else 1
        target = state["players"][target_id]
        if math.hypot(b["x"] - target["x"], b["y"] - target["y"] - 10) < HIT_RADIUS:
            target["hp"] = max(0, target["hp"] - DAMAGE)
            sounds.put((target_id, "hit"))
            if target["hp"] == 0:
                state["winner"] = b["owner"]
        elif b["y"] > 0 and -100 < b["x"] < WIDTH + 100:
            alive.append(b)
    state["bullets"] = alive


def run_game(events, sounds, shared):
    state = new_state()
    next_tick = time.monotonic()
    while True:
        try:  # 다음 틱까지는 이벤트가 오는 즉시 처리
            ev = events.get(timeout=max(0, next_tick - time.monotonic()))
            apply_event(state, ev, sounds)
        except queue.Empty:
            pass
        except (KeyError, ValueError, TypeError) as e:
            print(f"[게임] 잘못된 이벤트 무시: {e!r}", flush=True)
        if time.monotonic() >= next_tick:
            step(state, TICK, sounds)
            shared.value = json.dumps(state).encode()  # 공유 메모리로 웹에 전달
            next_tick = max(next_tick + TICK, time.monotonic())
