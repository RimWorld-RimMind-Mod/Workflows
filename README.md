# RimMind Shared Workflows

RimMind 项目共用的 GitHub Actions 可复用工作流仓库。

## 可用工作流

### 1. Release 工作流 (`release.yml`)

自动生成 AI 驱动的 Release Notes 并打包 RimWorld 1.6 / 1.7 双目标 Mod 发布到 GitHub Releases。

**功能：**
- 根据 tag 自动计算 git 对比区间（兼容首个 tag 发布，自动回退 `listCommits`）
- 收集区间内的 Commits 和 PR 数据
- 调用 DeepSeek AI 生成中英双语 Release Notes（未配置 `DEEPSEEK_API_KEY` 或调用失败时自动降级为备用发布说明，不中断发布）
- 自动构建 RimWorld 1.6 / 1.7 程序集并按 `About/About.xml` 中的 Mod 名称打包 zip（非 Core 模组仅构建 Core 解析引用，严禁打包 Core 共享 DLL 与 `Newtonsoft.Json.dll`）
- 自动判断是否为预发布版本（alpha/beta/rc/preview/test/dev/snapshot/nightly）
- 仅在 `refs/tags/v*` / `refs/tags/V*` 触发时发布到 GitHub Releases 并附带 zip 产物

**输入参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `tag-name` | string | 是 | - | 触发发布的 tag 名称（如 `v2.0.0`） |
| `dotnet-version` | string | 否 | `10.0.x` | 用于编译 RimWorld 1.6 / 1.7 程序集的 .NET SDK 版本 |
| `exclude-patterns` | string | 否 | `''` | 额外的 rsync 排除模式（空格分隔） |

**密钥（均可选，配合 `secrets: inherit`）：**

| 密钥 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `DEEPSEEK_API_KEY` | 否 | - | DeepSeek API 密钥（缺失时自动生成备用 Release Notes） |
| `DEEPSEEK_BASE_URL` | 否 | `https://api.deepseek.com` | DeepSeek API 基础 URL |
| `DEEPSEEK_MODEL` | 否 | `deepseek-chat` | DeepSeek 模型名称 |

**调用示例：**

```yaml
name: Generate Tag Release
run-name: ${{ github.ref_name }}

on:
  push:
    tags:
      - 'v[0-9]+.[0-9]+.[0-9]+*'
      - 'V[0-9]+.[0-9]+.[0-9]+*'

permissions:
  contents: write
  pull-requests: read

jobs:
  release:
    uses: RimWorld-RimMind-Mod/Workflows/.github/workflows/release.yml@main
    with:
      tag-name: ${{ github.ref_name }}
    secrets: inherit
```

**带额外排除模式的调用示例：**

```yaml
jobs:
  release:
    uses: RimWorld-RimMind-Mod/Workflows/.github/workflows/release.yml@main
    with:
      tag-name: ${{ github.ref_name }}
      exclude-patterns: 'autotest/ .vscode/'
    secrets: inherit
```

### 2. AI Release 工作流 (`ai-release.yml`)

仅生成 AI Release Notes 并发布 GitHub Release（不执行 Mod 编译打包），适用于非 Mod 仓库。

### 3. 子工作流 (`ai-release-notes.yml` / `package-mod.yml`)

- `ai-release-notes.yml`：独立生成并上传 `release-notes` 产物（`/tmp/release_notes.md`）。
- `package-mod.yml`：独立编译 1.6 & 1.7 程序集、过滤开发文件与非 Core 共享 DLL，并上传 `mod-package` 产物。

### 4. Test 工作流 (`test.yml`)

自动检测并运行 `Tests/`、`IntegrationTests/`、`ArchTests/` 的 .NET 测试套件。

**输入参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `dotnet-version` | string | 否 | `10.0.x` | .NET SDK 版本 |
| `test-dir` | string | 否 | `Tests` | 单元测试项目目录 |
| `arch-test-dir` | string | 否 | `ArchTests` | 架构测试项目目录 |
| `arch-phases` | string | 否 | `Full` | 兼容保留的可选架构阶段参数 |

**调用示例：**

```yaml
name: Unit Tests

on:
  workflow_dispatch:
  push:
    branches: [main, master]
    paths:
      - 'Source/**'
      - 'Tests/**'
      - 'IntegrationTests/**'
      - 'ArchTests/**'
      - '.github/workflows/test.yml'
  pull_request:
    branches: [main, master]
    paths:
      - 'Source/**'
      - 'Tests/**'
      - 'IntegrationTests/**'
      - 'ArchTests/**'
      - '.github/workflows/test.yml'

jobs:
  test:
    uses: RimWorld-RimMind-Mod/Workflows/.github/workflows/test.yml@main
    secrets: inherit
```

## 目录结构

```
Workflows/
├── .github/
│   ├── dependabot.yml
│   └── workflows/
│       ├── ai-release-notes.yml  # 可复用 AI Release Notes 生成工作流
│       ├── ai-release.yml        # 可复用纯 Release 工作流（无 Mod 打包）
│       ├── ci.yml                # 本仓库 YAML 与脚本校验 CI
│       ├── package-mod.yml       # 可复用 Mod 1.6/1.7 编译与打包工作流
│       ├── release.yml           # 可复用完整 Release 工作流
│       └── test.yml              # 可复用 .NET 测试工作流
├── scripts/
│   └── analyze_release.py        # AI Release Notes 生成脚本
├── LICENSE
├── .gitignore
└── README.md
```

## 注意事项

- 可复用工作流通过 `on: workflow_call` 定义，供 RimMind 各子仓库调用
- `ai-release-notes.yml` 会自动 checkout 调用方仓库和本仓库（用于获取 `scripts/analyze_release.py`）
- `package-mod.yml` 会排除 `.git*`、`.agents/`、`.claude/`、`.trae/`、`.shared-workflows/`、`Source/`、`Tests/`、`ArchTests/`、`IntegrationTests/`、`TestSupport/`、`script/`、`Directory.Build.*`、`*.pdb`、`*.deps.json`、`*.md` 等开发文件，且在非 Core 模组中强制排除并校验不含 Core 共享 DLL 与 `Newtonsoft.Json.dll`
- 使用 `secrets: inherit` 可自动传递仓库/组织级 secrets；所有 `DEEPSEEK_*` secrets 均为可选
