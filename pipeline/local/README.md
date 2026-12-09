# 맥에서 매일 갱신을 제시간에 시작시키기

GitHub의 `schedule` 실행은 5~9시간씩 밀리고 가끔 빠진다(2026-12-05 실측). `workflow_dispatch`는 밀리지 않으므로,
이 맥의 launchd가 월~금 17:17·20:17(맥 현지 시각 = 미국 동부)에 `Daily data refresh`를 직접 시작시킨다.
GitHub cron은 그대로 두어 맥이 꺼진 날의 예비로 쓴다. v2 카드·ETF·Site UI는 가격 갱신 뒤에 따라 돈다.

맥의 시간대가 미국 동부가 아니면 plist의 시각을 고친다(장 마감 16:00 ET + 16:20 완성 기준 뒤여야 한다).

## 설치 (새 컴퓨터에서도 같다)

    mkdir -p ~/Library/Application\ Support/stock-widgets
    cp pipeline/local/trigger_daily.sh ~/Library/Application\ Support/stock-widgets/
    sed "s#__HOME__#$HOME#g" pipeline/local/com.stock-widgets.trigger-daily.plist > ~/Library/LaunchAgents/com.stock-widgets.trigger-daily.plist
    launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.stock-widgets.trigger-daily.plist

필요한 것: `gh`가 설치돼 있고 이 저장소에 로그인돼 있을 것(`gh auth status`, repo 권한).

## 확인·끄기

    tail ~/Library/Logs/stock-widgets-trigger.log                       # dispatched / skip / FAILED
    launchctl kickstart gui/$(id -u)/com.stock-widgets.trigger-daily    # 지금 한 번 돌려 보기
    launchctl bootout gui/$(id -u)/com.stock-widgets.trigger-daily      # 끄기

감시(`watchdog.yml`)는 자기가 다시 시작한 실행만 센다 — 이 맥이 시작한 실행은 "이미 다시 시작했다"로 세지 않는다.
