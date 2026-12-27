"""Scheduled Instagram Reels. Manual runs are read-only."""
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

TZ = dt.timezone(dt.timedelta(hours=3))
QUEUE = "ig-hh65-81"
PUBLIC = "gecici"
NUMBERS = (*range(65, 105), 106)
REPO = "sorununhayati-rgb/medya"


def slot(now):
    for n in NUMBERS:
        day = dt.date(2026, 12, 26) + dt.timedelta(days=(n-64)//2)
        at = dt.datetime.combine(day, dt.time(19 if n%2 else 13), TZ)
        if -2100 <= (now-at).total_seconds() <= 7200:
            return n, at


def gh(*args):
    return subprocess.check_output(["gh","release",*args,"-R",REPO],
        env={"PATH":os.environ["PATH"],"HOME":os.environ["HOME"],
             "GH_TOKEN":os.environ["GH_TOKEN"]},text=True,timeout=240)


def assets(tag):
    data = json.loads(gh("view",tag,"--json","assets,isDraft"))
    if data["isDraft"] != (tag == QUEUE):
        raise RuntimeError("Release visibility changed")
    return {a["name"] for a in data["assets"] if a["state"].lower()=="uploaded"}


def graph(path, post=False, **params):
    user, token = json.loads(os.environ["IG_PUBLISH"])
    query = urllib.parse.urlencode(params)
    url = "https://graph.facebook.com/" + path
    req = urllib.request.Request(url if post else url+"?"+query,
        data=query.encode() if post else None,headers={"Authorization":"Bearer "+token})
    with urllib.request.urlopen(req,timeout=120) as response:
        return json.load(response)


def video(files,n):
    name, = [f for f in files if f.startswith(f"HarfHarf-{n}-") and f.endswith("-Shorts.mp4")]
    if pathlib.Path(name).name != name or f"{n}.txt" not in files:
        raise RuntimeError("Missing media")
    return name


def main():
    check = os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch"
    target = slot(dt.datetime.now(TZ))
    if not check and not target:
        return
    user,_ = json.loads(os.environ["IG_PUBLISH"])
    if graph(user,fields="username")["username"].lower() != "sorununhayati":
        raise RuntimeError("Unexpected account")
    files = assets(QUEUE)
    if check:
        for k in NUMBERS:
            video(files,k)
        graph(user+"/media",fields="caption",limit="1")["data"]
        assets(PUBLIC)
        print("Account, read access and", len(NUMBERS), "video/caption pairs verified. No post.")
        return
    n,at = target
    name = video(files,n)
    marker = f"sent-{n}.json"
    lock = f"pending-{n}.txt"
    if marker in files:
        print("Already published",n)
        return
    gh("download",QUEUE,"-p",f"{n}.txt")
    caption = pathlib.Path(f"{n}.txt").read_text(encoding="utf-8-sig").strip()
    if not 0 < len(caption) <= 2200:
        raise RuntimeError("Invalid caption")

    def existing():
        for item in graph(user+"/media",fields="caption,permalink",limit="50")["data"]:
            if (item.get("caption") or "").strip().partition("\n")[0] == caption.partition("\n")[0]:
                return item["permalink"]

    def record(link):
        pathlib.Path(marker).write_text(json.dumps({"link":link}))
        gh("upload",QUEUE,marker)
        print("Confirmed",n,link)

    prev = existing()
    if prev:
        record(prev)
        return
    if lock in files:
        raise RuntimeError("Ambiguous publish result. Check Instagram before retry.")
    gh("download",QUEUE,"-p",name)
    try:
        gh("upload",PUBLIC,name,"--clobber")
        url = f"https://github.com/{REPO}/releases/download/{PUBLIC}/"+urllib.parse.quote(name)
        container = graph(user+"/media",True,media_type="REELS",video_url=url,
                          caption=caption,share_to_feed="true",is_ai_generated="true")["id"]
        for _ in range(45):
            time.sleep(15)
            status = graph(container,fields="status_code")["status_code"]
            if status != "IN_PROGRESS":
                break
        if status != "FINISHED":
            raise RuntimeError("Media processing failed")
    finally:
        if name in assets(PUBLIC):
            gh("delete-asset",PUBLIC,name,"--yes")
    time.sleep(max(0,(at-dt.datetime.now(TZ)).total_seconds()))
    prev = existing()
    if prev:
        record(prev)
        return
    if slot(dt.datetime.now(TZ)) != target:
        raise RuntimeError("Outside slot")
    pathlib.Path(lock).write_text(at.isoformat())
    gh("upload",QUEUE,lock)
    media = graph(user+"/media_publish",True,creation_id=container)["id"]
    record(graph(media,fields="permalink")["permalink"])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        os.chdir(temp)
        main()

