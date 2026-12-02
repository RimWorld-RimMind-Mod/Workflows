#!/usr/bin/env python3
"""
RimWorld Mod Release Analyzer
分析两个 tag 之间的所有 commits 和 PRs，调用 AI 生成 Release Notes
"""

import argparse
import json
import os
import time


DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"


def build_prompt(tag_name: str, prs: list, commits: str) -> str:
    prs_text = []
    for pr in prs:
        prs_text.append(f"""
PR #{pr.get('number', 'N/A')}:
- 标题: {pr.get('title', 'N/A')}
- 作者: @{pr.get('author', 'N/A')}
- 标签: {', '.join(pr.get('labels', [])) or '无'}
- 描述: {(pr.get('body') or '无描述')[:500]}
""")
    prs_section = "\n".join(prs_text) if prs_text else "无 PR 数据"
    commits_section = commits if commits else "无 Commit 数据"

    prompt = f"""你是代码发布管理员。请分析以下自上个版本以来的 PR 和 Commit 数据，为版本 {tag_name} 生成专业的发布说明（Release Notes）。

## 本次发布的版本号
{tag_name}

## 原始 Commits
```text
{commits_section}
```

## 合并的 Pull Requests
{prs_section}

## 输出要求
1. 请分别生成中文和英文的发布说明，中文在前，英文在后。
2. 按照常见分类（如：新特性、Feature、Bug 修复、Fix、优化、Improvement、文档、Documentation）进行组织。
3. 语气专业、简明扼要。如果 PR 包含标签，请结合标签推断改动性质。
4. 直接输出 Markdown 格式的发布说明，不要使用任何代码块标记（如 ```json 或 ```markdown），不要包含任何解释性文字。

格式参考：
## 发布说明

### 🌟 新特性
- 实现了情绪记忆系统

### 🐛 Bug 修复
- 修复了导致崩溃的寻路问题

---

## Release Notes

### 🌟 Features
- Implemented emotion memory system

### 🐛 Fixes
- Fixed a crash related to pathfinding
"""
    return prompt.strip()


def call_deepseek(prompt: str) -> str:
    api_key = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY 环境变量未设置")

    base_url = (os.environ.get("DEEPSEEK_BASE_URL") or "").strip() or DEFAULT_DEEPSEEK_BASE_URL
    model = (os.environ.get("DEEPSEEK_MODEL") or "").strip() or DEFAULT_DEEPSEEK_MODEL

    from openai import APIError, APIStatusError, AuthenticationError, OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=60)

    max_retries = 3
    for attempt in range(max_retries):
        try:
            print(f"::debug::正在调用 AI 生成说明 (尝试 {attempt + 1}/{max_retries}, model={model})...")
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是资深的开源项目维护者，负责编写清晰易读的 Release Notes。请直接输出 Markdown 格式的发布说明，不要包含任何代码块标记。",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=4096,
            )
            content = (response.choices[0].message.content or "").strip()
            if not content:
                raise ValueError("AI 返回了空内容")
            return content
        except AuthenticationError as e:
            print(f"::warning::API 认证失败: {e}")
            raise
        except (APIError, APIStatusError) as e:
            print(f"::warning::API 错误: {e}")
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
            else:
                raise
        except Exception as e:
            print(f"::warning::AI 调用异常: {e}")
            raise


def generate_fallback_notes(prs: list, commits: str) -> tuple[str, str]:
    pr_lines = []
    for pr in prs:
        number = pr.get("number")
        title = (pr.get("title") or "").strip() or "Untitled"
        author = (pr.get("author") or "").strip()
        suffix = f" (#{number})" if number is not None else ""
        if author:
            suffix += f" by @{author}"
        pr_lines.append(f"- {title}{suffix}")

    if pr_lines:
        lines_zh = pr_lines
        lines_en = pr_lines
    else:
        commit_lines = [
            line.strip()
            for line in (commits or "").splitlines()
            if line.strip()
        ]
        if commit_lines:
            normalized = [
                line if line.startswith(("- ", "* ")) else f"- {line}"
                for line in commit_lines[:50]
            ]
            lines_zh = normalized
            lines_en = normalized
        else:
            lines_zh = ["- 常规代码更新与维护"]
            lines_en = ["- Routine updates and maintenance"]

    notes_zh = "### 变更内容\n" + "\n".join(lines_zh)
    notes_en = "### Changes\n" + "\n".join(lines_en)
    return notes_zh, notes_en


def format_fallback_markdown(notes_zh: str, notes_en: str) -> str:
    return f"""## 发布说明

{notes_zh}

---

## Release Notes

{notes_en}
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="当前版本 Tag")
    parser.add_argument("--prs-file", required=True, help="PR JSON 数据路径")
    parser.add_argument("--commits-txt", required=True, help="Commit TXT 数据路径")
    parser.add_argument(
        "--output",
        default="/tmp/release_notes.md",
        help="输出的 Release Notes Markdown 路径",
    )
    args = parser.parse_args()

    prs: list = []
    if os.path.isfile(args.prs_file):
        with open(args.prs_file, "r", encoding="utf-8") as f:
            prs = json.load(f) or []

    commits_content = ""
    if os.path.isfile(args.commits_txt):
        with open(args.commits_txt, "r", encoding="utf-8") as f:
            commits_content = f.read()

    print("::group::[Debug] AI 输入数据核查")
    print(f"目标 Tag: {args.tag}")
    print(f"提取到 PR 数量: {len(prs)}")
    print(f"Commit 字符总数: {len(commits_content)}")
    print("::endgroup::")

    api_key = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()

    if not prs and not commits_content.strip():
        print("::warning::没有发现任何 PR 或 Commit，生成默认说明。")
        notes_zh, notes_en = generate_fallback_notes(prs, commits_content)
        combined_notes = format_fallback_markdown(notes_zh, notes_en)
    elif not api_key:
        print("::warning::DEEPSEEK_API_KEY 未配置，跳过 AI 调用并生成备用发布说明。")
        notes_zh, notes_en = generate_fallback_notes(prs, commits_content)
        combined_notes = format_fallback_markdown(notes_zh, notes_en)
    else:
        prompt = build_prompt(args.tag, prs, commits_content)
        try:
            combined_notes = call_deepseek(prompt)
        except Exception as e:
            print(f"::warning::AI 调用最终失败，使用备用方案生成。错误: {e}")
            notes_zh, notes_en = generate_fallback_notes(prs, commits_content)
            combined_notes = format_fallback_markdown(notes_zh, notes_en)

    print("::group::[Debug] 生成的最终 Release Note 预览")
    print(combined_notes)
    print("::endgroup::")

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(combined_notes)


if __name__ == "__main__":
    main()
