import http.server
import json
import os
import socketserver
import subprocess
import threading

PORT = 8765
STATE_FILE = "/tmp/cephalon_state.json"

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CEPHALON HUD</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #000000;
    color: #fff4b8;
    font-family: 'Hack', monospace;
    padding: 0;
    margin: 0;
    height: 100vh;
    width: 100vw;
    overflow: hidden;
    user-select: none;
  }
  .hud-frame {
    position: relative;
    height: 100%;
    padding: 10px 13px 11px 13px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: #050807;
    border: 1.5px solid #00b875;
    border-top: 1px solid #00e68a;
    box-shadow: inset 0 0 14px rgba(0, 184, 117, 0.12);
    clip-path: polygon(
      0% 0%, 100% 0%, 100% calc(100% - 12px),
      calc(100% - 12px) 100%, 0% 100%
    );
  }
  .hud-frame::before {
    content: "";
    position: absolute;
    inset: 0;
    background: repeating-linear-gradient(
      0deg,
      rgba(0, 184, 117, 0.03) 0px,
      rgba(0, 184, 117, 0.03) 1px,
      transparent 1px,
      transparent 3px
    );
    pointer-events: none;
  }
  .header-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid rgba(0, 184, 117, 0.45);
    padding-bottom: 5px;
  }
  .status {
    font-family: 'Hack', monospace;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: #00e68a;
  }
  .tag {
    font-family: 'Hack', monospace;
    font-size: 10px;
    font-weight: 700;
    color: #f47b20;
    letter-spacing: 1px;
  }
  .bars {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    height: 26px;
    background: #000000;
    border: 1px solid rgba(244, 123, 32, 0.45);
    padding: 4px 10px;
    margin: 7px 0;
  }
  .bar {
    width: 7px;
    height: 3px;
    background: linear-gradient(180deg, #fff4b8 0%, #ff9e2c 45%, #f47b20 100%);
    box-shadow: 0 0 5px rgba(244, 123, 32, 0.55);
    transition: height 0.07s steps(4);
  }
  .msg {
    font-family: 'Hack', monospace;
    font-size: 11.5px;
    line-height: 1.4;
    color: #fff4b8;
    flex-grow: 1;
    overflow-y: auto;
    margin-bottom: 8px;
    padding-right: 4px;
  }
  .msg::-webkit-scrollbar { width: 3px; }
  .msg::-webkit-scrollbar-thumb { background: #00b875; }
  .quick-row {
    display: flex;
    gap: 6px;
    margin-bottom: 7px;
  }
  .qbtn {
    flex: 1;
    background: #080d0b;
    color: #00e68a;
    border: 1px solid #00b875;
    padding: 4px 0;
    font-family: 'Hack', monospace;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .qbtn:hover {
    border-color: #f47b20;
    color: #fff4b8;
    background: rgba(244, 123, 32, 0.15);
  }
  .qbtn.danger:hover {
    border-color: #d9432e;
    color: #ff7b6b;
    background: rgba(217, 67, 46, 0.15);
  }
  .input-row {
    display: flex;
    gap: 6px;
  }
  input {
    flex: 1;
    background: #000000;
    border: 1px solid #00b875;
    padding: 5px 8px;
    color: #fff4b8;
    font-family: 'Hack', monospace;
    font-size: 11px;
    outline: none;
  }
  input::placeholder {
    color: rgba(255, 244, 184, 0.4);
  }
  input:focus {
    border-color: #f47b20;
    box-shadow: 0 0 6px rgba(244, 123, 32, 0.35);
  }
  button[type="submit"] {
    background: linear-gradient(180deg, #ff9e2c 0%, #f47b20 100%);
    color: #000000;
    border: none;
    padding: 5px 10px;
    font-family: 'Hack', monospace;
    font-size: 10.5px;
    font-weight: 700;
    cursor: pointer;
    clip-path: polygon(6px 0%, 100% 0%, 100% 100%, 0% 100%, 0% 6px);
  }
  button[type="submit"]:hover {
    background: #fff4b8;
  }
</style>
</head>
<body>
  <div class="hud-frame">
    <div class="header-row">
      <div id="status" class="status">◈ LISTENING</div>
      <div class="tag">SYS//ATLAS</div>
    </div>
    <div id="bars" class="bars"></div>
    <div id="msg" class="msg">Ready, Operator.</div>
    <div class="quick-row">
      <button type="button" class="qbtn" onclick="quickCmd('clear memory')">Reset Memory</button>
      <button type="button" id="toggle-btn" class="qbtn danger" onclick="toggleListener()">Stop Listener</button>
    </div>

    <form class="input-row" onsubmit="sendMsg(event)">
      <input id="prompt" type="text" placeholder="Transmit directive..." autocomplete="off">
      <button type="submit">SEND</button>
    </form>
  </div>

<script>
  const barsEl = document.getElementById('bars');
  const bars = [];
  for (let i = 0; i < 22; i++) {
    const b = document.createElement('div');
    b.className = 'bar';
    barsEl.appendChild(b);
    bars.push(b);
  }

  let currentState = 'listening';
  let tick = 0;

  const labels = {
    listening: ['◈ LISTENING', '#00e68a'],
    recording: ['◈ CAPTURING...', '#ff5c40'],
    thinking:  ['◈ COMPUTING...', '#fff4b8'],
    speaking:  ['◈ TRANSMITTING', '#f47b20'],
    stopped:   ['◈ OFFLINE', '#4a6359']
  };

  setInterval(() => {
    tick += 0.42;
    const active = ['recording', 'speaking', 'thinking'].includes(currentState);
    bars.forEach((b, i) => {
      const h = active ? Math.round(12 + 10 * Math.sin(tick + i * 0.55)) : 3;
      b.style.height = h + 'px';
    });
  }, 60);

  async function poll() {
    try {
      const res = await fetch('/state');
      const data = await res.json();
      currentState = data.state || 'listening';

      const [text, color] = labels[currentState] || ['◈ ONLINE', '#00e68a'];
      const st = document.getElementById('status');
      st.textContent = text;
      st.style.color = color;
      st.style.textShadow = `0 0 8px ${color}66`;

      if (data.msg) {
        document.getElementById('msg').textContent = data.msg;
      }

      const btn = document.getElementById('toggle-btn');
      if (btn) {
        const isStopped = currentState === 'stopped';
        btn.textContent = isStopped ? 'Start Listener' : 'Stop Listener';
        btn.classList.toggle('danger', !isStopped);
      }
    } catch (e) {}
  }

  setInterval(poll, 200);

  async function toggleListener() {
    const cmd = currentState === 'stopped' ? 'start listening' : 'stop listening';
    await quickCmd(cmd);
  }

  async function sendMsg(e) {
    e.preventDefault();
    const input = document.getElementById('prompt');
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    document.getElementById('msg').textContent = 'Operator: ' + text;
    await fetch('/send', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
  }

  async function quickCmd(text) {
    document.getElementById('msg').textContent = 'Directive: ' + text;
    await fetch('/send', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text })
    });
  }
</script>
</body>
</html>
"""

class HUDHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/state":
            data = {"state": "listening", "msg": ""}
            if os.path.exists(STATE_FILE):
                try:
                    with open(STATE_FILE) as f:
                        data = json.load(f)
                except Exception:
                    pass
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode())

    def do_POST(self):
        if self.path == "/send":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode())
            text = body.get("text", "").strip()
            if text:
                with open(STATE_FILE, "w") as f:
                    json.dump({"state": "thinking", "msg": f"You: {text}"}, f)
                safe = text.replace('"', '\\"')
                threading.Thread(
                    target=lambda: subprocess.run(
                        ["bash", "-c", f'source ~/.bashrc && cephalonvc --text "{safe}"'],
                        env={**os.environ, "NO_FASTFETCH": "1"}
                    ),
                    daemon=True
                ).start()
            self.send_response(200)
            self.end_headers()

class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True

if __name__ == "__main__":
    with ReusableTCPServer(("127.0.0.1", PORT), HUDHandler) as httpd:
        print(f"CEPHALON HUD running at http://127.0.0.1:{PORT}")
        httpd.serve_forever()
