# litellm-copilot-gateway

GitHub Copilot 구독 모델(Claude · GPT · Gemini · Grok …)을 **Claude Code**와 **OpenAI Codex**(CLI · VS Code 확장)에서 쓰는 로컬 게이트웨이.
Windows 네이티브 · macOS · Linux · WSL 에서 **같은 명령**으로 동작한다 (WSL 불필요).

| 명령 | 역할 |
|---|---|
| `ccp` | Copilot 백엔드로 Claude Code 실행 (평소 `claude`는 영향 없음) |
| `ccx` | Copilot 백엔드로 Codex CLI 실행, `ccx code` = VS Code(별도 프로필) + Codex 확장 |
| `ccgw` | 게이트웨이 관리: `setup` `login` `start` `stop` `restart` `status` `refresh` `codex-setup` `autostart` `models` `logs` `env` `doctor` `paths` |

## 설치

사전 준비: [uv](https://docs.astral.sh/uv/), Node.js 22.13+(`node`, `npm`; copilot-api 2.6.15 요구 버전), Copilot을 쓸 수 있는 GitHub 계정, 쓰려는 클라이언트(`claude` 및/또는 `codex` 또는 VS Code `openai.chatgpt` 확장).

```bash
uv tool install --python 3.13 git+https://github.com/EON-LEE/litellm-copilot-gateway
ccgw setup      # 마스터키 생성 → copilot-api 2.6.15 설치 → GitHub device 로그인 → 모델 설정 생성
ccgw doctor     # 전제조건 · LiteLLM 패치(P1–P7) · copilot-api 핀 확인
```

PowerShell / bash / zsh 모두 동일. 업데이트는 `uv tool upgrade litellm-copilot-gateway`.
LiteLLM은 패키지 의존성으로 **1.95.0 + fastapi 0.140.6**에 고정되어 함께 설치된다 (별도 `uv tool install litellm` 불필요).

사내망 등에서 npm 미러에 `@jeffreycao/copilot-api@2.6.15`가 없으면:

```powershell
$env:CCGW_NPM_REGISTRY = "https://registry.npmjs.org/"       # 레지스트리 지정
# 또는 다른 머신에서 `npm pack @jeffreycao/copilot-api@2.6.15` 한 tarball 사용
$env:CCGW_COPILOT_API_SOURCE = "C:\path\jeffreycao-copilot-api-2.6.15.tgz"
ccgw setup
```

사내 보안 정책이 PyPI 다운로드를 막으면(예: Defender Network Protection이 `uv.exe`의 `files.pythonhosted.org` 연결 차단), 조직이 제공하는 PyPI 미러를 지정해 설치한다. 보안 설정을 끄거나 우회하지 않는다.

```powershell
uv tool install --python 3.13 --default-index "<조직의 PyPI simple 인덱스 URL>" git+https://github.com/EON-LEE/litellm-copilot-gateway
```

설치 후 `uv`가 안내하면 `uv tool update-shell`로 `ccgw`·`ccp`·`ccx` 폴더를 PATH에 추가하고 새 셸을 연다.

Codex CLI와 Claude Code는 npm 없이도 설치할 수 있다 (`ccx`·`ccp`가 자동으로 찾음):

```powershell
winget install OpenAI.Codex          # Windows (symlink 정책으로 `codex` 별칭이 안 생겨도 ccx가 패키지 폴더에서 찾음)
winget install Anthropic.ClaudeCode  # Windows (패키지 폴더를 PATH에 추가하므로 새 셸에서 `claude` 사용)
# 또는 https://github.com/openai/codex/releases 의 codex-<arch>-pc-windows-msvc.exe / -unknown-linux-musl 바이너리를 PATH에 두거나 CCX_CODEX로 지정
```
```bash
brew install --cask codex        # macOS
npm i -g @openai/codex           # npm
```

## 사용법

```bash
ccp                              # Claude Code (기본: 계정에서 제공하는 최신 Sonnet)
ccp --model claude-gpt-6.1-sol   # 다른 Copilot 모델
ccx                              # Codex TUI (기본: 성능 등급이 가장 높은 최신 OpenAI 모델)
ccx -m claude-sonnet-5.5         # Codex에서 Claude
ccx exec "fix the failing test"  # codex 인자 그대로 전달
ccx code .                       # VS Code(별도 프로필)에서 Codex 확장을 게이트웨이로
ccgw models                      # 실제 모델명 · ID · 컨텍스트 · 입력/출력 한도 · 기본값
ccgw status                      # 포트 · 소유 프로세스 · readiness
```

- `ccp`/`ccx`는 실행마다 Copilot 카탈로그를 새로 받아 설정을 갱신하고(`--no-refresh`로 생략), 필요한 서비스만 띄운다. 갱신 실패 시 기존 설정으로 기동.
- **모델 목록은 재시작 없이 반영된다.** 실행 중인 LiteLLM은 생성된 설정 파일을 2초마다 확인한다. `model_list`와 숨김 별칭만 바뀌었으면 라우터에 바로 적용하고, 적용한 설정을 `<data>/run/<서비스>.loaded`에 기록한다. `ccp`·`ccx`·`ccgw start`·`ccgw refresh`는 이 기록을 확인하고, 반영되지 않았을 때만 재시작한다. 모델 목록 외의 설정이 바뀌면 로그에 재시작이 필요하다고 남기고 `ccgw refresh`가 `ccgw restart <서비스>`를 안내한다.
  - LiteLLM은 `CCGW_REFRESH_MINUTES`(기본 60분, `0`은 끔)마다 직접 카탈로그를 다시 받는다. 그래서 Orca처럼 `ccp`/`ccx`를 거치지 않는 클라이언트에도 새 모델이 반영된다. 이 경로는 copilot-api(:4141)를 재시작하지 않는다. WebSearch 보조 모델 동기화는 다음 `ccgw start`/`ccp` 때 이뤄진다.
- **기본 제외 모델**: 모든 설치에서 `claude-haiku-4.5`, `claude-opus-4.8`, `claude-opus-5`, `gpt-5.3-codex`, `gpt-5.6-luna`, `gpt-5.6-sol`, `gpt-5.6-terra`, `mai-code-1.1-flash`를 뺀다(`settings.DEFAULT_EXCLUDE_MODELS`). 목록을 바꾸려면 이 상수를 수정한다.
- **모델 제외**: `CCGW_EXCLUDE_MODELS`(환경변수 또는 `<data>/.env`, 쉼표·공백 구분)에 Copilot 모델 ID를 적으면 기본 제외 모델에 더해 두 설정 모두에서 해당 모델과 숨김 별칭을 뺀다. 종료 예정 모델을 미리 빼는 데 쓴다. 다른 모델로 리다이렉트하지 않으므로 그 이름으로 요청하면 오류가 난다. 카탈로그에는 종료 일정 정보가 없어서 자동으로 판단하지 않는다.
- `ccp`는 기본적으로 `--dangerously-skip-permissions`로 실행되고, 사용자가 준 `--model`·환경변수는 보존한다. `ccp --respect-permissions`는 이 플래그를 추가하지 않아 호출자 또는 Claude Code의 권한 설정을 따른다. 기본 모델은 코드에 고정하지 않고 실행할 때 받은 카탈로그에서 고른다.
  - 메인 모델과 `sonnet`: 계정에서 제공하는 최신 Sonnet. Sonnet이 없으면 메인은 Opus, Haiku 순으로 고른다.
  - `opus`·`haiku`·`fable`: 각 계열의 최신 버전(`-fast` 같은 변형 제외). 구버전 Claude Code가 읽는 `ANTHROPIC_SMALL_FAST_MODEL`은 `haiku`와 같다.
  - 계정에 없는 계열은 설정하지 않는다. 그 슬롯을 고르면 오류가 나며, 다른 계열로 대체하지 않는다.
  - 직접 지정한 모델 변수가 카탈로그에 없으면 실행할 때 경고한다.
- `ccx`는 격리된 `CODEX_HOME`(`<data>/codex`)을 쓰므로 평소 `~/.codex`(ChatGPT 로그인 등)는 그대로다. 첫 실행 때 `config.toml`에 저장하는 기본 모델은 `CCX_MODEL`, 없으면 카탈로그의 `powerful` 등급 OpenAI Responses 모델 중 최신 버전이다. 저장된 모델이나 `-m` 모델이 카탈로그에 없으면 경고만 하고 바꾸지 않는다(`/model` 또는 `ccx -m`으로 변경). 실행 파일 지정: `CCX_CODEX`(없으면 PATH의 `codex`, Windows winget 패키지, 그다음 VS Code 확장 번들 `codex`).
- `ccx code` 첫 실행(별도 프로필): VS Code 로그인 안내는 "Continue without Signing In"으로 건너뛰고, 폴더를 **Trust**해야 Codex 확장이 켜진다(Restricted Mode에선 비활성). ChatGPT 로그인 없이 바로 게이트웨이로 대화된다. Windows에서 뜨는 "Finish Windows setup" 카드는 Codex 샌드박스 설정이며, 파일 수정·명령 실행을 하려면 진행해야 한다(대화만 할 땐 불필요). macOS에서 `code` 명령이 PATH에 없으면 `~/Applications`, `/Applications` 순서로 VS Code 앱을 찾는다.
- 다른 셸/IDE에 직접 연결하려면 `ccgw env claude|codex --shell powershell|posix|cmd`.

### Orca에서 사용 (새 PC 셋업 가이드 — 에이전트가 그대로 실행 가능)

> 이 절은 다른 PC에서 Copilot/Codex 같은 코딩 에이전트에게 "README대로 Orca 셋업해줘"라고 시키면 그대로 수행할 수 있게 쓴 절차다. 순서대로 실행하고 각 단계의 **확인**을 통과해야 다음으로 넘어간다.

**목표 상태**: Orca는 **기본 명령(`codex`, `claude`) 그대로** 실행되고, 전역 Codex/Claude 설정이 로컬 게이트웨이(:4001/:4000)를 가리킨다. 그래서 Orca 설정은 기본값이고, 채팅 기록은 기본 위치(`~/.codex`, `~/.claude`)에 남아 Orca를 재시작해도 이어지며, 모델 선택기에 Copilot 계정의 모든 모델(GPT·Claude·Gemini·Grok·MAI)이 나온다.

#### 무엇을 바꾸는가

| 대상 | 위치 | 바꾸는 내용 | 누가 |
|---|---|---|---|
| 게이트웨이 | `uv tool` 설치, `<data>`(`ccgw paths`) | 설치 · Copilot 로그인 · 서비스 기동 | `ccgw setup`, `ccgw start` |
| 상시 기동 (Windows) | 작업 스케줄러 `copilot-gateway-autostart` | 5분마다 꺼진 서비스만 기동. `ccgw`/`ccp`/`ccx`도 서비스를 이 작업으로 띄움 | `ccgw autostart on` |
| Codex 전역 설정 | `~/.codex/config.toml` (또는 `$CODEX_HOME`) | `# >>> ccgw managed` 블록 2개: `model_provider`, `model_catalog_json`, `[model_providers.copilot_gateway]` | `ccgw codex-setup` (자동) |
| Codex 모델 카탈로그 | `<data>/codex-model-catalog.json` | 계정 모델 목록 | `ccgw codex-setup`, 이후 `ccgw refresh`·주기 갱신이 자동 재생성 |
| Claude 전역 설정 | `~/.claude/settings.json`의 `env` | `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY`, 기본 모델 변수 | 아래 3단계 스크립트 |
| Orca 에이전트 명령 | Orca **Settings → Agents** → Claude/Codex **Command** | **비워서 기본값**(`claude`, `codex`)으로 둔다 | 사용자 또는 4단계 |

바꾸지 않는 것: 생성된 `<data>/config*.yaml`(직접 수정 금지), Orca의 Arguments·권한 모드, `~/.codex`의 기존 채팅·로그인.

#### 1. 사전 준비 (Windows PowerShell 기준, macOS/Linux도 명령 동일)

- uv, Node.js 22.13+, Git, Claude Code(`winget install Anthropic.ClaudeCode`), Orca.
- Codex **0.167.1 이상**. winget `OpenAI.Codex` 0.166은 `codex-code-mode-host.exe`가 빠져 "Code Mode is unavailable … host executable was not found" 오류가 난다. 이때는 [릴리스](https://github.com/openai/codex/releases)의 `codex-x86_64-pc-windows-msvc` 0.167.1+ 압축을 풀어 `codex.exe`와 `codex-code-mode-host.exe`를 **같은 폴더**에 두고 그 폴더를 PATH 앞쪽에 둔다.
- **확인**: `codex --version` ≥ 0.167.1, `claude --version`, `node --version` ≥ 22.13.

#### 2. 게이트웨이 설치 · 로그인 · 기동 · Codex 연결

```powershell
uv tool install --python 3.13 git+https://github.com/EON-LEE/litellm-copilot-gateway   # 사내망이면 --default-index <PyPI 미러>
uv tool update-shell        # 새 셸을 연다
ccgw setup                  # GitHub device 로그인 — 사용자가 브라우저에서 코드 입력 필요
ccgw start; ccgw start codex
ccgw codex-setup            # ~/.codex/config.toml 관리 블록 + 모델 카탈로그 생성
```

- **확인**: `ccgw status`에서 capi/claude/codex 모두 `running`. `codex debug models`에 계정 모델이 `"visibility": "list"`로 나온다. `codex exec --skip-git-repo-check -m gpt-6.2-astra "reply only OK"`와 `-m claude-sonnet-5.5`가 `OK`를 반환한다(모델명은 `ccgw models` 기준).
- `codex-setup`이 "remove … from Codex config.toml"로 중단하면, 예전에 손으로 넣은 `model_provider`/`model_catalog_json`/`[model_providers.*]` 줄을 지우고 다시 실행한다. 처음 수정 시 `config.toml.ccgw-backup`이 남는다.
- `model`이 없으면 카탈로그 기본값을 넣고, 이미 있으면 유지한다(계정에 없으면 경고만).

Windows에서는 이어서 **반드시** 상시 기동을 켠다(관리자 권한 불필요):

```powershell
ccgw autostart on           # 작업 스케줄러 등록 + 즉시 실행
```

- 이유: 터미널·IDE·에이전트(Orca, Copilot 앱)에서 띄운 프로세스는 그 호스트의 Windows **job object**에 묶여, 호스트가 터미널·세션을 닫으면 게이트웨이도 같이 죽는다(`CREATE_BREAKAWAY_FROM_JOB`도 막혀 있음). Orca에서 "됐다 안 됐다" 하는 원인이다. autostart가 켜져 있으면 `ccgw start`·`ccp`·`ccx`는 서비스를 직접 띄우지 않고 이 작업에 맡기고, 작업은 5분마다 꺼진 서비스를 다시 띄운다(부팅·로그온 후 포함).
- **확인**: `ccgw autostart`가 `autostart on`, `<data>\logs\autostart.log`에 `started`/`already running` 기록. 게이트웨이를 띄운 터미널을 닫아도 `ccgw status`가 계속 `running`.
- 끄기: `ccgw autostart off`(이후 `ccgw start`는 다시 직접 띄움). macOS/Linux는 launchd/systemd 사용자 서비스에서 `ccgw start --all`을 실행한다.

#### 3. Claude 전역 연결 (`~/.claude/settings.json`)

토큰을 화면·로그에 출력하지 않고 병합한다:

```powershell
$vals = @{}
ccgw env claude --shell powershell | ForEach-Object { if ($_ -match '^\$env:(\w+) = ''(.*)''$') { $vals[$Matches[1]] = $Matches[2] } }
$d = (ccgw models | Select-String 'Defaults:').Line
if ($d -match 'ccp (\S+)')          { $vals.ANTHROPIC_MODEL = $Matches[1] }
if ($d -match 'opus (\S+?)[,)]')    { if ($Matches[1] -ne '-') { $vals.ANTHROPIC_DEFAULT_OPUS_MODEL = $Matches[1] } }
if ($d -match 'sonnet (\S+?)[,)]')  { if ($Matches[1] -ne '-') { $vals.ANTHROPIC_DEFAULT_SONNET_MODEL = $Matches[1] } }
if ($d -match 'haiku (\S+?)[,)]')   { if ($Matches[1] -ne '-') { $vals.ANTHROPIC_DEFAULT_HAIKU_MODEL = $Matches[1]; $vals.ANTHROPIC_SMALL_FAST_MODEL = $Matches[1] } }
$f = "$HOME\.claude\settings.json"; New-Item -ItemType Directory -Force (Split-Path $f) | Out-Null
$s = if (Test-Path $f) { Copy-Item $f "$f.ccgw-backup"; Get-Content $f -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
if (-not $s.env) { $s | Add-Member env ([pscustomobject]@{}) -Force }
foreach ($k in $vals.Keys) { $s.env | Add-Member $k $vals[$k] -Force }
$s | ConvertTo-Json -Depth 20 | Set-Content $f -Encoding utf8
```

- **확인**: `claude -p "reply only OK"`가 `OK`. 계정에 없는 계열(`-`)은 넣지 않는다(다른 계열로 대체 금지).
- 마스터키(`<data>/.env`)를 다시 만들면 이 단계를 다시 실행한다.

#### 4. Orca 명령을 기본값으로

- 사용자가 할 때: Orca **Settings → Agents**에서 Claude·Codex의 **Command** 칸을 비우고(기본값 `claude`/`codex`), Orca를 **완전히 종료 후 재실행**.
- 에이전트가 할 때(Orca CLI 없이): Orca가 실행 중이면 DB가 덮어써지므로 **반드시 Orca를 완전히 종료**한 뒤 진행한다.
  - 파일: Windows `%APPDATA%\orca\profiles\local-default\profile-state.db` (SQLite, 먼저 백업).
  - 테이블 `profile_state_documents`의 `domain='settings'` 행 `payload`(JSON)에서 `agentCmdOverrides`의 `codex`·`claude` 키를 지운다.
  - 같은 행의 `content_hash`를 새 payload(UTF-8, `separators=(',',':')`, `ensure_ascii=False`)의 **sha256 hex**로, `revision`을 +1, `updated_at`을 현재 epoch ms로 갱신한다. hash가 틀리면 Orca가 행을 거부할 수 있다.
  - Orca를 다시 실행하고 같은 값을 다시 읽어 `agentCmdOverrides`에 codex/claude가 없는지 확인한다.
- Orca의 모델 목록 캐시(`%APPDATA%\orca\agent-model-catalog.db`)는 설정 지문 기준이라 손댈 필요 없다.
- **확인**: Orca에서 새 Codex 채팅을 열면 선택기에 GPT-6.2 Astra·Claude·Gemini 등이 보이고 응답이 온다. 기존 채팅도 이어진다.

#### 문제 해결

| 증상 | 원인 · 조치 |
|---|---|
| `no rollout found for thread id …` | Orca Command가 `ccx …`라 별도 `CODEX_HOME`(`<data>/codex`)을 써서 기존 채팅을 못 찾는다. 4단계로 기본값 복구. Orca에서 `ccx`를 쓰지 않는다. |
| Orca 선택기에 새 모델이 없음 | `ccgw refresh` 후 Orca 새 채팅. 그래도 없으면 `codex debug models`로 카탈로그 확인, `ccgw codex-setup` 재실행. |
| `selector_not_found` / Codex 시작 실패 | 게이트웨이 꺼짐(`ccgw status`) 또는 Command에 남은 `ccx`/`ccp`. `ccgw start; ccgw start codex` 후 Orca 재시작. |
| 됐다 안 됐다 함 · 로그가 오류 없이 끊기고 서비스가 꺼져 있음 | 게이트웨이를 띄운 터미널/에이전트 세션이 닫히면서 job object가 함께 종료시킨 것. `ccgw autostart on`(2단계). `ccgw autostart`가 `off`면 이 원인이다. |
| Code Mode host 없음 | 1단계의 Codex 0.167.1+ 수동 설치. |
| Claude 401/연결 실패 | 3단계 재실행(마스터키 변경) 또는 claude 서비스 기동. |
| Claude 500 `Cannot read properties of undefined (reading 'startsWith')` | 대화 중 system 메시지에 이미지 등 텍스트가 아닌 블록이 있을 때 copilot-api 2.6.15가 죽는 버그. 게이트웨이가 기동 시 번들을 패치한다. 업데이트 후 `ccgw stop capi; ccgw start --all`로 copilot-api를 다시 띄운다. |
| Codex 413 `Payload Too Large` · `failed to parse request` | 스크린샷이 많이 쌓인 긴 Codex 대화가 Copilot의 요청 크기 제한(약 32MiB)을 넘은 것. 게이트웨이가 요청이 24MB를 넘으면 오래된 이미지부터 텍스트 안내로 바꿔 보낸다(`hooks.trim_images`, codex 로그에 `removed N oldest image(s)`). 업데이트 후 `ccgw restart codex`. |

- autostart를 켜면 부팅·로그온 후 최대 5분 안에 자동 기동된다(바로 쓰려면 `ccgw start --all`). 켜지 않았다면 부팅 후 `ccgw start; ccgw start codex`를 한 번 실행해야 한다.
- 되돌리기: `config.toml`의 `# >>> ccgw managed` 블록 삭제(또는 `config.toml.ccgw-backup` 복원), `settings.json.ccgw-backup` 복원.
- `ccp`/`ccx --sync-model-picker`는 Orca 밖에서 stdio app-server를 직접 띄울 때만 쓰는 옵션이다(Claude Code 2.1.318·Codex 0.167.0 이상).
### 기존 bash 버전에서 이전

예전 `~/litellm-copilot-gateway/*.sh`는 새 명령으로 넘겨주는 얇은 shim으로 남아 있어 기존 알리아스(`ccp=…/claude-copilot.sh`)도 동작한다. 새 설치 후에는 알리아스를 지우고 `ccp`/`ccx`/`ccgw`를 직접 쓰면 된다.

- 마스터키: 레거시 `~/litellm-copilot-gateway/.env`의 키를 첫 실행 때 그대로 가져온다.
- 로그인 토큰: 같은 위치(`~/.config/litellm/github_copilot`)를 재사용 → 재로그인 불필요. copilot-api가 예전에 따로 저장한 `github_token`은 더 이상 쓰지 않는다(아래 "Copilot 계정" 참고).
- 포트 4000에 bash 시절 LiteLLM이 떠 있으면 `ccgw restart claude`가 확인 후 교체한다.

## 아키텍처

```
Claude Code ─/v1/messages──▶ LiteLLM :4000 (Anthropic API) ─┐
Codex CLI/VS Code ─/v1/responses─▶ LiteLLM :4001 (Responses) ─┼─▶ copilot-api :4141 ─▶ api.githubcopilot.com
                                                             └─▶ github_copilot provider (chat-only 모델)
```

- 모든 서비스는 `127.0.0.1` 전용, LiteLLM은 마스터키 인증. 포트: `CCGW_PORT`/`CCGW_CODEX_PORT`/`CCGW_CAPI_PORT`.
- **LiteLLM 패치는 메모리에서 적용**: 게이트웨이가 띄우는 LiteLLM 프로세스에서만 import 시점에 소스를 앵커 치환한다. site-packages를 수정하지 않으므로 업그레이드로 지워지지 않고, 앵커가 바뀌면 기동 자체를 거부한다.
- **copilot-api는 전용 prefix에 2.6.15 고정 설치**(`<data>/copilot-api/2.6.15`). 전역 npm/`npx @latest`를 쓰지 않는다. 기동 전 번들의 암묵적 small-model 교체와 system 메시지의 비텍스트 블록(이미지 등) 처리 크래시를 원자적으로 패치하고, `modelMappings`/`claudeAutoModel` 설정이 있으면 기동 거부.
- 프로세스 정지는 포트 소유 PID의 명령줄을 검증한 뒤 그 PID(와 동일 명령의 venv 런처 부모)에만 신호. 다른 프로세스는 거부하고 강제 종료하지 않는다.

| 패치 | 대상 | 내용 |
|---|---|---|
| P1 | github_copilot authenticator | device 로그인 대기 1분 → 10분 |
| P2 | Anthropic→OpenAI 어댑터 | 툴 변환 후 툴이 없으면 강제 `tool_choice` 제거 (WebSearch 400) |
| P3 | Anthropic SSE 어댑터 | Copilot의 usage-only 빈 `choices` 청크 처리 (스트리밍 크래시) |
| P4 | `/v1/models` | 허용 목록의 Copilot 표시명·설명·컨텍스트 노출 (Claude Code 모델 피커) |
| P5 | Responses→Chat 변환 | Codex 히스토리의 빈 assistant 메시지 제거 · 텍스트를 tool call 앞으로 (Claude prefill 400) |
| P6 | Responses 스트림 | reasoning/tool call로 시작한 스트림에서도 message item 생성 (Codex 텍스트 유실) |
| P7 | Anthropic 구조화 출력 | 폐기된 `output_format`을 `output_config.format`으로 이동, effort 보존 (Codex→Claude JSON 스키마 400) |

### 데이터 위치 (`ccgw paths`)

| OS | 기본 경로 (`CCGW_HOME`으로 변경) |
|---|---|
| Windows | `%LOCALAPPDATA%\copilot-gateway` |
| macOS | `~/Library/Application Support/copilot-gateway` |
| Linux/WSL | `${XDG_DATA_HOME:-~/.local/share}/copilot-gateway` |

`.env`(마스터키), `config.yaml`(Claude용), `config-codex.yaml`(Codex용, 자동 생성 — 직접 편집 금지), `logs/`, `codex/`(CODEX_HOME), `copilot-api/`, `run/`(서비스별 로그인 지문, 모델 목록 핫 리로드 기록 `<서비스>.loaded`).
GitHub 로그인 토큰: `~/.config/litellm/github_copilot/` (아래 "Copilot 계정" 참고).

## Copilot 계정

게이트웨이는 GitHub 로그인 하나로 Copilot을 호출한다. 계정은 코드에 고정하지 않는다. 사용자가 로그인하거나 토큰 폴더를 지정해서 정한다.

- **토큰 폴더**: 기본값은 `~/.config/litellm/github_copilot`이다. 다른 폴더를 쓰려면 `GITHUB_COPILOT_TOKEN_DIR`을 환경변수나 `<data>/.env`에 절대 경로로 지정한다. 둘 다 있으면 환경변수가 우선한다. 계정별로 폴더를 나누면 `.env`의 한 줄로 계정을 바꿀 수 있다.
- **로그인**: `ccgw login`은 GitHub device 로그인을 한다. Copilot 사용 권한을 확인한 뒤에만 토큰을 저장하고, 계정 이름을 보여 준다. 이미 로그인돼 있으면 계정만 보여 준다. 다른 계정으로 바꾸려면 `ccgw login --force`를 실행하거나, 다른 토큰 폴더를 지정하고 `ccgw login`을 실행한다.
- **모든 경로가 같은 로그인을 사용**: 모델 목록 갱신, LiteLLM `github_copilot` 경로, copilot-api가 같은 토큰을 쓴다. copilot-api에는 `COPILOT_API_GITHUB_TOKEN` 환경변수로 넘기므로, copilot-api가 예전에 저장한 `github_token` 파일은 쓰지 않는다(파일을 지우지는 않는다). `COPILOT_API_OAUTH_APP`·`COPILOT_API_ENTERPRISE_URL` 모드에서는 copilot-api 자체 로그인을 쓴다.
- **로그인이 바뀌면 재시작**: 각 서비스를 시작할 때 사용한 로그인의 지문을 `<data>/run/`에 기록한다. 지문은 토큰 폴더와 토큰으로 만든 해시이며, 지문으로 토큰 값을 알아낼 수 없다. `ccp`·`ccx`·`ccgw start`는 지문이 다르거나 기록이 없는 실행 중 서비스를 재시작한다. `ccgw login --force`는 실행 중인 서비스를 바로 새 로그인으로 옮긴다.
- **확인**: `ccgw doctor`가 로그인한 GitHub 계정과 Copilot 플랜(sku)을 보여 준다. 토큰 값은 출력·로그·명령 인자에 쓰지 않는다. POSIX에서는 토큰 파일을 600으로 저장하고, 시작할 때 권한이 넓으면 600으로 고친다.
- **Git 자격 증명과 분리**: `GH_TOKEN`·`GITHUB_TOKEN`·gh 키링은 읽지 않는다. 저장소에 push하는 계정과 Copilot 계정이 달라도 된다.

## 모델 1:1 매핑

**Copilot 실제 모델 1개 = 선택 항목 1개 = 실제 호출 대상 1개.**

- `model_picker_enabled=true`인 chat 모델만 공개. `Internal only` 및 `policy.state`가 비활성인 모델 제외. 고정 allowlist 없음 → 새 모델은 자동 반영.
- **Claude Code (:4000)**: Claude Code는 ID에 `claude`가 있는 모델만 받으므로 비-Claude는 `claude-<Copilot ID>`로 공개(화면 이름은 실제 GPT/Gemini 이름), 원본 ID는 숨김 별칭. 전체 컨텍스트 ≥ 1M 모델은 `[1m]` 숨김 별칭.
- **Codex (:4001)**: Copilot 원본 ID 그대로 (`gpt-6.1-sol`, `claude-sonnet-5.5`, `gemini-4-argon` …). GPT(Responses) 모델은 copilot-api의 `/v1/responses`, Claude는 Messages, chat-only는 github_copilot provider. xAI(Grok)는 Responses 경로 + 미지원 툴 타입 제거 훅(아래 제약 참고).
- 같은 버전의 표기 차이만 허용(`claude-haiku-4-5` → 실제 `claude-haiku-4.5`). 다른 모델·구버전→신버전 대체 없음. 미등록·종료된 모델은 오류.
- 한도는 카탈로그 선언값(컨텍스트·입력·출력·비스트리밍 출력)을 그대로 쓰고 추정하지 않음. 누락·형식 오류·충돌 시 갱신을 중단하고 기존 설정 유지(fail-closed). 내용이 같으면 파일을 다시 쓰지 않음.

## WebSearch 동작 방식

Claude Code의 WebSearch는 Anthropic 서버사이드 툴(`web_search_20250305`)이지만, copilot-api의 `messageApiWebSearchModel` 기능이 web_search 단독 `/v1/messages` 요청을 Responses 지원 GPT 모델의 hosted `web_search`로 재라우팅하고 결과를 `server_tool_use` + `web_search_tool_result`로 재구성한다(외부 검색 API 키 불필요).

- 명시적 검색 보조 동작이며 일반 모델 대체가 아님. Haiku 일반 요청은 실제 Haiku로 간다.
- 그래서 **small/fast · haiku 모델은 반드시 copilot-api(:4141) 경유**. LiteLLM `github_copilot` 직결로 바꾸면 WebSearch가 400.
- copilot-api는 처음 실행할 때 기본값을 설정 파일(`config.json`)에 저장한다. 그래서 예전에 설치한 환경에는 종료된 보조 모델(예: `gpt-5-mini`)이 남고, 이 경우 WebSearch가 모두 실패한다.
- 게이트웨이는 copilot-api를 시작하기 전에 `messageApiWebSearchModel`이 카탈로그의 OpenAI Responses 모델인지 확인한다. 아니면 copilot-api 기본값(2.6.15: `gpt-6-luna`)으로 바꾸고, 실행 중인 copilot-api를 재시작한다. 빈 값(비활성)과 `provider/model` 별칭은 유지한다.
- 다른 보조 모델을 쓰려면 `CCGW_WEBSEARCH_MODEL`(환경변수 또는 `<data>/.env`)에 카탈로그의 OpenAI 모델을 지정한다. copilot-api 기본값도 계정에 없으면 경고만 하고 설정을 바꾸지 않는다.

## 알려진 제약

- **web_fetch 서버 툴**: 게이트웨이 전체에서 불가. Claude Code의 WebFetch는 클라이언트 실행이라 실사용 영향 없음.
- **web_search + 다른 툴 혼합 요청**: copilot-api가 web_search를 조용히 제거. Claude Code는 단독으로 보내므로 무관.
- **count_tokens**: 로컬 근사치(tools 미집계). `Anthropic CountTokens API error: 401` 경고는 무해.
- **github_copilot 직결 경로 usage**: input_tokens 과소보고 → 비용 집계 신뢰 불가.
- **grok**: tools 없는 bare 요청은 copilot-api 버그로 400. 에이전트는 항상 tools를 보내므로 무관.
- **grok + Codex**: Copilot의 xAI `/responses`가 Codex의 `namespace`(멀티 에이전트) 툴과 hosted `web_search` 툴을 400/422로 거부. Codex 설정은 xAI 모델에 한해 이 두 툴만 요청에서 제거(`copilot_gateway.hooks`, 카탈로그 `unsupported_tool_types`). 셸·파일 편집 등 나머지 툴은 정상, Grok에서는 Codex 웹검색·서브에이전트만 불가.
- **Codex→Messages/Chat 변환 경로의 namespace 툴**: LiteLLM 1.95.0은 Responses의 `namespace`를 변환할 수 없어 삭제한다. Claude Sonnet 5에서 Codex MCP·서브에이전트 실패를 실제 재현했다. MCP의 네임스페이스 툴도 해당하며, 다른 Chat 변환 모델도 이 제약을 공유한다. Claude Code의 MCP·Agent 툴과는 다른 경로다.
- **Codex 비표준 모델 메타데이터**: Claude Sonnet 5에서 `Model metadata ... not found`와 fallback 경고를 관찰했다. `/v1/models`에 게시한 한도가 Codex 내부 컨텍스트·압축 기준에 자동 적용된다는 뜻이 아니며, 임의 모델의 최대 컨텍스트 사용을 보장하지 않는다.
- **Codex 모델 전환**: Gemini에서 사용한 도구 호출 기록을 GPT로 이어갈 때 선택적 항목 ID만 제거한다. 원래 `call_id`와 도구 결과 연결 및 대화 기록은 유지한다.
- **인증 오류 코드**: DB 없는 LiteLLM 1.95.0은 키 누락 500, 잘못된 키 400. 요청은 거부됨.
- **Codex 기능 범위**: Codex의 ChatGPT 전용 기능(클라우드 태스크, 이미지 생성 등)은 사용 불가. 로컬 에이전트·툴콜·추론은 동작.
- **copilot-api WebSocket 전송 비활성**: Copilot `ws:/responses`는 gpt-5-mini 스트리밍에서 `internal_error`로 실패(HTTP SSE는 정상, 2026-10 관찰). `ccgw start`가 copilot-api 설정에서 관리하는 키는 `useResponsesApiWebSocket`(`false` 고정)과 `messageApiWebSearchModel`(위 WebSearch 참고) 두 개뿐이다. 업스트림 기본값 표현이 바뀌면 시작을 거부한다.
- **Codex Windows 샌드박스**: Codex의 Windows 네이티브 샌드박스를 설정하지 않으면(VS Code의 "Finish Windows setup" 등, OS 설정 변경) `-s workspace-write`도 쓰기·명령 실행이 거부된다. 게이트웨이와 무관한 Codex 동작이며, 설정을 마치거나 신뢰하는 폴더에서 `-s danger-full-access`를 쓴다. WSL/Linux/macOS는 해당 없음.
- **Claude Fable 계열**: Copilot Business·Enterprise에서는 Fable 정책이 기본으로 꺼져 있어 관리자가 켜기 전까지 카탈로그에 나오지 않는다. 켜지면 다음 카탈로그 갱신 때 `fable` 슬롯과 모델 목록에 자동 반영된다.
- **winget Codex 0.166의 Code Mode**: 이 패키지에는 `codex-code-mode-host.exe`가 없어 "Code Mode is unavailable … host executable was not found"가 나고 Codex가 툴을 쓰지 못한다. 0.167.1 이상으로 올린다. 실행 중인 Codex(Orca 세션 포함)가 실행 파일을 잠그면 `winget upgrade`가 실패하므로 먼저 종료한다.
- **Windows 첫 시작이 느림**: 새로 설치한 환경에서는 Defender가 파일을 검사하므로 LiteLLM 인스턴스 하나가 시작하는 데 몇 분이 걸릴 수 있다. 2026-11 측정에서 첫 실행은 3분을 넘었고, 다음 실행은 인스턴스당 약 80초였다. 시작 대기 시간은 5분이다.
- **copilot-api 첫 시작의 models.dev 조회**: copilot-api 2.6.15는 캐시가 없으면 시작할 때 `https://models.dev/api.json`을 15초 안에 받아야 하고, 실패하면 종료한다. 첫 시작이 이 오류로 실패하면 다시 실행한다. 한 번 받은 뒤에는 캐시로 시작한다.
- **Claude Code `[claude-code:unrecognized_model]` 경고**: WebSearch 보조 모델(`gpt-6-luna` 등 Claude 외 이름)에 대해 출력되는 Claude Code 측 정보성 경고. 요청은 정상 처리된다.
- **ToS**: 에디터 외부의 Copilot API 사용은 비공식 영역. 개인·로컬·수동 규모로만 사용 권장.

## 검증 현황

| 항목 | 상태 |
|---|---|
| 기동/정지/재시작 (3 서비스) — Windows 네이티브 · WSL Ubuntu | ✅ |
| `ccx exec` 파일 생성+셸 실행 툴 루프, 공개 모델 **24/24** (Claude · GPT · Gemini · Grok · MAI) — WSL(Codex CLI 0.160) · Windows(VS Code 번들 codex.exe · winget Codex CLI 0.160) | ✅ (2026-10) |
| `ccp -p` Write 툴 루프, 공개 모델 **24/24** — WSL · Windows | ✅ (2026-10) |
| `ccp` WebSearch (실검색 결과) — WSL · Windows | ✅ (2026-10) |
| 2026-11-03 카탈로그 재검토: 공개 19개(신규 `gpt-6.1-terra`, `mai-code-2`) — Claude·Codex 설정 생성, WSL 격리 기동, 세 서비스 `/v1/models` 노출 | ✅ |
| 신규 모델 `gpt-6.1-terra`·`mai-code-2`: `ccp -p` Write 툴 루프, `ccx exec` 파일 생성+셸 실행 — WSL(Claude Code 2.1.284 · Codex 0.160.0) | ✅ (2026-11) |
| 카탈로그 기본값: `ccp` 메인 `claude-sonnet-5.5` Write 루프, haiku 슬롯 `claude-haiku-5.5` 응답, `ccx` 기본 `gpt-6.1-sol` 파일+셸 — WSL | ✅ (2026-11) |
| 종료된 WebSearch 보조 모델 자동 교정(`gpt-5-mini` → `gpt-6-luna`)과 실행 중 copilot-api 재시작, 교정 후 실검색(JSON·스트림, copilot-api 사용 기록에서 `gpt-6-luna` 확인) — WSL | ✅ (2026-11) |
| 2026-11-18 카탈로그 재검토: 공개 24개(11월 공지 모델 `gpt-6.2-astra`·`gpt-6.2-sol`·`gemini-4-carbon`·`mai-code-2-flash` 포함), 실행 중 서비스에 재시작 없이 반영, `ccx` 기본값 `gpt-6.2-sol`로 자동 변경, `CCGW_EXCLUDE_MODELS` 3개 제외 유지 — Windows. Claude Fable 5·5.1·5.2는 조직 정책이 꺼져 있어 카탈로그에 없음(`fable` 슬롯 `-`) | ✅ (추론 요청 없음) |
| 로그인 통일: copilot-api가 예전에 저장한 잘못된 토큰 파일을 무시하고 게이트웨이 로그인으로 기동(모델 목록 수신), 같은 로그인은 재사용, `.env`로 토큰 폴더를 바꾸면 3개 서비스 재시작, 토큰 권한 644 → 600 교정, `ccgw login`·`doctor`의 계정 표시 — WSL 격리 기동 | ✅ (2026-11, 추론 요청 없음) |
| macOS: 실제 Mac에서 게이트웨이 서비스와 Orca 연동 확인, Claude·Codex CLI가 로컬 모의 업스트림의 스트리밍 응답 수신 | ✅ (2026-11, 실제 Copilot 추론 미검증) |
| 실사용 설치(2026-11-04): WSL — 기존 `ccp` alias가 shim을 거쳐 새 패키지 실행, 기존 copilot-api 설정의 WebSearch 모델 교정. Windows — 조직 PyPI·npm 미러로 설치, `ccgw login` device 로그인 승인과 계정 표시. 두 환경 모두 `ccp` 응답·WebSearch 실검색·`ccx` 응답 | ✅ |
| `ccx code` VS Code 확장 대화 — Windows | ✅ |
| Claude Code: 스트리밍 · thinking · 비전 · 캐싱 (bash 버전, 2026-08) | ✅ 동일 라우팅 유지 |
| web_fetch 서버 툴 | ❌ (위 제약) |

Windows의 `ccx exec` 루프는 Codex Windows 샌드박스 설정 없이 격리된 임시 폴더에서 `-s danger-full-access`로 실행했다(`workspace-write`는 아래 제약 참고).
`(2026-10)` 행은 당시 공개 카탈로그(24개) 기준이다. 2026-11-03 카탈로그(19개)에서 실제 추론으로 다시 확인한 모델은 `(2026-11)` 행에 적은 모델뿐이며, Windows에서는 이번 변경의 유료 검증을 하지 않았다.

### 고급 기능 검증 범위 (2026-10-04)

아래는 **전체 24개 모델의 기능 보장표가 아니다**. 대표 경로만 검증했다:
Claude Code = Claude Sonnet 5 / GPT-5.5, Codex = GPT-5.5 / Claude Sonnet 5.
Windows Codex는 샌드박스 미설정으로 `danger-full-access`, WSL Codex는 `workspace-write`.
클라이언트는 Codex 0.160.0, Claude Code Windows 2.1.283 / WSL 2.1.284.

| 기능 | Claude Code (두 대표 모델) | Codex GPT-5.5 | Codex Claude Sonnet 5 |
|---|---|---|---|
| 세션 재개 후 임의 문자열 기억 | Windows/WSL 성공 | Windows/WSL 성공 | Windows/WSL 성공 |
| 수동 압축 | Windows/WSL compact_boundary 확인 | Windows/WSL 압축 후 문자열 기억 성공 | Windows/WSL 압축 후 문자열 기억 성공 |
| JSON 스키마 출력 | Windows/WSL 성공 | Windows/WSL 성공 | P7 적용 후 Windows/WSL 성공 |
| 이미지 입력 (색상 순서 식별) | Windows/WSL 성공 | Windows/WSL 성공 | Windows/WSL 성공 |
| 단일 서브에이전트 (실제 툴 호출 확인) | Windows/WSL 성공 | Windows/WSL 성공 | 실패: namespace 삭제 |
| 로컬 stdio MCP (서버 호출·임의 반환값 확인) | Windows/WSL 성공 사례 있음 | Windows 성공, WSL은 툴 발견/승인 정책 실패로 성공 미확인 | Windows/WSL 실패: namespace 삭제 |
| 프로젝트 지침 로딩 | Windows/WSL CLAUDE.md 성공 | Windows/WSL AGENTS.md 성공 | 별도 검증 안 함 |
| Codex hosted 웹검색 (실제 검색 이벤트·출처 URL) | 해당 없음: 기존 Claude Code WebSearch 검증과 별개 | Windows/WSL 성공 | 별도 검증 안 함 |
| 한 응답의 flat function 툴 2개 | 별도 검증 안 함 | Windows/WSL 성공 | Windows/WSL 성공 |

MCP는 모델의 툴 발견/선택 단계에서 실패 후 재시도 성공한 사례도 있어, 모든 서버·스키마의 안정성을 보장하지 않는다.
WSL Codex MCP에서는 `approval policy is never`에 따른 실행 거부도 관찰했다. 이는 프록시 요청 실패와 구분해야 한다.
JSON 결과가 스키마에 맞는다는 검증은 업스트림 constrained decoding의 모든 제약을 보장한다는 뜻이 아니다.
수동 압축은 짧은 세션이며, 컨텍스트 한도까지 채운 자동 압축·반복 압축·장시간 세션은 미검증이다.
Responses `reasoning.effort=low` 스트림은 두 대표 모델·두 OS에서 `response.completed`까지 성공했다.
GPT-5.5는 reasoning 토큰을 보고했으나 Claude 경로는 0이었으므로, 요청 수락을 effort 의미의 동일성으로 해석하면 안 된다.
추론 effort의 의미·캐싱 TTL·실제 최대 입력·병렬 MCP·취소·429 복구·VS Code 전체 기능도 별도 검증이 필요하다.
현재 `ccp`는 권한 확인을 항상 건너뛰며, `ccx`의 별도 CODEX_HOME에는 평소 MCP/설정이 자동 복사되지 않는다.

## 개발 / 테스트

```bash
uv venv --python 3.13 .venv && uv pip install --python .venv -e .
LITELLM_LOCAL_MODEL_COST_MAP=True .venv/bin/python -m unittest discover -s tests -v
# Windows: $env:LITELLM_LOCAL_MODEL_COST_MAP="True"; .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- 테스트는 오프라인이며 유료 추론·실제 토큰·실제 서비스를 쓰지 않는다. CI는 ubuntu/windows/macOS 매트릭스.
- 운영 중인 게이트웨이와 충돌 없이 개발하려면 별도 데이터 디렉터리·포트를 쓴다:
  `CCGW_HOME=/tmp/ccgw-dev CCGW_PORT=14000 CCGW_CODEX_PORT=14001 CCGW_CAPI_PORT=14141 ccgw start --all`
- 설치된 copilot-api 번들까지 검사하려면 `CCGW_TEST_HOME=<data dir>`.
- 유료 스모크(WebSearch, 스트리밍, 메인 모델)는 필요할 때만: `ccgw env claude`로 키를 얻어 `/v1/messages`에 직접 요청.

## 보안

- 모든 서비스 `127.0.0.1` 바인딩, LiteLLM 마스터키는 랜덤 생성되어 `<data>/.env`(600)에만 저장.
- GitHub 토큰은 명령 인자로 넘기지 않는다. copilot-api에는 자식 프로세스 환경변수로만 전달하고, 토큰 파일은 POSIX에서 600으로 유지한다.
- 클라이언트 환경변수는 `ccp`/`ccx`의 자식 프로세스에만 적용.
