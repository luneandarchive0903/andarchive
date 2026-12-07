# 公開用: YouTube公式API(YouTube Data API v3)で &TEAM 公式チャンネルの動画一覧を取り、youtube-data.js に書く。
# 決まり(YouTube API の開発者ポリシー): 取ったデータは30日以内に作り直す → GitHub Actions が毎日これを動かす。
# APIの鍵は環境変数 YOUTUBE_API_KEY から読む。鍵をファイルやページに書かない。
# 使い方: YOUTUBE_API_KEY=... python youtube_api取得.py
import json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HANDLE = "andTEAM_official"
HERE = Path(__file__).parent
OUT = HERE / "youtube-data.js"
API = "https://www.googleapis.com/youtube/v3/"
KEY = os.environ.get("YOUTUBE_API_KEY", "")


def get(path, **params):
    params["key"] = KEY
    url = API + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def jst_date(s):
    """APIの時刻は世界標準時。日本の日付にする"""
    t = datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=9)))
    return t.strftime("%Y-%m-%d")


def playlist_ids(pid):
    """再生リストの動画IDを全部。無い再生リストなら空"""
    ids, token = [], None
    while True:
        p = {"part": "contentDetails", "playlistId": pid, "maxResults": 50}
        if token:
            p["pageToken"] = token
        try:
            j = get("playlistItems", **p)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ids
            raise
        ids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
        token = j.get("nextPageToken")
        if not token:
            return ids


def main():
    if not KEY:
        sys.exit("YOUTUBE_API_KEY がありません")
    ch = get("channels", part="contentDetails", forHandle=HANDLE)["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]  # UU...
    all_ids = playlist_ids(uploads)
    # ショートだけの再生リスト(UUSH...)。APIで取れるが、説明書には載っていない形なので、取れなければショートは0本になる
    shorts = set(playlist_ids("UUSH" + uploads[2:]))
    print(f"全部: {len(all_ids)}本 / うちショート: {len(shorts)}本", flush=True)

    rows = []
    for i in range(0, len(all_ids), 50):
        j = get("videos", part="snippet,status,liveStreamingDetails", id=",".join(all_ids[i:i + 50]), maxResults=50)
        for v in j.get("items", []):
            vid = v["id"]
            kind = "ショート" if vid in shorts else ("ライブ配信" if "liveStreamingDetails" in v else "動画")
            rows.append({
                "id": vid,
                "date": jst_date(v["snippet"]["publishedAt"]),
                "title": v["snippet"]["title"],
                "kind": kind,
                # 子ども向け指定の動画は、ページの中で再生しない(追跡を切る決まりのため。YouTubeへのリンクだけ)
                "mfk": bool(v.get("status", {}).get("madeForKids")),
            })
    rows.sort(key=lambda r: r["date"], reverse=True)
    OUT.write_text(
        "// youtube_api取得.py が書き換える(YouTube Data API v3)。手で直さない\n"
        f"window.YT_DATA = {json.dumps(rows, ensure_ascii=False)};\n",
        encoding="utf-8",
    )
    print(f"できあがり: {len(rows)}本", flush=True)


if __name__ == "__main__":
    main()
