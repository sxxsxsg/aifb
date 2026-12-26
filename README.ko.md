<div align="center">

# aifb

### 오픈 소스 AI 핑거프린트 브라우저

**하나의 아이덴티티 프로필 = 하나의 격리된 브라우저 + 하나의 프록시 + 하나의 AI 에이전트 + 하나의 CLI 샌드박스.**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Release](https://img.shields.io/badge/release-v0.0.2-22c55e.svg)](https://github.com/sxxsxsg/aifb/releases)
![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-64748b.svg)
![Camoucat](https://img.shields.io/badge/Camoucat-0.5.12-f97316.svg)

[English](README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어**

[기능](#features) · [비교](#comparison) · [아키텍처](#architecture) · [다운로드](#download) · [빠른 시작](#quick-start) · [MCP](#mcp) · [제한 사항](#limitations)

</div>

![aifb 아이덴티티 프로필 UI](docs/ui.png)

---

## aifb란?

**aifb**는 아이덴티티를 단순한 브라우저 프로필 이상의 개념으로 다루는 로컬 우선 오픈 소스 핑거프린트 브라우저입니다.

브라우저는 쿠키를 분리해 관리할 수 있지만, 함께 실행되는 터미널은 여전히 기본 Git 아이덴티티와 상속받은 자격 증명, 그리고 완전히 다른 네트워크 연결을 사용할 수 있습니다. AI 에이전트는 또 다른 실행 환경을 추가할 수도 있습니다.

aifb를 사용하면 이 세 가지가 모두 동일한 아이덴티티 프로필 내에서 작동합니다.

- **브라우저** — 지속적으로 유지되는 기기 핑거프린트, 격리된 쿠키, 분리된 로그인 상태.
- **네트워크** — 프로필에 연결된 프록시와 검증 실패 시 연결을 차단하는 아웃바운드 경로 검증.
- **AI 에이전트** — 원하는 모델을 직접 연결하고, 민감한 단계는 사용자에게 넘기며, 반복 가능한 워크플로를 기록합니다.
- **CLI 샌드박스** — 별도의 구성 디렉터리와 Git 아이덴티티를 사용하며, 브라우저와 동일한 네트워크 아웃바운드 경로를 사용합니다.

기반 브라우저 엔진은 이전에 Camoufox로 알려진 [Camoucat](#browser-engine)입니다. aifb는 이 엔진에 아이덴티티 관리, 자동화 및 개발자 도구를 추가합니다.

> **하나의 프로필, 하나의 일관된 기기.** 브라우저를 닫고 다음 날 다시 열어도 프로필은 실행할 때마다 새로운 핑거프린트를 생성하지 않고 기존 핑거프린트를 유지합니다.

## 기능

### 지속적으로 유지되는 아이덴티티 프로필

각 프로필은 고유한 브라우저 핑거프린트와 브라우징 상태를 갖습니다. 서로 다른 프로필은 쿠키와 로그인 정보를 분리해 관리하며, 동일한 프로필은 여러 번 실행해도 기기 아이덴티티를 유지합니다.

**10가지 기기 템플릿** 중에서 선택하고 내장된 일관성 자체 검사 기능을 사용해 로케일, 시간대, IP 주소, 화면 및 운영 체제 간의 관계를 확인하세요.

| 구성 요소 | 프로필 동작 |
| :--- | :--- |
| 기기 핑거프린트 | 프로필별로 생성되며 다시 실행해도 유지됨 |
| 쿠키 및 로그인 | 프로필 간 격리 |
| 기기 템플릿 | 사전 정의된 템플릿 10개 중에서 선택 |
| 일관성 검사 | 로케일, 시간대, IP, 화면 및 OS 검사 |
| 프록시 | 프로필에 연결되며 아웃바운드 경로 검증 |
| CLI 환경 | 별도의 구성 및 Git 아이덴티티 |

### 검증 실패 시 연결을 차단하는 프록시 바인딩

프로필의 네트워크 구성은 아이덴티티의 일부입니다. aifb는 프록시가 작동한다고 단순히 가정하지 않고 구성된 아웃바운드 경로를 검증합니다.

검증에 실패하면 aifb는 프록시를 거치지 않는 연결로 전환하는 대신 연결을 차단합니다. 브라우저와 CLI 샌드박스는 동일한 아웃바운드 경로를 사용합니다.

**현재 지원:** SOCKS5.

### 사용자가 직접 제어권을 넘겨받을 수 있는 AI 에이전트

자신의 API 키를 사용해 원하는 **OpenAI 호환 엔드포인트**에 연결하세요. 에이전트는 선택한 브라우저 프로필 내에서 기존 세션과 네트워크 구성을 사용해 작동합니다.

민감한 상호작용은 사용자가 직접 제어합니다. 작업이 다음 단계에 도달하면 에이전트가 사용자에게 제어권을 넘깁니다.

- 비밀번호 입력
- CAPTCHA 인증
- 결제 단계

모델 제공업체를 직접 선택하고 세션의 민감한 부분에 대한 제어권을 유지할 수 있습니다.

### 한 번 기록하고 모델 없이 재실행

에이전트 작업에 이름을 지정해 워크플로로 저장하고 나중에 재실행하세요. 워크플로는 모델에 매번 각 단계를 다시 결정하도록 요청하는 대신 레이블을 사용해 상호작용을 식별합니다.

```bash
# Run an agent task and save the workflow
aifb agent jp-work "task" --save-as flow1

# Replay the saved workflow
aifb workflow replay jp-work flow1
```

**재실행 시 모델 비용은 발생하지 않습니다.** 최초 에이전트 실행 시에는 모델 제공업체에서 요금을 부과할 수 있지만, 재실행에는 추가 모델 호출이 필요하지 않습니다.

### 아이덴티티별 CLI 샌드박스

브라우저 격리만으로는 함께 실행되는 개발자 도구까지 분리할 수 없습니다. 이를 위해 aifb는 아이덴티티별 CLI 환경을 제공합니다.

```bash
aifb sandbox run jp-work -- claude
```

| 환경 | 격리 방식 |
| :--- | :--- |
| `CLAUDE_CONFIG_DIR` | 아이덴티티별 구성 디렉터리 |
| `CODEX_HOME` | 아이덴티티별 구성 디렉터리 |
| Git | 별도의 Git 아이덴티티 |
| 상속된 자격 증명 | 상위 환경에서 상속된 자격 증명 제거 |
| 네트워크 | 프로필의 브라우저와 동일한 아웃바운드 경로 |

### 데스크톱, 웹, CLI 또는 MCP

워크플로에 맞는 인터페이스를 사용하세요. 네 가지 인터페이스 모두 동일한 프로필 모델을 기반으로 작동합니다.

| 인터페이스 | 적합한 용도 |
| :--- | :--- |
| **데스크톱** | Tauri 2 애플리케이션에서 아이덴티티 관리 및 대화형 브라우징 |
| **Web UI** | `127.0.0.1`에 바인딩되고 토큰 인증을 사용하는 로컬 브라우저 기반 관리 |
| **CLI** | 에이전트 실행, 워크플로 재실행 및 샌드박스에서 명령어 실행 |
| **MCP** | MCP 클라이언트에 프로필, 브라우저, 에이전트 및 워크플로 도구에 대한 접근 권한 제공 |

## 비교

Camoucat은 브라우저 엔진입니다. aifb는 해당 엔진을 기반으로 구축된 아이덴티티 관리 및 자동화 계층입니다.

| 기능 | aifb | Camoucat 엔진 | 일반적인 탐지 방지 브라우저 |
| :--- | :---: | :---: | :---: |
| 오픈 소스 | ✅ Apache-2.0 | ✅ MPL-2.0 | 제품마다 다름 |
| 엔진 수준의 핑거프린트 스푸핑 | ✅ Camoucat 사용 | ✅ | 제품마다 다름 |
| 프로필별 핑거프린트 유지 | ✅ | 아니요, 실행 시 다시 생성 | 일반적으로 지원 |
| 아이덴티티 프로필 관리 | ✅ | — | 일반적으로 지원 |
| 쿠키 및 로그인 격리 | ✅ | 관리하지 않음 | 일반적으로 지원 |
| 기기 템플릿 | ✅ 10개 | 관리하지 않음 | 제품마다 다름 |
| 내장 일관성 자체 검사 | ✅ | — | 제품마다 다름 |
| 검증 실패 시 연결을 차단하는 프록시 검증 | ✅ | 관리하지 않음 | 제품마다 다름 |
| 자체 API 키 사용(BYOK) AI 에이전트 내장 | ✅ | — | 제품마다 다름 |
| 민감한 단계에서 사용자에게 제어권 전환 | ✅ | — | 제품마다 다름 |
| 모델 없는 워크플로 재실행 | ✅ | — | 제품마다 다름 |
| 아이덴티티별 CLI 샌드박스 | ✅ | — | 제품마다 다름 |
| MCP 서버 | ✅ 도구 9개 | — | 제품마다 다름 |
| 로컬 우선, 원격 측정 데이터 수집 없음 | ✅ | aifb에서 원격 측정 비활성화 | 제품마다 다름 |

마지막 열은 개별 공급업체에 대한 벤치마크가 아니라 광범위한 제품군의 특성을 설명합니다. 대시는 해당 기능이 엔진의 역할 범위를 벗어남을 의미합니다.

## 아키텍처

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

### 브라우저 엔진

이전에 Camoufox로 알려진 Camoucat은 브라우저 엔진 수준에서 핑거프린트 스푸핑을 구현하는 MPL-2.0 라이선스의 Firefox 포크입니다.

Camoucat을 단독으로 사용하면 실행할 때마다 핑거프린트를 다시 생성합니다. 아이덴티티는 관리하지 않습니다. aifb는 각 프로필의 핑거프린트를 유지하고 관련 브라우저 상태, 네트워크 구성 및 실행 환경을 관리합니다.

| 구성 요소 | 세부 정보 |
| :--- | :--- |
| 엔진 버전 | Camoucat `0.5.12` — 버전 고정 |
| 브라우저 계열 | Firefox |
| 엔진 원격 측정 | 비활성화 |
| aifb 애플리케이션 | 약 20 MB |
| 최초 실행 시 엔진 다운로드 | 글꼴 포함 약 1.3 GB |
| 다운로드 무결성 | 해시로 검증 |
| 엔진 저장 공간 | 프로필 간 공유 |

엔진은 한 번만 다운로드한 후 공유됩니다. 프로필을 추가로 생성해도 1.3 GB의 엔진을 다시 다운로드할 필요가 없습니다.

## 다운로드

### v0.0.2

[GitHub Releases](https://github.com/sxxsxsg/aifb/releases)에서 최신 패키지를 다운로드하세요.

| 플랫폼 | 패키지 | 다운로드 |
| :--- | :--- | :---: |
| macOS · Apple Silicon | `.dmg` | [다운로드](https://github.com/sxxsxsg/aifb/releases) |
| Windows | `setup.exe` | [다운로드](https://github.com/sxxsxsg/aifb/releases) |
| Windows · 포터블 | `portable.zip` | [다운로드](https://github.com/sxxsxsg/aifb/releases) |
| Linux | `.AppImage` | [다운로드](https://github.com/sxxsxsg/aifb/releases) |
| Linux · Debian 패키지 | `.deb` | [다운로드](https://github.com/sxxsxsg/aifb/releases) |

> [!IMPORTANT]
> v0.0.1 패키지는 **서명되지 않았습니다**. 운영 체제에서 보안 경고를 표시할 수 있습니다. 공식 저장소에서만 다운로드하고 패키지를 열기 전에 출처를 확인하세요.

최초 실행 시 공유 브라우저 엔진과 글꼴을 위해 약 **1.3 GB**의 공간을 확보하세요. 애플리케이션 자체의 다운로드 크기는 약 **20 MB**입니다.

## 빠른 시작

### 1. 소스에서 설치

개발하려면 저장소 루트에서 시작해 Python 가상 환경을 생성하세요.

```bash
python3 -m venv .venv
```

macOS 또는 Linux에서 활성화하세요.

```bash
source .venv/bin/activate
```

또는 Windows PowerShell에서 활성화하세요.

```powershell
.venv\Scripts\Activate.ps1
```

프로젝트를 설치하고 브라우저 엔진을 다운로드하세요.

```bash
pip install -e ".[dev]"
camoucat fetch
```

### 2. 첫 번째 프로필 생성

다음 예제에서는 `win-office-jp` 기기 템플릿과 로컬 SOCKS5 프록시를 사용합니다.

```bash
aifb profile create jp-work --template win-office-jp --proxy socks5://127.0.0.1:1080
```

프록시 주소를 정상적으로 작동하는 자신의 SOCKS5 엔드포인트로 바꾸세요. 이 예제에서는 프록시가 이미 `1080` 포트에서 연결을 수신하고 있다고 가정합니다.

### 3. 로컬 Web UI 시작

```bash
aifb serve
```

Web UI는 `127.0.0.1`에 바인딩되며 토큰 인증을 사용합니다. 이를 사용해 프로필과 브라우저 세션을 로컬에서 관리하세요.

### 4. 에이전트 작업 실행

OpenAI 호환 엔드포인트와 API 키를 구성한 다음 프로필 내에서 작업을 실행하세요.

```bash
aifb agent jp-work "task" --save-as flow1
```

`task`를 원하는 지시문으로 바꾸세요. `--save-as` 옵션은 나중에 사용할 수 있도록 이름이 지정된 워크플로를 기록합니다.

### 5. 워크플로 재실행

```bash
aifb workflow replay jp-work flow1
```

### 6. 동일한 아이덴티티에서 CLI 도구 실행

```bash
aifb sandbox run jp-work -- claude
```

이 명령어는 프로필의 CLI 구성, Git 아이덴티티 및 네트워크 아웃바운드 경로를 사용해 실행됩니다.

## MCP

내장 Model Context Protocol 서버는 `stdio`를 통해 **9개의 도구**를 제공합니다. 별도의 HTTP 전송 방식은 필요하지 않습니다.

### Claude Code와 연결

```bash
claude mcp add aifb -- aifb mcp
```

### 서버 직접 시작

```bash
aifb mcp
```

다른 MCP 클라이언트의 경우 실행 파일을 `aifb`로, 인수를 `mcp`로 설정하세요.

### 사용 가능한 도구

| 도구 | 용도 |
| :--- | :--- |
| `profile_list` | 아이덴티티 프로필 목록 조회 |
| `profile_create` | 아이덴티티 프로필 생성 |
| `profile_check` | 프로필 일관성 검사 |
| `browser_launch` | 프로필의 브라우저 실행 |
| `browser_close` | 프로필의 브라우저 종료 |
| `agent_run` | AI 에이전트 작업 실행 |
| `workflow_list` | 기록된 워크플로 목록 조회 |
| `workflow_replay` | 저장된 워크플로 재실행 |
| `sandbox_env` | 프로필의 샌드박스 환경 가져오기 |

## 설계 원칙

| 원칙 | 의미 |
| :--- | :--- |
| **로컬 우선** | 아이덴티티 관리는 로컬에서 실행됩니다. Web UI는 루프백 주소에서 연결을 수신합니다. |
| **원격 측정 데이터 수집 없음** | aifb는 사용 관련 원격 측정 데이터를 수집하지 않습니다. 엔진의 원격 측정 기능은 비활성화됩니다. |
| **비밀 정보는 OS 키링에 보관** | 구성에는 비밀 정보의 원본 값 대신 자격 증명에 대한 참조를 저장합니다. |
| **실패 시 연결 차단** | 프록시 검증에 실패하더라도 직접 연결로 전환되어서는 안 됩니다. |
| **일관된 아이덴티티** | 프로필은 여러 번 실행해도 기기 핑거프린트를 유지합니다. |
| **사용자 제어** | 비밀번호 입력, CAPTCHA 인증 및 결제는 사용자에게 제어권을 넘깁니다. |

로컬 우선이 오프라인을 의미하지는 않습니다. 브라우징에는 네트워크를 사용하고, 엔진은 최초 다운로드가 필요하며, AI 요청은 사용자가 구성한 모델 엔드포인트로 전송됩니다.

## 검증 결과

다음은 테스트 중 관찰된 결과입니다. 테스트에 사용된 구성에 대한 결과이며, 모든 컴퓨터, 프록시 또는 웹사이트에서 동일한 결과를 보장하지는 않습니다.

| 검사 항목 | 관찰된 결과 |
| :--- | :--- |
| CreepJS · Headless | 0% |
| CreepJS · Stealth | 0% |
| Pixelscan | 사람으로 판정 |
| WebRTC | 누출이 관찰되지 않음 |
| 가정용 프록시 체인 | 검증 완료 |

브라우저 진단 및 타사 탐지 방식은 시간이 지남에 따라 변경됩니다. 검사에 통과했다고 해서 익명성이 입증되거나 웹사이트에서 접근을 허용한다는 보장은 없습니다.

## 제한 사항

- **데스크톱 우선 브라우징.** 그래픽 인터페이스가 있는 데스크톱 브라우저가 기본 환경입니다. GPU가 없는 헤드리스 환경에서는 WebGL을 사용할 수 없거나 `llvmpipe` 소프트웨어 렌더링을 사용할 수 있습니다.
- **Firefox 호환성.** Camoucat은 Firefox를 기반으로 합니다. Chrome 고유의 동작을 요구하는 웹사이트는 예상대로 작동하지 않을 수 있습니다.
- **SOCKS5만 지원.** 현재 다른 프록시 프로토콜은 지원되지 않습니다.
- **서명되지 않은 패키지.** v0.0.1 데스크톱 빌드에는 코드 서명이 없습니다.
- **모델 비용.** 에이전트 실행 비용은 선택한 엔드포인트와 해당 요금 정책에 따라 달라집니다. 기록된 워크플로를 재실행할 때만 모델 비용이 발생하지 않습니다.
- **외부 변경 사항.** 레이블 기반 워크플로는 대상 인터페이스에 의존합니다. 웹사이트에서 레이블이나 상호작용 흐름을 변경하면 재실행에 영향을 줄 수 있습니다.

> aifb는 개인정보 보호, 아이덴티티 격리 및 합법적인 다중 계정 관리를 위해 설계되었습니다. 이용 정지를 우회하거나 서비스의 접근 제한을 무력화하기 위한 도구가 아닙니다.

## 라이선스

**aifb**는 [Apache License 2.0](LICENSE)에 따라 배포됩니다.

**Camoucat**은 [Mozilla Public License 2.0](https://www.mozilla.org/en-US/MPL/2.0/)에 따라 라이선스가 부여된 별도의 브라우저 엔진입니다. 기존 라이선스 조건이 계속 적용됩니다.

---

<div align="center">

**aifb** · 하나의 프로필, 하나의 일관된 기기.

[다운로드](https://github.com/sxxsxsg/aifb/releases) · [빠른 시작](#quick-start) · [맨 위로](#aifb)

</div>
