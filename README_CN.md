# nature-new-downloader（中文版介绍）

一个以 Playwright 为核心的英文开放获取（OA）生物医学文献下载工具，特别适用于直接 HTTP / PMC PDF 下载被反爬虫机制（reCAPTCHA、403 等）拦截的环境。

## 快速开始

```bash
python scripts/batch_download.py \
  --topic "regional anesthesia" \
  --count 5 \
  --out "C:\Users\Mac\麻醉文献" \
  --verbose
```

## 功能概述

1. 通过 NCBI E-utilities API 检索 **PubMed Central**，避开 PubMed/PMC 网页端的 reCAPTCHA。
2. 过滤出在当前环境下可通过 Playwright 下载的出版社候选文献。
3. 使用 `playwright-cli` 打开文章页面，自动接受 Cookie 并点击 "Download PDF"。
4. 将下载的 PDF 从 `.playwright-cli/` 移动到用户指定的输出文件夹。
5. 为每篇文献保存 `metadata.txt` 元数据文件，以及汇总用的 `manifest.json`。
6. 如果某个出版社被屏蔽，自动跳过并尝试下一篇候选文献。

## 已知出版社可用性

| 出版社 | 状态 |
|---|---|
| Springer Nature（BMC、Nature Communications、Scientific Reports） | ✅ 可用 |
| Medical Science Monitor | ✅ 可用 |
| Sage | ❌ 被屏蔽（403） |
| Elsevier / ScienceDirect | ❌ 被屏蔽（403） |
| PMC 直接 PDF 链接 | ❌ 被屏蔽（reCAPTCHA） |

## 文件说明

- `scripts/search_pmc.py` — 通过 E-utilities 检索 PMC
- `scripts/download_one.py` — 使用 Playwright 单篇下载 PDF
- `scripts/batch_download.py` — 检索 + 批量下载 N 篇文献
- `SKILL.md` — 面向使用者的详细说明与踩坑记录

## 输出结构

```text
<out_folder>/
  01_<PMCID>.pdf
  01_<PMCID>_metadata.txt
  02_<PMCID>.pdf
  02_<PMCID>_metadata.txt
  ...
  manifest.json
```

## 环境要求

- Python 3
- `playwright-cli` 已在 PATH 中可用
- 可访问互联网

对于上述标记为 ✅ 可用的 OA 出版社，无需机构登录、CDP 代理或出版社 API 密钥。

## 使用建议

- 在麻醉学领域，建议优先检索 `BMC Anesthesiology` 和 `Medical Science Monitor`。
- 示例检索式：
  ```text
  anesthesia AND ("BMC Anesthesiol"[Journal] OR "Med Sci Monit"[Journal])
  ```
- 如果下载数量少于请求数量，请查看 `manifest.json` 了解失败原因。

## 限制与边界

- 仅下载明确开放获取（OA）或 PMC 中免费全文的文献。
- 不绕过付费墙、机构登录或 DRM。
- 不会向用户索要密码、验证码或 Cookie。
- 若 Playwright 无法自动通过 reCAPTCHA/Cloudflare，则标记为屏蔽并跳过，不会无限重试。

## 相关链接

- 英文原版说明：[README.md](README.md)
