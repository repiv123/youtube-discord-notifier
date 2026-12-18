
import os
import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_ID = "UCB3QxNRzHJ3dvGToURKDE5g"
WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]

RSS_URL = (
    "https://www.youtube.com/feeds/videos.xml"
    f"?channel_id={CHANNEL_ID}"
)

STATE_FILE = Path("notified_videos.json")

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015"
}

with urllib.request.urlopen(RSS_URL, timeout=30) as response:
    root = ET.fromstring(response.read())

videos = []

for entry in root.findall("atom:entry", NS):
    video_id = entry.findtext("yt:videoId", namespaces=NS)
    title = entry.findtext("atom:title", namespaces=NS)

    if video_id:
        videos.append({
            "id": video_id,
            "title": title
        })

if not videos:
    if not STATE_FILE.exists():
        STATE_FILE.write_text("[]", encoding="utf-8")

    print("아직 업로드된 영상이 없습니다.")
    raise SystemExit(0)

if not STATE_FILE.exists():
    STATE_FILE.write_text(
        json.dumps([v["id"] for v in videos]),
        encoding="utf-8"
    )
    print("초기 설정 완료. 기존 영상은 알림을 보내지 않습니다.")
    raise SystemExit(0)

notified = set(json.loads(
    STATE_FILE.read_text(encoding="utf-8")
))

for video in reversed(videos):
    video_id = video["id"]

    if video_id in notified:
        continue

    url = f"https://www.youtube.com/watch?v={video_id}"

    payload = {
        "content": (
            os.environ.get("NOTIFICATION_MESSAGE")
            or "🐢 부튜브에 새로운 영상이 올라왔어요!"
        ),
        "allowed_mentions": {"parse": []},
        "embeds": [{
            "title": video["title"],
            "url": url,
            "color": 16711680,
            "image": {
                "url": (
                    "https://i.ytimg.com/vi/"
                    f"{video_id}/hqdefault.jpg"
                )
            },
            "footer": {
                "text": "YouTube · 부튜브"
            }
        }]
    }

    request = urllib.request.Request(
        WEBHOOK_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "YouTubeDiscordNotifier/1.0"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30):
        pass

    notified.add(video_id)

    STATE_FILE.write_text(
        json.dumps(sorted(notified)),
        encoding="utf-8"
    )

    print(f"알림 전송 완료: {video['title']}")

print("새 영상 확인 완료.")
