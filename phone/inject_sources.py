#!/usr/bin/env python3
"""把 phone/active-sources.txt 里的精选源注入 phone/config.json 的 ADDITIONAL_SOURCES，并全部 enabled=true。

规则：
  - 默认使用 phone/active-sources.txt；该文件不存在时回退到根目录 all-sources.txt（完整候选池）；
  - config 里的 ADDITIONAL_SOURCES 完全按源文件重建（删除源文件中的 URL 也会从 config 移除），全部 enabled=true，按 URL 去重并保持源文件顺序；
  - 其它配置项原样保留；生成结果与原文件一致时不写盘（幂等）。

用法：
  python phone/inject_sources.py
  python phone/inject_sources.py --sources phone/active-sources.txt --config phone/config.json
  python phone/inject_sources.py --sources all-sources.txt --config phone/config.json
"""
import argparse
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REPO_PREFIX = "https://raw.githubusercontent.com/fefz/ccffip/main/"
ACTIVE_SOURCES = os.path.join(REPO_ROOT, "phone", "active-sources.txt")
ALL_SOURCES = os.path.join(REPO_ROOT, "all-sources.txt")
DEFAULT_SOURCES = ACTIVE_SOURCES if os.path.exists(ACTIVE_SOURCES) else ALL_SOURCES


def main():
    ap = argparse.ArgumentParser(description="inject selected sources into phone/config.json")
    ap.add_argument("--sources", default=DEFAULT_SOURCES)
    ap.add_argument("--config", default=os.path.join(REPO_ROOT, "phone", "config.json"))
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
    existing_urls = {
        str(s.get("url", "")).strip()
        for s in existing
        if isinstance(s, dict)
    }

    sources, seen = [], set()
    with open(args.sources, encoding="utf-8") as f:
        for line in f:
            url = line.strip()
            if not url or url.startswith("#") or not url.startswith("http"):
                continue
            if url in seen:
                continue
            seen.add(url)
            sources.append({"url": url, "enabled": True})

    if sources == existing:
        print(f"[inject_sources] ADDITIONAL_SOURCES 无变化（{len(sources)} 个源，全部 enabled）")
        return 0

    removed = sorted(existing_urls - seen)
    added = sorted(seen - existing_urls)
    cfg["ADDITIONAL_SOURCES"] = sources
    tmp = args.config + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, args.config)
    print(
        f"[inject_sources] 已按 {os.path.basename(args.sources)} 重建 {args.config}: "
        f"{len(sources)} 个源全部 enabled（新增 {len(added)}，移除 {len(removed)}）"
    )
    for url in removed:
        print(f"[inject_sources] 移除 {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
