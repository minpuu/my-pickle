"""네이버 블로그 오늘 방문자 수를 확인하고, 늘었으면 텔레그램으로 알려준다.

필요한 환경변수 (깃헙 Secrets에 넣기):
  BLOG_ID            네이버 블로그 아이디 (blog.naver.com/<여기>)
  TELEGRAM_TOKEN     BotFather에서 받은 봇 토큰
  TELEGRAM_CHAT_ID   내 텔레그램 채팅 ID
"""
import json
import os
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
STATE_FILE = os.path.join(os.path.dirname(__file__), "..", "state", "blog.json")
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def fetch_today_count(blog_id: str) -> tuple[str, int]:
    url = f"https://blog.naver.com/NVisitorgp4Ajax.naver?blogId={urllib.parse.quote(blog_id)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": f"https://blog.naver.com/{blog_id}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode("utf-8", errors="replace")
    return parse_counts(body)


def parse_counts(xml_text: str) -> tuple[str, int]:
    """응답에서 가장 최근 날짜(=오늘)의 방문자 수를 꺼낸다."""
    root = ET.fromstring(xml_text.strip())
    days = [(el.get("id"), int(el.get("cnt", "0"))) for el in root.iter("visitorcnt") if el.get("id")]
    if not days:
        raise ValueError("방문자 데이터를 찾지 못했어요: " + xml_text[:200])
    days.sort(key=lambda d: d[0])
    return days[-1]


def load_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)


def decide(state: dict, date: str, cnt: int) -> str | None:
    """보낼 메시지를 정한다. 보낼 게 없으면 None."""
    if state.get("date") == date:
        diff = cnt - state.get("cnt", 0)
        if diff > 0:
            return f"📈 블로그 오늘 방문자 {cnt}명 (+{diff})"
        return None
    # 새 날짜 (또는 첫 실행)
    if cnt > 0:
        return f"📈 블로그 오늘 방문자 {cnt}명"
    return None


def send_telegram(token: str, chat_id: str, text: str) -> None:
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()


def main() -> int:
    blog_id = os.environ["BLOG_ID"]
    token = os.environ["TELEGRAM_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    date, cnt = fetch_today_count(blog_id)
    state = load_state()
    msg = decide(state, date, cnt)
    if msg:
        send_telegram(token, chat_id, msg)
        print("보냄:", msg)
    else:
        print(f"변화 없음 ({date}: {cnt}명)")
    save_state({"date": date, "cnt": cnt, "checked_at": datetime.now(KST).isoformat()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
