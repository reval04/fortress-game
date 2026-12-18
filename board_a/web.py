# 웹 서버 프로세스: 화면을 보내주고, 키보드 테스트 입력을 받는다.
# 팀원 3의 화면이 나오면 PAGE만 바꾸면 된다. (/state, /cmd 주소는 유지)
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

PORT = 8000

PAGE = """<!DOCTYPE html><meta charset="utf-8"><title>Fortress</title>
<canvas id="c" width="800" height="400" style="background:#dff"></canvas>
<p>A/D 이동, W/S 각도, Q/E 강도, F 장전, Space 발사, J 점프, B 바람, R 다시<br>
2번 플레이어로 조작하려면 주소 뒤에 ?p=2</p>
<script>
const me = new URLSearchParams(location.search).get('p') || 1;
const ctx = document.getElementById('c').getContext('2d');
let angle = 45, power = 70, move = 0;
const send = q => fetch(`/cmd?p=${me}&${q}`);
const input = () => send(`type=input&move=${move}&angle=${angle}&power=${power}`);
onkeydown = e => {
  const k = e.code;
  if (k === 'KeyA') move = -1; else if (k === 'KeyD') move = 1;
  else if (k === 'KeyW') angle = Math.min(90, angle + 3);
  else if (k === 'KeyS') angle = Math.max(0, angle - 3);
  else if (k === 'KeyE') power = Math.min(100, power + 3);
  else if (k === 'KeyQ') power = Math.max(0, power - 3);
  else {
    const name = {KeyF:'load', Space:'fire', KeyJ:'jump', KeyB:'blow', KeyR:'reset'}[k];
    if (name && !e.repeat) send(`type=action&name=${name}`);
    return;
  }
  input();
};
onkeyup = e => { if (e.code === 'KeyA' || e.code === 'KeyD') { move = 0; input(); } };
async function draw() {
  try {
    const s = await (await fetch('/state')).json();
    ctx.clearRect(0, 0, 800, 400);
    ctx.fillStyle = '#585'; ctx.fillRect(0, 380, 800, 20);
    for (const [id, p] of Object.entries(s.players)) {
      const y = 380 - p.y, dir = id == 1 ? 1 : -1, r = p.angle * Math.PI / 180;
      ctx.fillStyle = id == 1 ? '#c33' : '#33c';
      ctx.fillRect(p.x - 15, y - 20, 30, 20);
      ctx.beginPath(); ctx.moveTo(p.x, y - 20);
      ctx.lineTo(p.x + dir * 30 * Math.cos(r), y - 20 - 30 * Math.sin(r)); ctx.stroke();
      ctx.fillText(`P${id} HP ${p.hp} 각도 ${p.angle} 강도 ${p.power} ${p.loaded ? '장전됨' : ''}`,
                   id == 1 ? 10 : 600, 20);
    }
    ctx.fillStyle = '#000';
    for (const b of s.bullets) { ctx.beginPath(); ctx.arc(b.x, 380 - b.y, 5, 0, 7); ctx.fill(); }
    if (s.winner) ctx.fillText(`P${s.winner} 승리! (R: 다시)`, 360, 150);
  } catch (e) {}
  setTimeout(draw, 40);
}
draw();
</script>"""


def run_web(events, shared):
    class Handler(BaseHTTPRequestHandler):
        timeout = 0.5  # 빈 연결이 서버를 붙잡지 않게

        def reply(self, body, content_type):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/state":
                self.reply(shared.value or b"{}", "application/json")
            elif url.path == "/cmd":
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                q["player"] = 2 if q.pop("p", "1") == "2" else 1
                if q.get("type") in ("input", "action"):
                    events.put(q)
                self.reply(json.dumps({"ok": True}).encode(), "application/json")
            else:
                self.reply(PAGE.encode(), "text/html; charset=utf-8")

        def log_message(self, *args):
            pass

    print(f"[웹] {PORT}번 포트 시작", flush=True)
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
