#!/usr/bin/env bash
# 由 phone/main.py 的 sync_to_github() 调用：只提交并推送 data/phone.txt 与 phone/config.json
# 幂等：即使上一轮"提交成功但推送失败"，下一轮也会把未推的提交补推上去。
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

# 清掉上次异常退出残留的 rebase 状态
if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then
    git rebase --abort 2>/dev/null || rm -rf .git/rebase-merge .git/rebase-apply
fi

# 1) 有变化才提交（结果文件 + 被 inject_sources.py 更新过的配置）
CHANGED="$(git status --porcelain -- data/phone.txt phone/config.json 2>/dev/null | awk '{print $2}' | tr '\n' ' ')"
if [ -n "$CHANGED" ]; then
    git add data/phone.txt phone/config.json
    git commit -q -m "phone: update $CHANGED$(date '+%Y-%m-%d %H:%M:%S %z')"
fi

# 2) 同步远端：只有本地落后时才 rebase；工作区脏先暂存，完成后恢复
git fetch -q origin main || { echo "[git_sync] fetch 失败" >&2; exit 1; }
if [ "$(git rev-list --count HEAD..origin/main)" -gt 0 ]; then
    STASHED=0
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        git stash push -q -m "git_sync_autostash" && STASHED=1
    fi
    if ! git rebase -q origin/main; then
        git rebase --abort 2>/dev/null || true
        [ "$STASHED" = 1 ] && { git stash pop -q || true; }
        echo "[git_sync] rebase 失败，交给 main.py 的重试逻辑" >&2
        exit 1
    fi
    [ "$STASHED" = 1 ] && { git stash pop -q || true; }
fi

# 3) 推送（已是最新时是空操作）
git push -q origin main
echo "[git_sync] ok $(git rev-parse --short HEAD)"
