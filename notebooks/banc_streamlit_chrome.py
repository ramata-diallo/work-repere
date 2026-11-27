"""Banc local Chromium et Streamlit, utilisé avant et après sur la même machine."""
import argparse
import json
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from uuid import uuid4

import psutil
import websocket


def local_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Browser:
    def __init__(self, endpoint):
        self.ws = websocket.create_connection(endpoint, timeout=20, suppress_origin=True)
        self.message_id = 0

    def send(self, method, **params):
        self.message_id += 1
        current_id = self.message_id
        self.ws.send(json.dumps({"id": current_id, "method": method, "params": params}))
        while True:
            frame = json.loads(self.ws.recv())
            if frame.get("id") == current_id:
                assert "error" not in frame, frame
                return frame.get("result", {})

    def eval(self, expression):
        result = self.send("Runtime.evaluate", expression=expression, returnByValue=True)
        assert "exceptionDetails" not in result, result
        return result["result"].get("value")

    def key(self, key, code):
        for event in ["keyDown", "keyUp"]:
            self.send("Input.dispatchKeyEvent", type=event, key=key, code=key,
                      windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)

    def click(self, label):
        code = f"[...document.querySelectorAll('button')].find(e => e.innerText.trim() === {json.dumps(label)})"
        assert self.eval(f"Boolean(({code}) && !({code}).disabled)")
        self.eval(f"({code}).click()")

    def select(self, label, value):
        widget = ("[...document.querySelectorAll('[data-testid=stMultiSelect]')]"
                  f".find(e => e.querySelector('label')?.innerText.trim() === {json.dumps(label)})")
        expression = f"({widget})?.querySelector('input')"
        assert self.eval(f"Boolean({expression})"), label
        control = f"({widget}).querySelector('[data-baseweb=select]') || ({widget})"
        self.eval(f"({control}).scrollIntoView({{block:'center'}})")
        time.sleep(.20)
        center = self.eval(f"(() => {{const r=({control}).getBoundingClientRect(); return [r.x+20,r.y+r.height/2]}})()")
        for kind in ("mousePressed","mouseReleased"):
            self.send("Input.dispatchMouseEvent",type=kind,x=center[0],y=center[1],button="left",clickCount=1)
        self.eval(f"({expression}).focus()")
        self.send("Input.insertText",text=value)
        option = ("[...document.querySelectorAll('[role=option], [data-baseweb=menu] li')]"
                  f".find(e => e.textContent.trim() === {json.dumps(value)})")
        deadline = time.perf_counter() + 5
        while time.perf_counter() < deadline:
            if self.eval(f"Boolean({option})"):
                self.eval(f"({option}).click()")
                return
            time.sleep(.10)
        input_state = self.eval(f"(() => {{ const input={expression}; return [input.value,input===document.activeElement,input.getAttribute('aria-expanded')]; }})()")
        raise AssertionError((label,input_state,self.eval("document.querySelectorAll('[role=option]').length")))


STATE = r"""(() => {
 const text = document.querySelector('[data-testid=stMain]')?.innerText || '';
 const metrics = [...document.querySelectorAll('[data-testid=stMetricValue]')].map(e=>e.innerText);
 const tables = document.querySelectorAll('[data-testid=stDataFrame]').length;
 const errors = [...document.querySelectorAll('[data-testid=stException], [data-testid=stAlert]')]
   .map(e=>e.innerText.slice(0,180));
 return {metrics,tables,errors,path:location.search,page:text.match(/Page \d+ sur \d+/)?.[0] || null};
})()"""


def watch(browser, proc, start, ready, timeout=140):
    first = None
    peak = 0
    state = {}
    while time.perf_counter() < start + timeout:
        peak = max(peak, proc.memory_info().rss)
        state = browser.eval(STATE)
        if first is None and len(state.get("metrics", [])) >= 4:
            first = round(time.perf_counter() - start, 2)
        if ready(state):
            return {"first_s":first,"complete_s":round(time.perf_counter()-start,2),
                    "rss_peak_mib":round(peak/2**20,1),"state":state}
        time.sleep(.10)
    return {"first_s":first,"complete_s":None,"rss_peak_mib":round(peak/2**20,1),"state":state}


def wait_http(url, expect_json=False):
    end = time.perf_counter() + 35
    while time.perf_counter() < end:
        try:
            with urlopen(url, timeout=1) as response:
                return json.load(response) if expect_json else response.status
        except OSError:
            time.sleep(.1)
    raise TimeoutError(url)


def run(mode, label, db, processed):
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    local = Path("data/processed")
    port, debug_port = local_port(), local_port()
    profile = (local / f"audit_chrome_{uuid4().hex[:8]}").resolve()
    server_url = f"http://127.0.0.1:{port}"
    log = local / f"audit_streamlit_{label}.log"
    env = os.environ | {"MONGO_URI": "mongodb://127.0.0.1:27017", "MONGO_DB": db,
                        "WR_PROCESSED_DIR": str(Path(processed).resolve()), "PYTHONUTF8":"1",
                        "PYTHONDONTWRITEBYTECODE":"1"}
    browser_proc = None
    with log.open("w", encoding="utf8") as out:
        started = time.perf_counter()
        server = subprocess.Popen([sys.executable,"-B","-m","streamlit","run","dashboard/app.py",
            "--server.address","127.0.0.1","--server.port",str(port),"--server.headless","true",
            "--browser.gatherUsageStats","false"],env=env,stdout=out,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
        proc = psutil.Process(server.pid)
        try:
            wait_http(server_url + "/_stcore/health")
            print("Demarrage serveur:",round(time.perf_counter()-started,2),flush=True)
            browser_proc = subprocess.Popen([chrome,"--headless=new","--disable-gpu",
                *(["--window-size=1440,900"] if mode == "verifier" else []),
                "--disable-background-networking","--disable-extensions","--no-first-run",
                "--disable-component-update","--disable-sync","--no-default-browser-check",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
                "--remote-debugging-address=127.0.0.1",f"--remote-debugging-port={debug_port}",
                f"--user-data-dir={profile}","about:blank"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)
            page = wait_http(f"http://127.0.0.1:{debug_port}/json/list",True)[0]
            browser = Browser(page["webSocketDebuggerUrl"])
            def ready(s):
                if len(s["metrics"]) != 4 or s["tables"] < 2:
                    return False
                if mode == "avant":
                    return True
                total = int("".join(ch for ch in s["metrics"][0] if ch.isdigit()))
                return (s["page"] or "").endswith(" sur " + str(math.ceil(total / 50)))
            for passage in (["froid"] if mode == "verifier" else ["froid","chaud"]):
                t = time.perf_counter()
                browser.send("Page.navigate",url=server_url+"/?audit="+passage)
                result = watch(browser,proc,t,lambda s: s["path"]=="?audit="+passage and ready(s),95)
                print(passage,json.dumps(result,ensure_ascii=False),flush=True)
            original=browser.eval(STATE)["metrics"]
            input_selector = "document.querySelector('[data-testid=stSidebar] [data-testid=stTextInput] input')"
            if mode in {"avant", "apres"} and browser.eval(f"Boolean({input_selector})"):
                browser.eval(f"({input_selector}).focus()")
                browser.send("Input.insertText",text="cuisinier")
                t=time.perf_counter()
                browser.key("Enter",13)
                result=watch(browser,proc,t,lambda s: ready(s) and s["metrics"]!=original,35)
                print("recherche",json.dumps(result,ensure_ascii=False),flush=True)
            if mode == "apres":
                assert result["complete_s"] is not None, result
                assert browser.eval(STATE)["page"].startswith("Page 1 ")
                t=time.perf_counter()
                browser.click("Suivante")
                result=watch(browser,proc,t,lambda s: ready(s) and (s["page"] or "").startswith("Page 2 "),25)
                assert result["complete_s"] is not None, result
                print("pagination",json.dumps(result,ensure_ascii=False),flush=True)
                browser.click("Précédente")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: (s["page"] or "").startswith("Page 1 "),20)["complete_s"] is not None
                browser.click("Dernière")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: ready(s) and s["page"].split()[1] == s["page"].split()[3],20
                             )["complete_s"] is not None
                browser.click("Première")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: (s["page"] or "").startswith("Page 1 "),20)["complete_s"] is not None
                browser.click("Réinitialiser les filtres")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: s["metrics"] == original,25)["complete_s"] is not None
            if mode in {"apres","verifier"}:
                browser.select("Métier","Enseignante / Enseignant")
                selected = watch(browser,proc,time.perf_counter(),
                                 lambda s: ready(s) and s["metrics"][1] == "1",25)
                assert selected["complete_s"] is not None, selected
                print("metier",json.dumps(selected,ensure_ascii=False),flush=True)
                browser.select("Source","region_idf")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: s["metrics"] and s["metrics"][0]=="0",20)["complete_s"] is not None
                print("Filtre Métier + Source et résultat vide vérifiés.",flush=True)
                browser.click("Réinitialiser les filtres")
                assert watch(browser,proc,time.perf_counter(),
                             lambda s: ready(s) and s["metrics"] == original,25)["complete_s"] is not None
        finally:
            for process in (browser_proc,server):
                if process is not None:
                    process.terminate()
                    process.wait(timeout=20)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("avant","apres","controle","verifier"))
    parser.add_argument("label")
    parser.add_argument("--db",default="work_repere")
    parser.add_argument("--processed",default="data/processed")
    args=parser.parse_args()
    run(args.mode,args.label,args.db,args.processed)
