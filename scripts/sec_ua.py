"""SEC 요청에 붙이는 User-Agent를 한 곳에서 읽는다 (2026-12-09).

SEC는 요청마다 연락처가 든 User-Agent를 요구한다. 전에는 스크립트 26개에 개인 메일 주소가 그대로 적혀 공개 저장소에
올라가 있었다(pipeline/site_ui/UI_DIFF.md 1절 "소유자 이메일은 공개 저장소 어디에도 쓰지 않는다"와 어긋남). 이제 값은
- GitHub Actions: 저장소 secret SEC_USER_AGENT(각 workflow의 env)
- 이 맥: ~/.config/second-brain/api_keys.env의 SEC_USER_AGENT=... 한 줄(또는 셸 환경변수)
에 두고, 둘 다 없으면 연락처 대신 저장소 주소를 적은 값으로 떨어진다(SEC가 거절할 수 있다 — 그때는 위 둘 중 하나를 채운다).
"""
import os

FALLBACK = "stock-widgets-preview (https://github.com/watermountain06-lab/stock-widgets-preview)"
KEY_FILE = os.path.expanduser("~/.config/second-brain/api_keys.env")


def ua():
    v = os.environ.get("SEC_USER_AGENT", "").strip()
    if not v and os.path.exists(KEY_FILE):
        try:
            for line in open(KEY_FILE, encoding="utf-8"):
                if line.startswith("SEC_USER_AGENT="):
                    v = line.split("=", 1)[1].strip().strip("\"'")
        except OSError:
            pass
    return v or FALLBACK
