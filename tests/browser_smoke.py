"""Rerunnable Chromium acceptance suite using a synthetic notebook on loopback."""
from __future__ import annotations

import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
PREFIX="/apps/noteweave/"
ASSETS={"","index.html","src/app.js","src/core.js","src/demo.js","src/i18n.js","src/style.css","assets/mark.svg"}
KEY="noteweave-vault-v1"
checks=0


class FixtureServer(SimpleHTTPRequestHandler):
    def translate_path(self,path):
        relative=urlsplit(path).path
        if not relative.startswith(PREFIX):return str(ROOT/"__missing__")
        asset=relative.removeprefix(PREFIX)
        return str(ROOT/(asset or "index.html")) if asset in ASSETS else str(ROOT/"__missing__")
    def log_message(self,*_):pass


def eq(locator,value):
    global checks
    expect(locator).to_have_text(str(value))
    checks+=1


def check(value,why):
    global checks
    assert value,why
    checks+=1


def file_download(page,caption):
    with page.expect_download() as job:
        page.get_by_role("button",name=caption,exact=True).click()
    artifact=job.value
    return artifact.suggested_filename,artifact.path().read_bytes()


def upload(page,obj):
    page.locator("#import-file").set_input_files({
        "name":"fixture.json","mimeType":"application/json","buffer":json.dumps(obj,ensure_ascii=False).encode(),
    })


def desktop(context,url,images):
    page=context.new_page()
    errors,requests=[],[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)
    page.on("request",lambda req:requests.append(req.url))
    page.goto(url)
    check(page.title()=="NoteWeave · Local Markdown notebook","desktop title")
    eq(page.locator("#save-state"),"Demo notebook")
    eq(page.locator("#note-count"),"3 notes")
    eq(page.locator("#preview h1"),"A quiet release")
    check(page.locator(".task").count()==4,"real sample task list")
    check(page.evaluate("document.documentElement.scrollWidth===document.documentElement.clientWidth"),"no desktop overflow")
    if images:page.screenshot(path=images/"desktop.png",full_page=True,animations="disabled")

    page.locator("#new-note").click()
    page.locator("#title").fill("Bench fixture")
    page.locator("#tags").fill("Testing, testing, local")
    source=(
        "# Test body\n\n**bold** and *italic*\n\n"
        "<script>window.nwUnsafe=true</script>\n\n"
        "![r](https://invalid.test/image.png)\n\n"
        "[bad](javascript:alert) [valid](https://invalid.test/page)\n\n"
        "- [x] Done\n- [ ] Todo\n\n```js\n<svg onload='x'>\n```"
    )
    page.locator("#markdown").fill(source)
    eq(page.locator("#preview h1"),"Test body")
    eq(page.locator("#preview strong"),"bold")
    eq(page.locator("#preview em"),"italic")
    check(page.locator("#preview img, #preview script, #preview svg").count()==0,"raw HTML and image syntax inert")
    check(page.locator("#preview a").count()==1 and page.locator("#preview a").get_attribute("href")=="https://invalid.test/page","only valid clickable text")
    expect(page.locator("#preview")).to_contain_text("<script>window.nwUnsafe=true</script>")
    check(page.evaluate("window.nwUnsafe") is None,"HTML never executed")
    eq(page.locator("#save-state"),"Saved in this browser")
    saved=page.evaluate(f"JSON.parse(localStorage.getItem('{KEY}'))")
    authored=next(note for note in saved["notes"] if note["title"]=="Bench fixture")
    check(authored["tags"]==["Testing","local"] and authored["markdown"]==source,"save exact content and canonical tags")
    filename,content=file_download(page,"Markdown")
    check(filename=="Bench fixture.md" and content.decode()==source,"actual Markdown download exact")
    page.reload()
    eq(page.locator("#note-count"),"4 notes")
    check(page.locator("#title").input_value()=="Bench fixture","reloaded text preserved")
    eq(page.locator("#preview h1"),"Test body")

    page.locator("#query").fill("bench fixture")
    expect(page.locator(".note-control")).to_have_count(1)
    page.locator("#query").fill("")
    page.locator('.tag-chip[data-tag="local"]').click()
    expect(page.locator(".note-control")).to_have_count(1)
    page.locator("#tag-clear").click()
    expect(page.locator(".note-control")).to_have_count(4)
    page.locator("#sort").select_option("title")
    check(page.locator(".note-control strong").first.inner_text()=="Bench fixture","title order")

    page.locator("#vault").click()
    filename,content=file_download(page,"Download vault JSON")
    raw=json.loads(content)
    check(filename=="noteweave-backup.json" and len(raw["notes"])==4,"actual full backup download")
    edited={**authored,"title":"Copied title"}
    fixture={"format":"noteweave.v1","notes":[authored,edited]}
    upload(page,fixture)
    expect(page.locator("#import-error")).to_contain_text("Duplicate")
    check(page.get_by_role("button",name="Merge notes").count()==0,"invalid import cannot mutate vault")
    fixture={"format":"noteweave.v1","notes":[edited,next(n for n in raw["notes"] if n["id"]!=authored["id"]),{
        "id":"import-n1","title":"Imported only","markdown":"# Added","tags":["testing"],"created":1000,"updated":1000,
    }]}
    upload(page,fixture)
    expect(page.get_by_role("button",name="Merge notes")).to_be_visible()
    page.get_by_role("button",name="Merge notes").click()
    eq(page.locator("#note-count"),"6 notes")
    stored=page.evaluate(f"JSON.parse(localStorage.getItem('{KEY}'))")
    copy=next(n for n in stored["notes"] if n["title"]=="Copied title")
    check(copy["id"]!=authored["id"] and any(n["id"]==authored["id"] for n in stored["notes"]),"merge preserves both conflicting IDs")

    page.locator("#vault").click()
    fixture={"format":"noteweave.v1","notes":[{"id":"replace-1","title":"New vault","markdown":"# Replace fixture","tags":[],"created":1000,"updated":1000}]}
    upload(page,fixture)
    page.get_by_role("button",name="Replace notebook").click()
    eq(page.locator("#dialog-title"),"Replace your entire notebook?")
    page.get_by_role("button",name="Cancel").click()
    eq(page.locator("#note-count"),"6 notes")
    upload(page,fixture)
    page.get_by_role("button",name="Replace notebook").click()
    page.get_by_role("button",name="Replace now").click()
    eq(page.locator("#note-count"),"1 note")
    eq(page.locator("#preview h1"),"Replace fixture")
    page.locator("#delete-note").click()
    eq(page.locator("#dialog-title"),"Delete note?")
    page.get_by_role("button",name="Cancel").click()
    eq(page.locator("#note-count"),"1 note")
    page.locator("#delete-note").click()
    page.get_by_role("button",name="Delete",exact=True).click()
    eq(page.locator("#note-count"),"0 notes")
    expect(page.locator("#empty-note")).to_be_visible()
    page.evaluate("document.activeElement?.blur()")
    page.reload()
    eq(page.locator("#note-count"),"0 notes")
    expect(page.locator("#empty-note")).to_be_visible()
    check(not errors,errors)
    origin=urlsplit(url).netloc
    check(all(urlsplit(r).netloc==origin for r in requests),requests)


def concurrency(context,url):
    a=context.new_page();b=context.new_page()
    a.goto(url);b.goto(url)
    a.locator("#new-note").click();a.locator("#title").fill("Tab A note")
    eq(a.locator("#save-state"),"Saved in this browser")
    eq(b.locator("#save-state"),"Memory only")
    expect(b.locator("#storage-warning")).to_contain_text("Another tab")
    b.locator("#new-note").click();b.locator("#title").fill("Tab B unsaved")
    eq(b.locator("#save-state"),"Memory only")
    raw=a.evaluate(f"localStorage.getItem('{KEY}')")
    check("Tab A note" in raw and "Tab B unsaved" not in raw,"cross-tab changes not silently overwritten")
    b.locator("#vault").click()
    _,content=file_download(b,"Download vault JSON")
    check("Tab B unsaved" in content.decode(),"paused storage still offers current backup")
    a.close();b.close()


def unreadable(context,url):
    page=context.new_page()
    page.goto(url)
    page.evaluate(f"localStorage.setItem('{KEY}','not-valid-json')")
    page.reload()
    eq(page.locator("#save-state"),"Memory only")
    page.locator("#new-note").click();page.locator("#title").fill("Recovery draft")
    check(page.evaluate(f"localStorage.getItem('{KEY}')")=="not-valid-json","broken saved data left untouched")
    page.locator("#vault").click()
    _,content=file_download(page,"Download stored data")
    check(content==b"not-valid-json","explicit recovery download")
    page.get_by_role("button",name="Resume local saving").click()
    eq(page.locator("#dialog-title"),"Replace the browser’s saved copy?")
    page.get_by_role("button",name="Save current notebook locally").click()
    eq(page.locator("#save-state"),"Saved in this browser")
    check("Recovery draft" in page.evaluate(f"localStorage.getItem('{KEY}')"),"explicitly recovered storage")
    page.close()


def mobile(context,url,images):
    page=context.new_page()
    page.goto(url)
    eq(page.locator(".intro h1"),"Блокнот")
    eq(page.locator("#preview h1"),"Тихий релиз")
    check(not page.locator("#library-details").evaluate("a=>a.open"),"mobile library initially collapsed")
    check(page.evaluate("document.documentElement.scrollWidth===document.documentElement.clientWidth"),"mobile no overflow")
    if images:page.screenshot(path=images/"mobile.png",full_page=True,animations="disabled")
    page.locator("#library-details summary").tap()
    page.locator('[data-note="sample-design"]').tap()
    eq(page.locator("#preview h1"),"Рабочая эстетика")
    page.locator("#new-note").tap()
    page.locator("#title").fill("Мобильная заметка")
    page.locator("#markdown").fill("# Набросок\n\nТекст")
    page.locator("#view-preview").tap()
    eq(page.locator("#preview h1"),"Набросок")
    eq(page.locator("#save-state"),"Сохранено в браузере")
    for locale in ["ru","en"]:
        if locale=="en":page.locator("#lang").tap()
        for width in [320,360,390,540,768]:
            page.set_viewport_size({"width":width,"height":844})
            check(page.evaluate("document.documentElement.scrollWidth===document.documentElement.clientWidth"),f"no overflow at {width}px ({locale})")
    eq(page.locator(".intro h1"),"Notebook")
    check(page.locator("#title").input_value()=="Мобильная заметка","language changes UI, not notes")
    page.close()


def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--chromium",type=Path);cli.add_argument("--screenshots",type=Path);args=cli.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),FixtureServer)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}{PREFIX}"
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=str(args.chromium.resolve()) if args.chromium else None)
            print("Chromium",browser.version)
            for fn in [desktop,concurrency,unreadable]:
                ctx=browser.new_context(viewport={"width":1440,"height":920},locale="en-US",accept_downloads=True)
                if fn is desktop:fn(ctx,url,args.screenshots)
                else:fn(ctx,url)
                ctx.close()
            ctx=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,locale="ru-RU",accept_downloads=True)
            mobile(ctx,url,args.screenshots);ctx.close();browser.close()
    finally:server.shutdown();server.server_close()
    print(f"{checks} counted Chromium assertions plus locator checks; {PREFIX}.")


if __name__=="__main__":run()
