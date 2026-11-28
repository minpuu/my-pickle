"""네이버 블로그 누적 방문자 수를 확인하고, 늘었으면 텔레그램으로 알려준다.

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
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
STATE_FILE = os.path.join(os.path.dirname(__file__), "..", "state", "blog.json")
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def find_key(obj, key):
    """중첩된 JSON 어디에 있든 key 값을 찾는다."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            found = find_key(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = find_key(v, key)
            if found is not None:
                return found
    return None


def parse_total(body: str) -> int:
    body = body.strip()
    # 네이버 응답 앞에 붙는 보안용 접두어 제거
    if body.startswith(")]}'"):
        body = body.split("\n", 1)[1] if "\n" in body else body[5:]
    data = json.loads(body)
    total = find_key(data, "totalVisitorCount")
    if total is None:
        raise ValueError("누적 방문자 수를 찾지 못했어요: " + body[:200])
    return int(total)


def fetch_total(blog_id: str) -> int:
    url = f"https://m.blog.naver.com/rego/BlogInfo.naver?blogId={urllib.parse.quote(blog_id)}"
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Referer": f"https://m.blog.naver.com/{blog_id}"}
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return parse_total(r.read().decode("utf-8", errors="replace"))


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


def decide(blog_id: str, last: int | None, total: int) -> str | None:
    """보낼 메시지를 정한다. 보낼 게 없으면 None."""
    head = f"블로그({blog_id})에 새 방문자가 다녀갔어! 👣"
    if last is None:  # 첫 실행: 기준점만 알려줌
        return f"블로그({blog_id}) 방문자 알림을 시작했어! 👣\n현재 누적 방문자: {total:,}명"
    diff = total - last
    if diff > 0:
        return f"{head}\n현재 누적 방문자: {total:,}명 (+{diff:,}명)"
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

    total = fetch_total(blog_id)
    state = load_state()
    msg = decide(blog_id, state.get("total"), total)
    if msg:
        send_telegram(token, chat_id, msg)
        print("보냄:", msg)
    else:
        print(f"변화 없음 (누적 {total:,}명)")
    save_state({"total": total, "checked_at": datetime.now(KST).isoformat()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
