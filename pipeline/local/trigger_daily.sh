#!/bin/zsh
# 이 맥에서 제시간에 "Daily data refresh"를 시작시킨다 (launchd가 부른다, 2026-12-09).
#
# 왜: GitHub의 schedule 실행이 5~9시간씩 밀렸다(12-05 실측: 22:17 UTC 예약이 03:40에, 09:23이 18:09에 실행).
# workflow_dispatch는 밀리지 않으므로 맥이 정해진 시각에 직접 부른다. GitHub cron은 그대로 두어 맥이 꺼진 날의 예비로 쓴다.
# 이 작업이 시작하는 것은 가격 갱신 하나다 — v2 카드·ETF·Site UI는 그 뒤에 workflow_run으로 따라 돈다.
#
# 설치: pipeline/local/README.md. 로그: ~/Library/Logs/stock-widgets-trigger.log
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
REPO=watermountain06-lab/stock-widgets-preview
WF=daily_refresh.yml
LOG="$HOME/Library/Logs/stock-widgets-trigger.log"
say() { echo "$(date '+%F %T %Z') $*" >> "$LOG"; }

# 잠에서 막 깬 뒤에는 네트워크가 아직 없을 수 있다 — 5분까지 기다린다.
ok=0
for i in {1..30}; do
  if gh api rate_limit >/dev/null 2>&1; then ok=1; break; fi
  sleep 10
done
if [ $ok -eq 0 ]; then say "FAILED: GitHub에 닿지 않는다(네트워크 또는 gh 로그인)"; exit 1; fi

# 이미 돌고 있거나 최근 2시간 안에 시작된 실행이 있으면 또 부르지 않는다(늦게 돈 GitHub cron, 잠에서 깬 뒤 겹친 호출).
recent=$(gh run list -R "$REPO" --workflow "$WF" --limit 5 --json createdAt,status \
  --jq '[.[] | select(.status != "completed" or ((.createdAt | fromdateiso8601) > (now - 7200)))] | length' 2>/dev/null)
if [ -z "$recent" ]; then say "FAILED: 실행 목록을 읽지 못했다"; exit 1; fi
if [ "$recent" != "0" ]; then say "skip: 이미 돌고 있거나 2시간 안에 돈 실행이 있다"; exit 0; fi

if gh workflow run "$WF" -R "$REPO" --ref main >/dev/null 2>&1; then
  say "dispatched $WF"
else
  say "FAILED: gh workflow run"; exit 1
fi
