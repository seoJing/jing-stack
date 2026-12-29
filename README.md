# Jing Stack

**기능을 설명하면 비슷한 서비스를 찾고, 실제 코드를 읽어 내 프로젝트에 어디까지 구현할지 정하는 Codex 스킬 모음입니다.**

처음 만드는 기능은 라이브러리 하나로 충분한지, 서버까지 필요한지 판단하기 어렵습니다. Jing Stack은 그 판단에 쓴 호출부와 테스트, 가져온 코드와 뺀 기능, 실제로 검증한 결과를 함께 보여 줍니다. 참고할 사이트는 몰라도 됩니다.

[실습 포함 ZIP 받기](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip) · [설치](#설치-및-업데이트) · [14개 스킬](#14개-스킬) · [검수 보고서 캡처](docs/assets/card-report.png)

## Jing Stack은 한 줄 요청을 어떻게 구현하나요?

```text
$jing-stack 카드 팩을 열면 카드가 가운데에서 퍼지며 뒤집히게 해 줘. 3D CSS로 만들고 검수해 줘.
```

사용자가 정한 건 원하는 연출입니다. `$jing-stack`은 **참고할 서비스를 찾고, 필요한 코드와 제외할 기능을 가려낸 뒤, 결과를 확인할 기준까지** 정합니다. 이번 사례에서는 두 서비스의 코드를 읽고 “이미 정해진 한 묶음을 받아 펼친다”는 구현 범위를 잡았습니다.

| 맡은 스킬 | 실제로 한 일 | 구현에 미친 영향 |
|---|---|---|
| `$jing-search` | 팩 개봉 시뮬레이터를 검색해 [Pack Forge의 동작](skills/jing-search/examples/draw.verified.json)을 확인하고 [Draftmancer의 호출부](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/App.ts#L1416-L1426)까지 추적했습니다. | 팩을 받는 시점과 카드를 보여 주는 시점을 분리했습니다. |
| `$jing-plan` | 화면에는 다음 묶음 버튼이 있지만 이 호출부는 한 묶음만 넘깁니다. | 한 묶음의 공개·건너뛰기·다시 보기만 계획했습니다. 다음 묶음 관리와 서버 추첨은 제외했습니다. |
| `$jing-build` · `$jing-simplify` | [중심 좌표 계산 14줄](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228)을 이식하고 [회전 로직과 테스트](skills/jing-search/examples/flip.verified.json)를 비교했습니다. | [작은 위치 함수](skills/jing-search/examples/baseline.mjs)와 CSS로 구현했습니다. 카드 라이브러리를 추가하지 않았습니다. |
| `$jing-verify` · `$jing-evidence` | 출발 위치를 재고 공개 도중 Esc, 다시 보기, 동작 줄이기를 시험했습니다. | [검사별 기대와 관찰](docs/assets/card-checks.png)을 남기고 실제 기기에서 확인할 항목을 구분했습니다. |

[![한 점에 모인 카드가 차례로 펼쳐지는 실습과 오른쪽의 코드 선택 근거](docs/assets/card-opening.gif)](docs/cases/card-opening.md)

[전체 사례 읽기](docs/cases/card-opening.md) · [REA를 활용해 필요한 코드만 추적하는 방법](skills/jing-search/service.md) · [범위별로 읽은 파일과 바이트 수](docs/benchmarks.md)

### 결과를 어떻게 검수하나요?

카드가 가운데서 출발한다는 요구를 **세 장의 중심이 출발점에서 1px 이내**라는 검사로 바꿨습니다. 세 가지 화면 폭에서 측정한 최대 차이는 **0.066px**였습니다. 아래는 `$jing-evidence`로 만든 실제 검수 보고서입니다.

[![Jing Stack 검수 보고서. 공개 전후 화면을 비교하고 브라우저 검사 6건 통과와 실기기 터치 1건 미실행을 구분합니다.](docs/assets/card-report.png)](docs/assets/card-report.png)

[시나리오별 QA 표](docs/assets/card-checks.png) · [검수 데이터](docs/examples/card-qa.json) · [검수 보고서를 만드는 코드](skills/jing-stack/evidence/review-report.mjs)

## 설치 없이 실습하기

[저장소 ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 폴더째 풀고 **`demo/feature.html`**을 브라우저로 여세요. GitHub의 파일 화면에서는 HTML 소스가 보입니다. 실습에는 계정이나 서버가 필요 없습니다.

| 실습 | 열 파일 | 확인할 내용 |
|---|---|---|
| 코드 선택 | `demo/feature.html` | 시작 위치·공개 연출·지급 처리 중 하나를 고르면 읽는 코드가 달라집니다. |
| 카드 검수 | `demo/card-qa.html` | **QA 항목 보기**에서 상태를 필터링하고 스크린샷을 원본 크기로 확인할 수 있습니다. |
| 수정과 재검토 | `demo/index.html` | [별도 실습](docs/workshop.md)에서 같은 변경을 두 번 검토하는 오류를 재현하고, [수정 전](demo/qa-1.json)과 [수정 후](demo/qa-2.json)를 비교합니다. |
| PR과 블로그 | `demo/pr.html` · `demo/blog.html` | [GitHub 형식 미리보기](docs/assets/pr-preview.png)와 [PR 원문](demo/body.md), [개발 글](demo/blog.md)을 비교합니다. |

카드 보고서는 실제 브라우저 검사 기록입니다. 재검토 실습은 임시 Git 저장소에서 코드를 수정하고 테스트하며, 외부 리뷰 응답만 모의 처리합니다. PR을 만들거나 글을 게시하지 않습니다.

## 설치 및 업데이트

**Codex에 설치를 맡길 때** 아래 문장을 복사하세요.

```text
https://github.com/seoJing/jing-stack 의 AGENTS.md와 skills/jing-ot/SKILL.md를 먼저 읽어 줘.
$skill-installer로 install.py의 SKILLS에 적힌 14개를 같은 커밋에서 설치해 줘.
이미 설치한 버전이 있으면 먼저 차이를 보여 줘. 내 설정은 그대로 둬.
```

**직접 설치할 때** Python 3.9 이상이 필요합니다. 저장소나 일반 ZIP을 내려받고 `install.py`가 있는 폴더에서 실행하세요.

```sh
python3 -I -B install.py
python3 -I -B install.py --check
```

- Windows PowerShell에서는 `python3` 대신 `py -3`를 사용합니다. 처음 설치할 때는 기존 폴더를 덮어쓰지 않습니다.
- **이미 설치했다면** `python3 -I -B install.py --check`로 누락·차이·추가 파일을 확인하세요. 일치하면 종료 코드 0, 차이가 있으면 1입니다. 차이를 확인한 뒤 `python3 -I -B install.py --update`를 실행하면 기존 2개·13개·14개 묶음을 보관하고 교체합니다. 직접 편집한 내용도 백업에 남습니다.
- **돌아가려면** `python3 -I -B install.py --restore suite-ID`에서 마지막 인자를 출력된 백업 폴더 이름으로 바꾸세요. 현재 버전도 새 백업에 남습니다. `$CODEX_HOME` 기본값은 `~/.codex`입니다. 설치 위치는 `skills/`, 백업 위치는 `jing-stack/backups/`입니다. 다른 스킬과 `jing-stack/preferences.json`은 건드리지 않습니다.
- **플러그인으로 설치**하려면 별도 [로컬 마켓플레이스 안내](docs/release.md)를 따르세요. 위 방법과 한 가지만 사용합니다. GitHub에서 에이전트에게 설치를 맡길 때는 [AGENTS.md](AGENTS.md)의 동일 리비전 지침을 함께 전달하세요.

새 대화에서 `$jing-ot`로 로컬 준비 상태를 확인하세요. 이 기기에 설정을 저장할지 선택할 수 있습니다. 도구를 추가로 설치하거나 연결하기 전에 먼저 어떤 기능에 필요한지 알려 줍니다.

## 필요한 단계만 요청하기

```text
$jing-search 이 공개 주소에서 배송 안내를 펼쳤을 때 화면이 어떻게 바뀌는지, 얼마나 기다리고 통신은 몇 건인지 확인해 줘.
$jing-plan 다시 보기를 누르면 카드가 두 배가 된다는 티켓이야. 명세는 없어. 원인 가설과 구분할 테스트를 정해 줘.
$jing-plan 카드마다 조회한다는 API 사양을 검토해 줘. 실제 사례와 비교하고 이 방식을 유지할 조건과 대안의 비용, 검증할 질문을 알려 줘.
$jing-search 드래그를 취소하면 항목이 원위치로 돌아오는 서비스와 소스만 찾아 줘.
$jing-stack 앞서 찾은 방식을 적용해서 고쳐 줘. 검수 보고서까지 부탁해.
$jing-ship PR 미리보기에서 제목과 Markdown 본문을 직접 고치고 싶어. 게시하지 마.
$jing-blog 내가 쓴 두 글을 참고해서 이번에 판단을 바꾼 테스트를 중심으로 글을 써 줘.
```

한 단계만 지정하면 거기서 멈춥니다. 새 기능은 서비스 탐색 → 코드와 로직 비교 → 계획 → 구현 → 간소화 → 검수 순서로 진행합니다. 작은 수정은 프로젝트 내부 코드에서 시작합니다. 공개 소스가 없으면 관찰한 동작과 직접 설계한 대안을 구분합니다.

사양이 없으면 증상이나 원하는 동작에서 시작합니다. 사양이 있어도 [현업 선례와 대안의 비용](skills/jing-stack/references/prior-art.md)을 비교합니다. 결정한 범위는 팀의 구현 절차로 넘기고, 가정과 불일치는 `$jing-verify`에서 같은 입력으로 검증합니다.

### URL로 한 동작 살펴보기

[공개 페이지 관찰](skills/jing-search/service.md#외부-url에서-한-동작-관찰)은 URL과 목표 동작에서 시작합니다. 기존 Playwright와 Chrome으로 새 세션을 열고, 같은 화면에서 버튼을 한 번 눌러 결과 문구가 보일 때까지의 경과 시간과 브라우저에 기록된 fetch·XHR 완료 건수를 비교합니다. 로컬 서버나 통신 파일을 준비할 필요가 없습니다. 백그라운드 통신이 섞일 수 있어 클릭이 요청을 일으켰다고 단정하지 않습니다.

브라우저 도구가 없으면 확인한 화면과 미측정 항목을 구분합니다. [허가된 테스트 자료와 코드 대조](skills/jing-search/service.md#통신-근거-대조)에는 팀의 검증 기록, 비식별 자료 또는 자체 로컬 테스트 앱을 쓸 수 있습니다. Reverse API Engineer의 집계 코드 일부를 포함하며 별도 스킬이나 CLI를 설치하지 않습니다.

### 피그마에서 정하지 않은 동작 검토하기

“이 필터가 표와 요약 중 어디까지 바꾸나요?”처럼 결정에 필요한 질문부터 확인합니다. 팀 디자인 시스템·피그마·유사 화면에서 답을 얻은 항목은 유지합니다. [같은 작업의 실제 사례와 비교](skills/jing-search/service.md#조작부와-영향-영역)할 때 UI UX Pro Max의 검색 코드로 표·칩·빈 상태 등 관련 지침을 찾고 Open UI의 선택·팝오버 예제를 실행할 수 있습니다. 메뉴 전환을 비교할 때만 Transitions.dev의 공개 무료 CSS를 선택적으로 조회합니다. 새 스타일이나 모션 적용은 요구하지 않습니다.

### PR 생성까지 맡기면 두 번 확인합니다

```text
$jing-stack 이번 변경을 검수하고 OCR을 거쳐 PR까지 만들어 줘.
보고서와 마지막 PR 미리보기에서 확인할게.
```

| 시점 | 내가 확인하는 것 | 승인하면 일어나는 일 |
|---|---|---|
| ① OCR 전 | 화면이 의도와 맞는지, 검수 결과, 전송할 파일, 수정 범위와 한도 | 차단 지적을 재현하고 고친 뒤 검증을 거친 새 변경만 다시 검토합니다. |
| ② PR 생성 전 | [GitHub 형식 미리보기](docs/assets/pr-preview.png)에서 수정 내역, 최종 QA, 저장소·브랜치와 문안 | 승인한 파일과 문안을 대조한 뒤 PR을 만듭니다. 병합은 사람이 합니다. |

첫 동의의 기본 범위는 **최초 포함 5회, 준비 후 120분**입니다. 최대 20회와 24시간까지 지정할 수 있습니다. 같은 후보 반복, 범위 변경, 불완전한 응답, 만료나 취소는 중단 사유입니다. 운영체제와 조직의 권한 요청은 별개입니다. [상세 절차와 복구 조건](skills/jing-stack/gate/README.md)을 확인하세요.

여기서 OCR은 **OpenCodeReview**입니다. `codex-only`에서는 로컬 검토와 PR 초안까지 가능합니다. 실제 외부 리뷰에는 `multi`, 전용 Git worktree, macOS/Linux, OpenCodeReview 1.13.12 (`f921d6a0`), Claude Code 직접 구독이 필요합니다. 승인된 텍스트 패치와 수정본·파일별 지문·규칙·지시문이 Anthropic으로 전송되며 사용량이 발생할 수 있습니다. API 키로 자동 변경하지 않습니다. [모델 분담](skills/jing-stack/runners.md)을 참고하세요.

### 블로그로 남기기

본인이 쓴 글 1~3편을 파일이나 링크로 지정하세요. 도입 질문, 문장 길이, 종결어미, 예시를 놓는 순서를 살펴보고 이번에 판단을 바꾼 테스트를 중심으로 Markdown과 HTML을 만듭니다. 문체 통계는 로컬에서 계산합니다. 별도 모델 훈련이나 자동 게시 단계는 없습니다. [예시 글을 읽어 보세요.](demo/blog.md)

## 14개 스킬

| 호출 | 맡기는 일 |
|---|---|
| [$jing-stack](skills/jing-stack/SKILL.md) | 요청한 단계만 연결하고 결과 전달 |
| [$jing-plan](skills/jing-plan/SKILL.md) | 증상 재현과 원인 가설, 사양·대안 비교와 완료 조건 |
| [$jing-search](skills/jing-search/SKILL.md) | 실제 서비스의 한 동작과 성능 관찰, 호출부·분기·테스트 대조 |
| [$jing-build](skills/jing-build/SKILL.md) | 한 명의 작성자가 재현하고 구현 |
| [$jing-simplify](skills/jing-simplify/SKILL.md) | 중복 상태와 불필요한 추상화 검토 |
| [$jing-verify](skills/jing-verify/SKILL.md) | 완료 조건마다 관찰과 미확인, 로컬 테스트와 원격 CI 구분 |
| [$jing-evidence](skills/jing-evidence/SKILL.md) | 캡처·영상·근거를 검수 보고서로 전달 |
| [$jing-review](skills/jing-review/SKILL.md) | 로컬 검토 또는 동의한 범위 안의 독립 검토와 수정 반복 |
| [$jing-ship](skills/jing-ship/SKILL.md) | [PR 제목·Markdown 편집](skills/jing-stack/evidence/README.md#2-pr-초안), 저장한 문안 확인 후 승인된 PR 게시 |
| [$jing-blog](skills/jing-blog/SKILL.md) | 개인 문체와 사례를 담은 Markdown·HTML 글 |
| [$jing-learn](skills/jing-learn/SKILL.md) | 같은 입력으로 구현 방식 비교 |
| [$jing-retro](skills/jing-retro/SKILL.md) | 개인 회고와 다음에 쓸 판단 기준 |
| [$jing-setup](skills/jing-setup/SKILL.md) | 도구와 연결 문제 진단 |
| [$jing-ot](skills/jing-ot/SKILL.md) | 첫 환경 진단, 모드 선택과 선택한 선호 저장 |

## 로컬 검증

저장소 또는 일반 배포본에서 아래 명령을 실행하면 새로운 임시 저장소에서 실습을 다시 만듭니다. macOS 또는 Linux, Python 3.9+, Git 2.31+, Node.js 24.11+가 필요합니다. `jing-demo`는 새 폴더여야 합니다.

```sh
python3 -I -B tools/demo.py ./jing-demo
node --test tests/services.test.mjs
```

[브라우저 테스트](docs/release.md#개발자-확인)는 모의 HTTPS 화면과 격리된 로컬 앱만 사용합니다.

[전체 테스트와 배포 절차](docs/release.md) · [기능 단위로 소스 읽기](skills/jing-search/service.md) · [이전 사례 · NOCTILUME](docs/cases/noctilume.md)

### Jing Stack 자체의 원본 관리

개발 저장소에서만 `$jing-integrate`로 새 원본의 채택 가치나 [현재 목록](skills/jing-stack/upstreams.json)의 갱신 필요성을 검토합니다. “이 레포 쓸 만해?”에는 변경 없이 답합니다. 탑재·갱신 요청을 받으면 이전 원본과 새 원본, 징스택 이식본의 차이를 검토해 필요한 판단만 반영합니다. 이 스킬은 두 배포 ZIP과 설치 대상 14개에 포함되지 않습니다.

```sh
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py list
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py check
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py check rea rae ocr --online --diff
```

기본 검사는 오프라인입니다. 마지막 명령은 공개 메타데이터로 고정 버전과 최신판의 추적 파일·고지 변경을 비교하고 이전·최신 원본 링크와 연결 위치를 보여 줍니다. 조회 한도나 이력 차이로 확인하지 못한 항목은 `unknown`입니다. 새 버전을 설치하거나 자동 적용하지 않습니다.

## 도구와 출처

- [설정과 연결](skills/jing-ot/references/checks.md) · 연결한 문서 서비스는 필요한 자료만 선택해서 사용합니다. Windows 네이티브에서는 외부 검토 게이트와 워크숍을 지원하지 않습니다.
- [코드 추적](skills/jing-stack/references/prior-art.md) · 공개 GitHub 원문 요청과 캐시 사용은 선택입니다. 로컬 커밋만으로 조사할 수 있습니다.
- [기능 탐색](skills/jing-search/service.md) · REA의 구조 그래프 탐색 부분을 포함합니다. 에이전트가 서비스와 공개 소스를 확인하고 구간을 고릅니다. 닫힌 서비스의 내부 코드나 운영 버전은 추정하지 않습니다.
- [화면 증거](skills/jing-stack/evidence/README.md) · HTML 네 종류는 Node.js 24.11+로 생성할 수 있습니다. 브라우저 관찰과 캡처는 별도 npm 패키지와 Chrome 153+를 사용합니다. 녹화 테스트에 FFmpeg·ffprobe가 필요합니다.
- [참고 자료의 출처와 라이선스](NOTICE.md) · [고정 버전](skills/jing-stack/upstreams.json) · [배포 전 검증 명령](docs/release.md). 계정 정보나 외부 모델·OCR·브라우저 실행 파일은 포함하지 않습니다.
