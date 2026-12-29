# phone/ — 在 Android 手机（Termux）上定时跑 main.py 并把结果推回 fork

流程：`cron(每3小时，0 */3 * * *) → phone/run.sh（先 fetch+rebase 同步 fork → inject_sources.py 注入源 → python phone/main.py） → 写 data/phone.txt → phone/git_sync.sh → commit(data/phone.txt + phone/config.json) + push 到 myjustify/ccffip main`

## 目录内容

| 文件 | 作用 |
|---|---|
| `main.py` | 上游 `main.py` 的副本，改了三处：① `Accept-Encoding` 从 `gzip, deflate, br, zstd` 改为 `gzip, deflate`（requests 没装 brotli 时解不开 br，会解析出 0 个节点）；② 新增 `COLO_TO_ALPHA2`（311 个 Cloudflare Colo→两位国家码），让 `#NRT/#KIX/#FUK→JP`、`#HKG→HK`、`#SIN→SG`、`#TPE→TW`、`#FRA→DE` 等标签直接解析；③ 无标签节点 API 补查失败时，按源文件名末尾的 `_cc`/`-cc` 推断国家，再不行标 `#UNKNOWN`，不再直接丢弃 |
| `config.json` | 输出到 `data/phone.txt`；`GITHUB_SYNC_MAX_RETRIES=3`；`ADDITIONAL_SOURCES` = `phone/active-sources.txt` 里的精选源（全部 `enabled=true`），由 `inject_sources.py` 每轮自动维护 |
| `active-sources.txt` | 精选源清单：`zip.cm.edu.kg` + 8 个高价值仓库源；想增删源只改这个文件 |
| `inject_sources.py` | 把 `phone/active-sources.txt` 的精选源注入 `phone/config.json` 的 `ADDITIONAL_SOURCES` 并 `enabled=true`（保留外部聚合源在前、按 URL 去重、幂等；精选列表更新后下一轮自动跟进）。该文件不存在时回退到根目录 `all-sources.txt` 完整候选池 |
| `run.sh` | cron 入口：先 `fetch`+`rebase` 同步 fork → flock 防重入 → 解压 vendor → `inject_sources.py` → 唤醒锁 → 跑 main.py |
| `git_sync.sh` | 只 `git add data/phone.txt phone/config.json`，commit → `fetch` → 落后才 `rebase` → `push`；幂等，可补推上次失败提交 |

## 精选源（2026-12-15）

按节点量、近 30 天更新频率、与 `zip.cm.edu.kg` 的重复率和国家覆盖，从 71 个仓库源里挑了 8 个：

| 源 | 节点数 | 相对 zip 新增 | 国家/地区 | 最近更新 |
|---|---:|---:|---|---|
| `zip.cm.edu.kg/all.txt` | 7114 | — | 全球 | 实时 |
| `tg_shared_nrt.txt` | 489 | 434 | JP | 2026-12-13 |
| `tg_shared_hkg.txt` | 409 | 393 | HK | 2026-12-13 |
| `tg_shared_sin.txt` | 253 | 234 | SG | 2026-12-14 |
| `sub_58807.txt` | 175 | 173 | US/HK/欧洲 | 2026-12-11 |
| `xtom_jp.txt` | 143 | 141 | JP | 2026-12-08 |
| `tg_shared_icn.txt` | 106 | 88 | KR | 2026-12-13 |
| `evoxt.txt` | 85 | 84 | KIX/SIN/HK/NRT/CGK | 2026-12-11 |
| `df_sg_11_11.txt` | 162 | 143 | SG | 2026-12-14 |

9 个源顺序抓取约 **20 秒**；去重后共 **8698 个唯一 IP:PORT**，相当于全部 72 源合并后 **9377 个唯一节点的 92.8%**。想进一步扩大覆盖可继续从 `all-sources.txt` 里挑，或直接把它加回 `active-sources.txt`。

输出写在 `data/phone.txt`（新文件，上游不追踪），所以 `git pull upstream` 不会和上游的 `data/*.txt` 冲突。

输出格式：每行 `IP:PORT#国家码-序号`，序号按国家独立编号（如 `#JP-1`、`#JP-2`），由 `main.py` 的 `write_ip_txt()` 生成。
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
  echo '0 */3 * * * /data/data/com.termux/files/home/ccffip/phone/run.sh >> /data/data/com.termux/files/home/ccffip/phone/cron.log 2>&1' ) | crontab -
sv-enable crond
sv up crond
crontab -l
```

定时任务每 3 小时执行一次（每天 00:00、03:00、06:00、09:00、12:00、15:00、18:00、21:00）。
手动触发一次 cron 环境验证：`sv status crond`，然后等下一个 3 小时整点，或直接 `bash ~/ccffip/phone/run.sh >> ~/ccffip/phone/cron.log 2>&1`。

## 注意

- Android 13+ 首次需要允许 Termux 通知，否则 `termux-wake-lock` 不生效；ColorOS 还要在「设置-应用-Termux-耗电管理」允许后台活动，并在多任务里锁定 Termux。
- 手机重启后 Termux 不会自启（除非装 Termux:Boot）；重启后手动开一次 Termux，`sv-enable crond` 会让 crond 跟着起来。
- 日志：`phone/cron.log`；程序自己的日志：`phone/cfnb.log`。
- 源列表维护：以后增删源只改 `phone/active-sources.txt`，下一轮 `run.sh` 会自动注入并 `enabled`，`git_sync.sh` 会把更新后的 `phone/config.json` 一起提交推送；想立即生效可手动 `python phone/inject_sources.py`。根目录 `all-sources.txt` 保留为完整候选池，只有 `active-sources.txt` 不存在时才会回退使用它。`main.py` 已内置 311 个 Cloudflare Colo→国家码映射（来源为 Netrvin/cloudflare-colo-list，2026-12-15 快照），`#NRT/#KIX/#FUK→JP`、`#HKG→HK`、`#SIN→SG`、`#TPE→TW`、`#FRA→DE` 等会直接解析；完全没标签的节点先走可用性 API，失败后按源文件名末尾的 `_cc`/`-cc` 推断（如 `dm_hk.txt→HK`、`evoxt_my.txt→MY`），再不行标 `#UNKNOWN`，不会丢弃。精选 9 源时单轮抓取约 20 秒，后续主要耗时在 TCP/HTTP/带宽测试；`flock` 会跳过重叠的轮次。
- 和上游同步：`git fetch upstream && git rebase upstream/main`（若没加 upstream 远端：`git remote add upstream https://github.com/fefz/ccffip.git`）。
