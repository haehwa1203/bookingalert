import json
import os
import re
import sys
import urllib.request
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
TEST_ALERT = os.environ.get("TEST_ALERT", "false").lower() == "true"
URL = "https://www.dtryx.com/cinema/main.do?cgid=FE8EF4D2-F22D-4802-A39A-D58F23A29C1E&BrandCd=scinema&CinemaCd=000035"


def send_discord(message: str):
    if not WEBHOOK_URL:
        print("[오류] DISCORD_WEBHOOK_URL 시크릿이 설정되지 않았습니다.")
        sys.exit(1)

    data = json.dumps({"content": message}).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"디스코드 전송 완료 (HTTP {resp.status})")


def check_dec16_open() -> bool:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="ko-KR",
            timezone_id="Asia/Seoul",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        # 이미지·영상·폰트 차단으로 로딩 속도 개선
        page.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("image", "media", "font")
            else route.continue_(),
        )

        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        except PlaywrightTimeoutError:
            print("[접속 실패] 60초 동안 디트릭스 서버 응답이 없습니다. (해외 IP 차단 가능성)")
            browser.close()
            sys.exit(1)

        # 상영 날짜 AJAX 로딩 대기
        page.wait_for_timeout(5000)

        print(f"페이지 제목: {page.title()}")
        html = page.content()
        body_text = page.inner_text("body")
        print("페이지 본문 일부:", " ".join(body_text.split())[:200])
        browser.close()

    date_code_found = any(
        token in html for token in ("2026-12-16", "20261216", "2026.12.16")
    )
    text_pattern_found = bool(
        re.search(r"(12[.\-/]16|16\s*\(?수\)?|수\s*16)", body_text)
    )
    return date_code_found or text_pattern_found


def main():
    is_open = check_dec16_open()

    if is_open:
        print("12월 16일 예매 오픈 감지!")
        send_discord(
            f"@everyone 🎬 **화순시네마 12월 16일(수) 예매가 열렸습니다!**\n바로 예매하기: {URL}"
        )
        with open("opened.flag", "w", encoding="utf-8") as f:
            f.write("opened")
    else:
        print("아직 12월 16일 예매가 열리지 않았습니다.")
        if TEST_ALERT:
            send_discord(
                "✅ [테스트 성공] GitHub 서버가 화순시네마 페이지에 정상 접속했으며, 아직 12월 16일 예매는 미오픈 상태입니다."
            )


if __name__ == "__main__":
    main()
