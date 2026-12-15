# phone/ — 在 Android 手机（Termux）上定时跑 main.py 并把结果推回 fork

流程：`cron(每30分钟) → phone/run.sh（先 fetch+rebase 同步 fork → inject_sources.py 注入源 → python phone/main.py） → 写 data/phone.txt → phone/git_sync.sh → commit(data/phone.txt + phone/config.json) + push 到 myjustify/ccffip main`

## 目录内容

| 文件 | 作用 |
|---|---|
| `main.py` | 上游 `main.py` 的副本，改了三处：① `Accept-Encoding` 从 `gzip, deflate, br, zstd` 改为 `gzip, deflate`（requests 没装 brotli 时解不开 br，会解析出 0 个节点）；② 新增 `COLO_TO_ALPHA2`（311 个 Cloudflare Colo→两位国家码），让 `#NRT/#KIX/#FUK→JP`、`#HKG→HK`、`#SIN→SG`、`#TPE→TW`、`#FRA→DE` 等标签直接解析；③ 无标签节点 API 补查失败时，按源文件名末尾的 `_cc`/`-cc` 推断国家，再不行标 `#UNKNOWN`，不再直接丢弃 |
| `config.json` | 输出到 `data/phone.txt`；`GITHUB_SYNC_MAX_RETRIES=3`；`ADDITIONAL_SOURCES` = `zip.cm.edu.kg` 聚合源 + 根目录 `all-sources.txt` 全部源（全部 `enabled=true`），由 `inject_sources.py` 每轮自动维护 |
| `inject_sources.py` | 把根目录 `all-sources.txt` 的全部源注入 `phone/config.json` 的 `ADDITIONAL_SOURCES` 并 `enabled=true`（保留外部聚合源在前、按 URL 去重、幂等；`all-sources.txt` 更新后下一轮自动跟进） |
| `run.sh` | cron 入口：先 `fetch`+`rebase` 同步 fork → flock 防重入 → 解压 vendor → `inject_sources.py` → 唤醒锁 → 跑 main.py |
| `git_sync.sh` | 只 `git add data/phone.txt phone/config.json`，commit → `fetch` → 落后才 `rebase` → `push`；幂等，可补推上次失败提交 |

输出写在 `data/phone.txt`（新文件，上游不追踪），所以 `git pull upstream` 不会和上游的 `data/*.txt` 冲突。
上游若改了根目录 `main.py`，本目录这份不会自动跟着变——需要时手动重新拷贝并重新打这三处补丁（压缩头 + Colo 映射 + 无标签回退）。

## 手机一次性准备

```sh
# 1. 基础依赖
pkg update -y && pkg install -y python curl git openssh cronie termux-services util-linux

# 2. 克隆自己的 fork
cd ~ && git clone https://github.com/myjustify/ccffip.git
cd ~/ccffip
git config user.name  "myjustify"
git config user.email "你的邮箱"

# 3. 登录 GitHub（设备码方式，无需手抄 token）
pkg install -y gh
gh auth login          # GitHub.com → HTTPS → Login with a web browser → 输 8 位码
gh auth setup-git      # 让 git push 用 gh 的凭据

# 4. 手动跑一遍验证（首次会自动解压 vendor）
chmod +x phone/run.sh phone/git_sync.sh
bash phone/run.sh
tail -5 phone/cron.log 2>/dev/null; cat data/phone.txt
git log --oneline -2

# 5. 装 cron（装完 termux-services 后把 Termux 完全退出重开一次，让 runit 生效）
( crontab -l 2>/dev/null | grep -v 'ccffip/phone/run.sh'; \
  echo '*/30 * * * * /data/data/com.termux/files/home/ccffip/phone/run.sh >> /data/data/com.termux/files/home/ccffip/phone/cron.log 2>&1' ) | crontab -
sv-enable crond
sv up crond
crontab -l
```

手动触发一次 cron 环境验证：`sv status crond`，然后等下一个整点/半点，或直接 `bash ~/ccffip/phone/run.sh >> ~/ccffip/phone/cron.log 2>&1`。

## 注意

- Android 13+ 首次需要允许 Termux 通知，否则 `termux-wake-lock` 不生效；ColorOS 还要在「设置-应用-Termux-耗电管理」允许后台活动，并在多任务里锁定 Termux。
- 手机重启后 Termux 不会自启（除非装 Termux:Boot）；重启后手动开一次 Termux，`sv-enable crond` 会让 crond 跟着起来。
- 日志：`phone/cron.log`；程序自己的日志：`phone/cfnb.log`。
- 源列表维护：以后增删源只改根目录 `all-sources.txt`，下一轮 `run.sh` 会自动注入并 `enabled`，`git_sync.sh` 会把更新后的 `phone/config.json` 一起提交推送；想立即生效可手动 `python phone/inject_sources.py`。`main.py` 已内置 311 个 Cloudflare Colo→国家码映射（来源为 Netrvin/cloudflare-colo-list，2026-12-15 快照），`#NRT/#KIX/#FUK→JP`、`#HKG→HK`、`#SIN→SG`、`#TPE→TW`、`#FRA→DE` 等会直接解析；完全没标签的节点先走可用性 API，失败后按源文件名末尾的 `_cc`/`-cc` 推断（如 `dm_hk.txt→HK`、`evoxt_my.txt→MY`），再不行标 `#UNKNOWN`，不会丢弃。72 个源全开时单轮仍需约 5–10 分钟（主要是逐源抓取和测速），`flock` 会跳过重叠的轮次；嫌慢可把 cron 从 `*/30` 调到 `0 */2`。
- 和上游同步：`git fetch upstream && git rebase upstream/main`（若没加 upstream 远端：`git remote add upstream https://github.com/fefz/ccffip.git`）。
