"""부튜브 알림. 기존 notified_videos.json을 보존하세요."""
import json
import os
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL = "UCB3QxNRzHJ3dvGToURKDE5g"
STATE = Path("notified_videos.json")


def tab(kind):
    cmd = [sys.executable, "-m", "yt_dlp", "--ignore-config",
           "--flat-playlist", "--playlist-end", "20", "--dump-single-json",
           "--socket-timeout", "15", "--retries", "1",
           f"https://www.youtube.com/channel/{CHANNEL}/{kind}"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=65,
                            env={k:v for k,v in os.environ.items()
                                 if k != "DISCORD_WEBHOOK_URL"})
    if result.returncode:
        if "does not have a" in result.stderr and "tab" in result.stderr:
            return []
        raise RuntimeError(result.stderr.strip()[-300:])
    return [(e.get("id"), e.get("title")) for e in
            json.loads(result.stdout)["entries"] if e]


def rss():
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"
    with urllib.request.urlopen(url, timeout=20) as r:
        root = ET.fromstring(r.read())
    return [(e.findtext("{*}videoId"), e.findtext("{*}title"))
            for e in root.findall("{*}entry")]


def send(vid, title, kind):
    url = ("https://www.youtube.com/shorts/" if kind == "shorts" else
           "https://www.youtube.com/watch?v=") + vid
    payload = {
        "content": os.getenv("NOTIFICATION_MESSAGE") or "🐢 부튜브에 새로운 영상이 올라왔어요!",
        "allowed_mentions": {"parse": []},
        "embeds": [{"title": (title or "부튜브 새 영상")[:256], "url": url,
                    "color": 16711680,
                    "image": {"url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"},
                    "footer": {"text": "YouTube · 부튜브"}}]}
    hook = os.environ["DISCORD_WEBHOOK_URL"].strip().split("?")[0]
    req = urllib.request.Request(hook + "?wait=true", json.dumps(payload).encode(),
        {"Content-Type":"application/json", "User-Agent":"BooutubeNotifier/2.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        if not json.load(r).get("id"):
            raise RuntimeError("Discord 메시지 ID 확인 실패")


def main():
    if not STATE.exists():
        raise SystemExit("알림 기록 파일이 없습니다. 기존 파일을 복원하세요.")
    seen = set(json.loads(STATE.read_text(encoding="utf-8")))
    found = {}
    errors = []
    for source, read in [("shorts", lambda: tab("shorts")),
                         ("videos", lambda: tab("videos")), ("RSS", rss)]:
        try:
            rows = read()
            print(f"{source} 조회 {len(rows)}개")
            for vid, title in reversed(rows):
                if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid or ""):
                    found.setdefault(vid, (title, source))
        except Exception as exc:
            print(f"조회 실패 {source}: {exc}")
            errors.append(source)
    if not found:
        raise SystemExit("공개 영상을 찾지 못했습니다. 채널과 조회 로그를 확인하세요.")
    for vid, (title, source) in found.items():
        if vid in seen:
            print("기록에 있음", vid)
            continue
        send(vid, title, source)
        seen.add(vid)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(sorted(seen)), encoding="utf-8")
        tmp.replace(STATE)
        print("알림 전송 확인", source, vid)
    if errors:
        print("일부 조회 실패", errors)
        if "shorts" in errors or "videos" in errors:
            raise SystemExit("탭 조회 실패. 위 전송 기록을 확인하세요.")


if __name__ == "__main__":
    main()
