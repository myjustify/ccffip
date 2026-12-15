#!/usr/bin/env python3
"""把仓库根目录 all-sources.txt 里的全部源注入 phone/config.json 的 ADDITIONAL_SOURCES，并全部 enabled=true。

规则：
  - 保留 config 里已有的非仓库源（例如 zip.cm.edu.kg 聚合源），位置在前，enabled 状态不变；
  - 其后按 all-sources.txt 原顺序追加全部源，enabled=true，按 URL 去重；
  - 其它配置项原样保留；生成结果与原文件一致时不写盘（幂等）。

用法：
  python phone/inject_sources.py
  python phone/inject_sources.py --sources all-sources.txt --config phone/config.json
"""
import argparse
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REPO_PREFIX = "https://raw.githubusercontent.com/fefz/ccffip/main/"


def main():
    ap = argparse.ArgumentParser(description="inject all-sources.txt into phone/config.json")
    ap.add_argument("--sources", default=os.path.join(REPO_ROOT, "all-sources.txt"))
    ap.add_argument("--config", default=os.path.join(REPO_ROOT, "phone", "config.json"))
    ap.add_argument("--repo-prefix", default=DEFAULT_REPO_PREFIX)
    args = ap.parse_args()

    if not os.path.exists(args.sources):
        print(f"[inject_sources] 找不到 {args.sources}，跳过")
        return 0
    if not os.path.exists(args.config):
        print(f"[inject_sources] 找不到 {args.config}，跳过")
        return 0

    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)

    existing = cfg.get("ADDITIONAL_SOURCES", []) or []
    external = [
        s for s in existing
        if isinstance(s, dict) and s.get("url") and not str(s["url"]).startswith(args.repo_prefix)
    ]

    sources, seen = [], set()
    for s in external:
        url = str(s["url"]).strip()
        if url and url not in seen:
            seen.add(url)
            sources.append({"url": url, "enabled": bool(s.get("enabled", True))})

    added = 0
    with open(args.sources, encoding="utf-8") as f:
        for line in f:
            url = line.strip()
            if not url or url.startswith("#") or not url.startswith("http"):
                continue
            if url in seen:
                continue
            seen.add(url)
            sources.append({"url": url, "enabled": True})
            added += 1

    if sources == existing:
        print(f"[inject_sources] ADDITIONAL_SOURCES 无变化（{len(sources)} 个源，仓库源全部 enabled）")
        return 0

    cfg["ADDITIONAL_SOURCES"] = sources
    tmp = args.config + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, args.config)
    print(
        f"[inject_sources] 已更新 {args.config}: 外部源 {len(external)} 个 + all-sources 新增 {added} 个 "
        f"= {len(sources)} 个源"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
