"""Run with the local server running and the practice file generated."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge",headless=True)
        page = browser.new_page(viewport={"width":1366,"height":850},accept_downloads=True)
        page.add_init_script("""{
          const original = OscillatorNode.prototype.start;
          window.played = [];
          OscillatorNode.prototype.start = function(at) {
            window.played.push([this.frequency.value,at]);
            return original.call(this,at);
          }
        }""")
        errors,requests = [],[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        page.on("console",lambda msg:print(msg.text) if msg.type=="error" else None)
        page.goto("http://127.0.0.1:8765/")
        page.set_default_timeout(10000)
        click=lambda id:page.click("#"+id)
        def select(name,value):
            page.select_option(f'[name="{name}"]',value)
        def download(id):
            with page.expect_download() as info:
                if id=="save":
                    click(id)
                else:
                    click("export")
                    page.click(f'[data-ext="{id}"]')
            return info.value.path().read_bytes()
        page.screenshot(path="tests/empty.png")
        click("settings")
        page.click("#prefs [data-close]")
        click("demo")
        page.wait_for_function("document.querySelector('#status').textContent.includes('Распознано')",timeout=180000)
        page.screenshot(path="tests/loaded.png")
        print(ascii(page.inner_text("#status")))
        data=json.loads(download("save"))
        assert len(data["notes"])>=10
        note=data["notes"][0]
        tab=page.locator("#tab").bounding_box()
        page.mouse.click(tab["x"]+42+(tab["width"]-60)*note["start"]/9.9,
                         tab["y"]+39+(tab["height"]-54)*(note["string"]-1)/5)
        page.wait_for_selector("#edit")
        page.select_option("#options",index=1)
        page.click("#noteForm .primary")
        page.wait_for_selector("#edit",state="hidden")
        assert json.loads(download("save"))["notes"][0]["locked"]
        click("undo");click("home")
        click("more")
        assert page.inner_text("#zoom")=="160%"
        click("less"); click("fit")
        for mode in ["original","synth","both"]:
            page.select_option("#mix",mode)
            page.select_option("#speed","0.5×")
            click("play")
            page.wait_for_timeout(600)
            assert page.eval_on_selector("#player","a=>!a.paused && a.currentTime>0 && a.preservesPitch && a.playbackRate===.5")
            click("play");click("stop")
        click("home")
        box=page.locator("#wave").bounding_box()
        page.mouse.move(box["x"]+80,box["y"]+60)
        page.mouse.down()
        page.mouse.move(box["x"]+160,box["y"]+60,steps=6)
        page.mouse.up()
        assert page.is_visible("#clear")
        click("loop");click("play")
        page.wait_for_timeout(2400)
        assert page.eval_on_selector("#player","a=>!a.paused && a.currentTime<1.6")
        click("stop");click("loop");click("clear")
        select("tuning","Drop D");select("capo","2");select("mode","minimal")
        page.wait_for_timeout(400)
        click("add")
        page.fill("#pitch","62")
        page.fill("#start","0.01")
        page.fill("#length","0.1")
        page.check("#lock")
        click("preview")
        page.click("#noteForm .primary")
        page.wait_for_selector("#edit",state="hidden")
        edited=json.loads(download("save"))
        assert edited["notes"][0]["midi"]==62 and edited["notes"][0]["locked"]
        click("undo");page.wait_for_timeout(180)
        assert len(json.loads(download("save"))["notes"])==len(data["notes"])
        click("redo");page.wait_for_timeout(180)
        project=download("json")
        for k,header in [("txt",b"TabForge"),("mid",b"MThd"),("pdf",b"%PDF")]:
            assert download(k).startswith(header)
        page.set_input_files("#file","tests/audio/quiet.wav")
        page.wait_for_function("document.getElementById('filename').textContent==='quiet.wav'")
        count=sum("/api/run?" in r for r in requests)
        page.set_input_files("#file",dict(name="test.json",mimeType="application/json",buffer=project))
        page.wait_for_function("document.querySelector('#status').textContent.includes('восстановлен')")
        restored=json.loads(download("save"))
        for k in ("notes","config","audio"):
            assert restored[k]==edited[k],k
        assert count==sum("/api/run?" in r for r in requests)
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowUp")
        page.wait_for_timeout(200)
        page.keyboard.press("Delete")
        page.wait_for_timeout(200)
        assert len(json.loads(download("save"))["notes"])==len(data["notes"])
        page.set_viewport_size({"width":1080,"height":720})
        page.screenshot(path="tests/small.png")
        select("tuning","custom")
        page.fill('input[name=custom]',"63 58 54 49 44 39")
        page.locator('input[name=custom]').blur()
        page.wait_for_timeout(250)
        assert json.loads(download("save"))["config"]["custom"]==[63,58,54,49,44,39]
        for speed in [".25","0.5","0.75","1","1.25","1.5"]:
            page.select_option("#speed",("0"+speed if speed.startswith(".") else speed)+"×")
            assert page.eval_on_selector("#player","a=>a.playbackRate")==float(speed)
        page.locator("#volume").fill(".33")
        assert page.eval_on_selector("#player","a=>a.volume")==.33
        select("algo","pyin")
        click("run")
        page.wait_for_function("document.getElementById('run').textContent.includes('Отменить')")
        click("run")
        page.wait_for_function("document.getElementById('status').textContent.includes('отменён')")
        page.set_viewport_size({"width":1366,"height":850})
        page.set_input_files("#file","tests/audio/strums.wav")
        page.wait_for_function("document.getElementById('filename').textContent==='strums.wav'")
        select("tuning","E");select("capo","0");select("algo","auto")
        page.wait_for_timeout(300)
        click("run")
        page.wait_for_function("document.querySelector('#status').textContent.includes('Распознано')", timeout=60000)
        assert "Am" in page.inner_text("#info"),page.inner_text("#info")
        page.screenshot(path="tests/chords.png")
        saved=download("save")
        rows=json.loads(saved)["notes"]
        assert len(rows)==22 and rows[0]["chord"]=="Am" and rows[2]["chord"]=="E"
        assert rows[0]["string"]!=rows[1]["string"]
        assert b"Am" in download("txt")
        assert b"Am" in download("mid")
        assert download("pdf").startswith(b"%PDF")
        page.select_option("#mix","synth")
        page.select_option("#speed","0.5×")
        page.evaluate("window.played=[]")
        click("play")
        page.wait_for_function("document.querySelector('#info').textContent.includes('E · мажор')")
        played=page.evaluate("window.played")
        assert len(played)>=4
        assert abs(played[0][0]-110)<.01 and abs(played[1][0]-261.63)<.01,played
        assert played[0][1]==played[1][1] and played[2][1]==played[3][1],played
        click("stop")
        page.uncheck('[name="chords"]')
        click("run")
        page.wait_for_function("document.querySelector('#status').textContent.includes('Распознано')",timeout=60000)
        assert all(not n["chord"] for n in json.loads(download("save"))["notes"])
        page.set_input_files("#file",dict(name="chords.json",mimeType="application/json",buffer=saved))
        page.wait_for_function("document.querySelector('#status').textContent.includes('восстановлен')")
        assert page.is_checked('[name="chords"]') and json.loads(download("save"))["notes"]==rows
        assert not errors,errors
        print("Browser OK")
        browser.close()

if __name__=="__main__":
    run()
