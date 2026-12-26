<div align="center">

# aifb

### 开源 AI 指纹浏览器

**一个身份配置文件 = 一个隔离的浏览器 + 一个代理 + 一个 AI 智能体 + 一个 CLI 沙箱。**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Release](https://img.shields.io/badge/release-v0.0.2-22c55e.svg)](https://github.com/sxxsxsg/aifb/releases)
![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-64748b.svg)
![Camoucat](https://img.shields.io/badge/Camoucat-0.5.12-f97316.svg)

[English](README.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md)

[功能特性](#features) · [对比](#comparison) · [架构](#architecture) · [下载](#download) · [快速开始](#quick-start) · [MCP](#mcp) · [局限性](#limitations)

</div>

![aifb 身份 Profile 界面](docs/ui.png)

---

## 什么是 aifb？

**aifb** 是一款本地优先的开源指纹浏览器，在它看来，一个身份不仅仅是一个浏览器配置文件。

浏览器可以隔离 Cookie，但与其一同使用的终端可能仍在使用你的默认 Git 身份、继承的凭据以及完全不同的网络连接。AI 智能体还可能引入另一套执行环境。

使用 aifb，三者都在同一个身份配置文件下运行。

- **浏览器** — 持久化的设备指纹、隔离的 Cookie 和独立的登录状态。
- **网络** — 绑定代理，并在网络出口验证失败时阻断连接。
- **AI 智能体** — 使用你自己的模型，将敏感步骤交还人工处理，并录制可重复执行的工作流。
- **CLI 沙箱** — 独立的配置目录、Git 身份，以及与浏览器相同的网络出口。

底层浏览器引擎为 [Camoucat](#browser-engine)，原名 Camoufox。aifb 在此基础上提供身份管理、自动化和开发者工具。

> **一个配置文件，一台稳定的设备。** 关闭浏览器，明天再回来时，配置文件仍会保留原有指纹，而不是在每次启动时生成新的指纹。

## 功能特性

### 持久化身份配置文件

每个配置文件都拥有自己的浏览器指纹和浏览状态。不同配置文件的 Cookie 和登录状态相互隔离，而同一配置文件在多次启动时会保留其设备身份。

从 **10 种设备模板**中进行选择，并使用内置的一致性自检功能检查区域设置、时区、IP 地址、屏幕和操作系统之间的关联。

| 组件 | 配置文件行为 |
| :--- | :--- |
| 设备指纹 | 为配置文件生成，并在多次启动之间持久保存 |
| Cookie 和登录状态 | 在不同配置文件之间相互隔离 |
| 设备模板 | 从 10 种预定义模板中选择 |
| 一致性检查 | 涵盖区域设置、时区、IP、屏幕和操作系统 |
| 代理 | 绑定到配置文件，并验证网络出口 |
| CLI 环境 | 独立的配置和 Git 身份 |

### 验证失败即阻断的代理绑定

配置文件的网络配置是其身份的一部分。aifb 会验证配置的网络出口，而不是默认假定代理正常工作。

如果验证失败，aifb 会阻断连接，而不是回退到不经过代理的直连方式。浏览器和 CLI 沙箱使用相同的网络出口。

**当前支持：** SOCKS5。

### 支持人工接管的 AI 智能体

使用你自己的 API 密钥连接任意**兼容 OpenAI 的端点**。智能体在选定的浏览器配置文件中运行，使用其现有的会话和网络配置。

敏感交互始终由人工掌控。当任务进行到以下步骤时，智能体会将控制权交还给用户：

- 输入密码
- 验证码验证
- 支付步骤

你可以自行选择模型提供商，并始终掌控会话中的敏感环节。

### 一次录制，无需模型即可回放

将智能体任务保存为命名工作流，稍后即可回放。工作流使用标签识别交互操作，而无需让模型重新决定每一个步骤。

```bash
# Run an agent task and save the workflow
aifb agent jp-work "task" --save-as flow1

# Replay the saved workflow
aifb workflow replay jp-work flow1
```

**回放的模型调用成本为零。** 首次运行智能体时，模型提供商可能会收取费用；回放时则无需再次调用模型。

### 每个身份都有独立的 CLI 沙箱

仅隔离浏览器并不能隔离与其一同运行的开发者工具。为此，aifb 为每个身份提供独立的 CLI 环境。

```bash
aifb sandbox run jp-work -- claude
```

| 环境 | 隔离行为 |
| :--- | :--- |
| `CLAUDE_CONFIG_DIR` | 每个身份拥有独立的配置目录 |
| `CODEX_HOME` | 每个身份拥有独立的配置目录 |
| Git | 独立的 Git 身份 |
| 继承的凭据 | 移除从父环境继承的凭据 |
| 网络 | 与配置文件中的浏览器使用相同的网络出口 |

### 桌面端、Web、CLI 或 MCP

选择适合你工作流程的界面。四种界面均基于同一个配置文件模型运行。

| 界面 | 最适用场景 |
| :--- | :--- |
| **桌面端** | 在 Tauri 2 应用程序中管理身份和进行交互式浏览 |
| **Web UI** | 通过浏览器进行本地管理，绑定到 `127.0.0.1` 并使用令牌认证 |
| **CLI** | 运行智能体、回放工作流以及在沙箱中执行命令 |
| **MCP** | 允许 MCP 客户端访问配置文件、浏览器、智能体和工作流工具 |

## 对比

Camoucat 是一款浏览器引擎。aifb 则是围绕该引擎构建的身份管理与自动化层。

| 功能 | aifb | Camoucat 引擎 | 典型的反检测浏览器 |
| :--- | :---: | :---: | :---: |
| 开源 | ✅ Apache-2.0 | ✅ MPL-2.0 | 因产品而异 |
| 引擎级指纹伪装 | ✅ 通过 Camoucat 实现 | ✅ | 因产品而异 |
| 每个配置文件拥有持久化指纹 | ✅ | 否，启动时重新生成 | 常见 |
| 身份配置文件管理 | ✅ | — | 常见 |
| Cookie 和登录状态隔离 | ✅ | 不提供管理 | 常见 |
| 设备模板 | ✅ 10 种 | 不提供管理 | 因产品而异 |
| 内置一致性自检 | ✅ | — | 因产品而异 |
| 代理验证失败即阻断 | ✅ | 不提供管理 | 因产品而异 |
| 内置支持自带密钥（BYOK）的 AI 智能体 | ✅ | — | 因产品而异 |
| 敏感步骤由人工接管 | ✅ | — | 因产品而异 |
| 无需模型的工作流回放 | ✅ | — | 因产品而异 |
| 每个身份拥有独立的 CLI 沙箱 | ✅ | — | 因产品而异 |
| MCP 服务器 | ✅ 9 个工具 | — | 因产品而异 |
| 本地优先、零遥测 | ✅ | 在 aifb 中已禁用遥测 | 因产品而异 |

最后一列描述的是一个广泛的产品类别，而非针对各个厂商的基准测试。破折号表示该功能不属于引擎的职责范围。

## 架构

```mermaid
flowchart TB
    Desktop[Desktop · Tauri 2]
    Web[Local Web UI]
    CLI[Command line]
    MCP[MCP · stdio]

    Desktop --> Core
    Web --> Core
    CLI --> Core
    MCP --> Core

    Core[aifb · Identity management]
    Core --> Profile

    subgraph Profile[Identity profile]
        Device[Persistent fingerprint]
        State[Cookies and login state]
        Browser[Isolated browser]
        Agent[AI agent]
        Workflow[Recorded workflows]
        Sandbox[CLI sandbox]
        Proxy[Bound SOCKS5 proxy]

        Device --> Browser
        State --> Browser
        Agent --> Browser
        Workflow --> Browser
        Browser --> Proxy
        Sandbox --> Proxy
    end

    Engine[Shared Camoucat 0.5.12 engine] --> Browser
    Agent -.-> Model[Your OpenAI-compatible endpoint]
    Proxy --> Check{Egress verified?}
    Check -->|Yes| Network[Network]
    Check -->|No| Stop[Stop · fail closed]
```

### 浏览器引擎

Camoucat 原名 Camoufox，是一个采用 MPL-2.0 许可证的 Firefox 分支，在浏览器引擎层面实现指纹伪装。

单独使用时，Camoucat 会在每次启动时重新生成指纹。它不负责身份管理。aifb 为每个配置文件持久保存指纹，并管理相关的浏览器状态、网络配置和执行环境。

| 组件 | 详情 |
| :--- | :--- |
| 引擎版本 | Camoucat `0.5.12` — 固定版本 |
| 浏览器系列 | Firefox |
| 引擎遥测 | 已禁用 |
| aifb 应用程序 | 约 20 MB |
| 首次运行时下载的引擎 | 约 1.3 GB，包含字体 |
| 下载完整性 | 通过哈希校验 |
| 引擎存储 | 所有配置文件共享 |

引擎只需下载一次，即可共享使用。创建其他配置文件时无需再次下载 1.3 GB 的引擎。

## 下载

### v0.0.2

从 [GitHub Releases](https://github.com/sxxsxsg/aifb/releases) 获取最新安装包。

| 平台 | 安装包 | 下载 |
| :--- | :--- | :---: |
| macOS · Apple Silicon | `.dmg` | [下载](https://github.com/sxxsxsg/aifb/releases) |
| Windows | `setup.exe` | [下载](https://github.com/sxxsxsg/aifb/releases) |
| Windows · 便携版 | `portable.zip` | [下载](https://github.com/sxxsxsg/aifb/releases) |
| Linux | `.AppImage` | [下载](https://github.com/sxxsxsg/aifb/releases) |
| Linux · Debian 软件包 | `.deb` | [下载](https://github.com/sxxsxsg/aifb/releases) |

> [!IMPORTANT]
> v0.0.1 的安装包**未经签名**。你的操作系统可能会显示安全警告。请仅从官方仓库下载，并在打开安装包之前核实来源。

首次启动时，请为共享的浏览器引擎和字体预留约 **1.3 GB** 的空间。应用程序本身的下载大小约为 **20 MB**。

## 快速开始

### 1. 从源码安装

进行开发时，请从仓库根目录开始，创建一个 Python 虚拟环境。

```bash
python3 -m venv .venv
```

在 macOS 或 Linux 上激活虚拟环境：

```bash
source .venv/bin/activate
```

或者在 Windows PowerShell 中激活：

```powershell
.venv\Scripts\Activate.ps1
```

安装项目并获取浏览器引擎：

```bash
pip install -e ".[dev]"
camoucat fetch
```

### 2. 创建你的第一个配置文件

以下示例使用 `win-office-jp` 设备模板和本地 SOCKS5 代理。

```bash
aifb profile create jp-work --template win-office-jp --proxy socks5://127.0.0.1:1080
```

将代理地址替换为你自己可用的 SOCKS5 端点。该示例假定已有代理正在监听 `1080` 端口。

### 3. 启动本地 Web UI

```bash
aifb serve
```

Web UI 绑定到 `127.0.0.1`，并使用令牌认证。你可以通过它在本地管理配置文件和浏览器会话。

### 4. 运行智能体任务

配置兼容 OpenAI 的端点和 API 密钥，然后在配置文件中运行任务。

```bash
aifb agent jp-work "task" --save-as flow1
```

将 `task` 替换为你的指令。`--save-as` 选项会录制一个命名工作流，供后续使用。

### 5. 回放工作流

```bash
aifb workflow replay jp-work flow1
```

### 6. 使用同一身份启动 CLI 工具

```bash
aifb sandbox run jp-work -- claude
```

该命令使用配置文件的 CLI 配置、Git 身份和网络出口运行。

## MCP

内置的模型上下文协议（Model Context Protocol）服务器通过 `stdio` 提供 **9 个工具**。无需单独的 HTTP 传输层。

### 使用 Claude Code 连接

```bash
claude mcp add aifb -- aifb mcp
```

### 直接启动服务器

```bash
aifb mcp
```

对于其他 MCP 客户端，请将 `aifb` 配置为可执行文件，并将 `mcp` 配置为其参数。

### 可用工具

| 工具 | 用途 |
| :--- | :--- |
| `profile_list` | 列出身份配置文件 |
| `profile_create` | 创建身份配置文件 |
| `profile_check` | 检查配置文件的一致性 |
| `browser_launch` | 启动配置文件对应的浏览器 |
| `browser_close` | 关闭配置文件对应的浏览器 |
| `agent_run` | 运行 AI 智能体任务 |
| `workflow_list` | 列出已录制的工作流 |
| `workflow_replay` | 回放已保存的工作流 |
| `sandbox_env` | 获取配置文件的沙箱环境 |

## 设计原则

| 原则 | 含义 |
| :--- | :--- |
| **本地优先** | 身份管理在本地运行。Web UI 监听回环地址。 |
| **零遥测** | aifb 不收集使用情况遥测数据。引擎遥测已禁用。 |
| **敏感信息保存在操作系统密钥环中** | 配置中存储的是凭据引用，而非原始密钥值。 |
| **失败即阻断** | 代理验证失败时，绝不能回退到直接连接。 |
| **稳定的身份** | 配置文件在多次启动之间保留其设备指纹。 |
| **人工掌控** | 密码、验证码和支付操作均交还用户处理。 |

本地优先并不意味着离线运行。浏览网页需要使用网络，引擎需要在首次使用时下载，AI 请求则会发送到你配置的模型端点。

## 验证结果

以下结果来自测试期间的实际观察。它们反映的是受测配置的表现，并不保证在所有设备、代理或网站上都能获得相同结果。

| 检查项 | 观察结果 |
| :--- | :--- |
| CreepJS · Headless | 0% |
| CreepJS · Stealth | 0% |
| Pixelscan | 判定为真人 |
| WebRTC | 未观察到泄漏 |
| 住宅代理链 | 已验证 |

浏览器诊断工具和第三方检测方法会随时间变化。成功通过检查并不能证明匿名性，也不能保证网站会允许访问。

## 局限性

- **优先支持桌面浏览。** 主要运行环境是带图形界面的桌面浏览器。没有 GPU 的无头环境可能缺少 WebGL 支持，或使用 `llvmpipe` 进行软件渲染。
- **Firefox 兼容性。** Camoucat 基于 Firefox。依赖 Chrome 特有行为的网站可能无法按预期运行。
- **仅支持 SOCKS5。** 目前不支持其他代理协议。
- **安装包未经签名。** v0.0.1 桌面版构建未进行代码签名。
- **模型费用。** 智能体的运行费用取决于你选择的端点及其定价。只有回放已录制的工作流时，模型调用成本才为零。
- **外部变化。** 基于标签的工作流依赖目标界面。网站更改标签或交互流程可能会影响回放。

> aifb 旨在保护隐私、隔离身份以及合法管理多个账号。它并非为绕过封禁或突破服务的访问限制而设计。

## 许可证

**aifb** 根据 [Apache License 2.0](LICENSE) 发布。

**Camoucat** 是一款独立的浏览器引擎，采用 [Mozilla Public License 2.0](https://www.mozilla.org/en-US/MPL/2.0/) 许可。其原始许可条款继续适用。

---

<div align="center">

**aifb** · 一个配置文件，一台稳定的设备。

[下载](https://github.com/sxxsxsg/aifb/releases) · [快速开始](#quick-start) · [返回顶部](#aifb)

</div>
