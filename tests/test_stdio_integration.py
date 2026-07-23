"""stdio 集成回归测试：真实拉起 `python server.py` 子进程，按宿主方式发
initialize → tools/call，验证三个写 xlsx 的工具都能在限时内回包。

专门防“MCP over stdio 卡死”两类回归：
  1) 响应必须立即 flush（否则宿主一直等回包）→ server.py 的 _FlushWriter。
  2) 重型依赖（openpyxl）必须在事件循环启动前预导入，否则工具调用期间
     惰性 import 会挂起 → server.py 顶部 `import openpyxl`。

运行：python tests/test_stdio_integration.py
"""
import json, subprocess, time, threading, sys
from queue import Queue, Empty

PY_EXE = r"C:/Users/admin/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
SERVER = r"C:/Users/admin/WorkBuddy/AYES/formpilot/server.py"

proc = subprocess.Popen([PY_EXE, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, text=True, bufsize=1)

q: Queue = Queue()
def reader():
    for line in proc.stdout:
        q.put(line)
threading.Thread(target=reader, daemon=True).start()

def send(obj):
    proc.stdin.write(json.dumps(obj) + "\n"); proc.stdin.flush()

def call(name, args, timeout=25):
    cid = f"c-{name}"
    send({"jsonrpc":"2.0","id":cid,"method":"tools/call","params":{"name":name,"arguments":args}})
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            line = q.get(timeout=timeout)
        except Empty:
            return f"HANG (no response in {timeout}s)"
        try:
            msg = json.loads(line)
        except Exception:
            continue
        if msg.get("id") == cid:
            return f"OK in {time.time()-t0:.2f}s"
    return "HANG (gave up)"

log = []
t0 = time.time()
send({"jsonrpc":"2.0","id":"init","method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"1.0"}}})
try:
    line = q.get(timeout=20); log.append(f"[{time.time()-t0:.2f}s] initialize: {'OK' if '\"serverInfo\"' in line else 'BAD'}")
except Empty:
    log.append("initialize: HANG")

send({"jsonrpc":"2.0","method":"notifications/initialized"})

for name, args in [
    ("fill_form", {"template_id":"jiji_discipline","fields":[{"class_name":"高一(3)班","date":"2026-07-24","reason":"眼保健操未做","deduct":2}]}),
    ("create_custom_table", {"table_json":{"name":"社团招新","adapter":"excel","output_filename":"招新_{{club}}","fields":[{"key":"club","label":"社团","type":"string","required":True},{"key":"name","label":"姓名","type":"string"},{"key":"grade","label":"年级","type":"integer"}]},"fields":[{"club":"模联","name":"张三","grade":10},{"club":"街舞","name":"李四","grade":11}]}),
    ("append_rows", {"template_id":"kaoqin","fields":[{"name":"王五","class_name":"高一(2)班","late":1}]}),
]:
    log.append(f"{name}: {call(name, args)}")

proc.terminate()

ok = all("OK" in line for line in log if ":" in line and not line.startswith("["))
with open(r"C:/Users/admin/WorkBuddy/AYES/formpilot/tests/_probe.log", "w", encoding="utf-8") as f:
    f.write("\n".join(log))
print("\n".join(log))
print("RESULT:", "ALL STDIO CALLS OK ✅" if ok else "STDIO HANG DETECTED ❌")
sys.exit(0 if ok else 1)
