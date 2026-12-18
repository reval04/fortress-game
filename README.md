# Fortress Game

Arduino Uno Q 2대로 하는 2D 실시간 포트리스 (스마트센서 텀프로젝트)

## 구성

| 파일 | 역할 |
|---|---|
| `board_a/main.py` | 수신 (top half), 보드 B 접속 |
| `board_a/game.py` | 물리, 충돌, 체력 (bottom half, 별도 프로세스) |
| `board_a/web.py` | 웹 서버와 임시 화면 (별도 프로세스) |
| `board_b/main.py` | 보드 B의 입력을 A로 전달 |

## 실행 (App Lab)

1. 보드 A: 앱의 `python/`에 `board_a/`의 파일 3개를 넣고, `app.yaml`에 포트를 추가합니다.
   ```yaml
   ports:
     - 8000
     - 5005
   ```
2. 보드 B: `python/main.py`에 `board_b/main.py`를 넣고 `192.168.0.10`을 보드 A의 IP로 바꿉니다.
3. 두 보드와 노트북을 같은 Wi-Fi에 연결하고 A, B 순서로 Run 합니다.
4. `http://보드A주소:8000`에 접속합니다. 2번 플레이어는 뒤에 `?p=2`를 붙입니다.

키보드: A/D 이동, W/S 각도, Q/E 강도, F 장전, Space 발사, J 점프, B 바람, R 다시

## MCU 연동 규격

| 방향 | 호출 | 값 |
|---|---|---|
| MCU → 파이썬 | `Bridge.notify("input", move, angle, power)` | move -1/0/1, angle 0~90, power 0~100. 바뀔 때만 |
| MCU → 파이썬 | `Bridge.notify("action", name)` | `load`, `unload`, `fire`, `jump`, `blow` |
| 파이썬 → MCU | MCU가 `sound` 함수를 `Bridge.provide`로 등록 | `load`, `fire`, `hit` |

## 상태

- 노트북에서 2인 입력 흐름 확인
- 실제 보드, Bridge, 브라우저 화면은 미확인
