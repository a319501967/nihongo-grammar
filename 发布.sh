#!/bin/bash
# 一条命令：重建索引 → 提交 → 推送
# 用法：bash ~/Documents/日语语法/发布.sh
#
# 网络：按 Clash 本地端口 → 环境代理 → 直连 依次试，哪个通用哪个。
set -uo pipefail
cd "$(dirname "$0")"

TOKEN_FILE="$HOME/.config/nihongo-grammar/token"
ASKPASS="$HOME/.config/nihongo-grammar/askpass.sh"

# ---------- 1. 重建索引 ----------
python3 生成单词本.py || { echo "✗ 单词本生成失败"; exit 1; }
python3 更新索引.py || { echo "✗ 索引生成失败"; exit 1; }

# ---------- 2. 提交 ----------
git add -A
if git diff --cached --quiet; then
  echo "· 没有新内容，跳过提交"
else
  # 提交信息按"这次到底改了什么"来写，而不是一律按当天日期
  CHANGED="$(git diff --cached --name-only)"
  DATED="$(printf '%s\n' "$CHANGED" | grep -E '^20[0-9]{2}-[0-9]{2}-[0-9]{2}\.html$' | sort | tail -1)"
  PARTS=""
  [ -n "$DATED" ] && PARTS="${DATED%.html}"
  printf '%s\n' "$CHANGED" | grep -q '^00_' && PARTS="${PARTS:+$PARTS + }语法地图"
  printf '%s\n' "$CHANGED" | grep -qE '^(01_|单词本\.tsv|生成单词本\.py)' && PARTS="${PARTS:+$PARTS + }单词本"
  if [ -n "$PARTS" ]; then
    MSG="更新 ${PARTS}"
  else
    MSG="维护：$(printf '%s\n' "$CHANGED" | head -3 | tr '\n' ' ')"
  fi
  git commit -q -m "$MSG"
  echo "· 已提交 $(git rev-parse --short HEAD)（${MSG}）"
fi

# ---------- 3. 准备凭据 ----------
if [ -f "$TOKEN_FILE" ] && [ -x "$ASKPASS" ]; then
  export GIT_ASKPASS="$ASKPASS"
  export NIHONGO_TOKEN="$(cat "$TOKEN_FILE")"
  export GIT_TERMINAL_PROMPT=0
fi

# ---------- 4. 候选通道：Clash → 环境代理 → 直连 ----------
CH=()
for p in 7897 7890 1087; do
  if nc -z -G 1 127.0.0.1 "$p" 2>/dev/null; then
    CH+=("http://127.0.0.1:$p")
    break
  fi
done
[ -n "${HTTPS_PROXY:-}" ] && CH+=("$HTTPS_PROXY")
CH+=("")

# ---------- 5. 逐个通道试着推，哪个通用哪个 ----------
for url in "${CH[@]}"; do
  NET=(-c http.version=HTTP/1.1 -c http.lowSpeedLimit=100 -c http.lowSpeedTime=30)
  if [ -n "$url" ]; then NET+=(-c "http.proxy=$url"); else NET+=(-c http.proxy=); fi
  if git "${NET[@]}" push -q origin HEAD 2>/tmp/发布_error.log; then
    echo "· 已推送 $(git rev-parse --short HEAD)（通道：${url:-直连}）"
    echo "· 线上地址 https://a319501967.github.io/nihongo-grammar/"
    exit 0
  fi
  echo "· 通道 ${url:-直连} 不通：$(tail -1 /tmp/发布_error.log)"
done

echo "✗ 所有通道都失败。开一下 Clash Verge，或等网络恢复后重试。"
echo "  日志：/tmp/发布_error.log"
echo "  手动重试：cd ~/Documents/日语语法 && bash 发布.sh"
exit 1
