#!/data/data/com.termux/files/usr/bin/bash
# 定时任务入口：加锁 -> 确保 vendor 依赖存在 -> 跑 main.py -> 保持唤醒锁
# 由 crond 每 3 小时调用一次；也可手动执行做测试。
set -uo pipefail

PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
export PREFIX
export PATH="$PREFIX/bin:$PATH"
export HOME="${HOME:-/data/data/com.termux/files/home}"
export PYTHONUNBUFFERED=1

REPO_DIR="$HOME/ccffip"
cd "$REPO_DIR" || exit 1

# 每轮先同步 fork（拿最新的 config / 脚本 / 上游数据）；失败不影响本次运行
if git fetch -q origin main 2>/dev/null; then
    if [ "$(git rev-list --count HEAD..origin/main 2>/dev/null || echo 0)" -gt 0 ]; then
        git rebase -q origin/main 2>/dev/null || git rebase --abort 2>/dev/null || true
    fi
fi

mkdir -p phone data

# 同一时刻只允许一个实例
exec 9>"$REPO_DIR/phone/.run.lock"
if ! flock -n 9; then
    echo "[$(date '+%F %T')] 上一轮还在跑，跳过本次"
    exit 0
fi

# 依赖包：直接用仓库自带的 openwrt/python-vendor.tar.gz，免 pip
if [ ! -d phone/vendor/requests ]; then
    mkdir -p phone/vendor
    tar -xzf openwrt/python-vendor.tar.gz -C phone/vendor
fi

# 把 phone/active-sources.txt 的精选源注入 phone/config.json 并 enabled（幂等；精选列表更新后自动跟进）
python phone/inject_sources.py || echo "[run] inject_sources 失败，沿用现有 config"

termux-wake-lock 2>/dev/null || true

echo "===== [$(date '+%F %T')] 开始 ====="
python phone/main.py
rc=$?
echo "===== [$(date '+%F %T')] 结束 rc=$rc ====="

# 不释放唤醒锁：保持 termux-wake-lock 常驻，避免息屏后 cron 被挂起
exit $rc
