# jing-stack

유사 서비스의 실제 코드와 호출부를 읽고, 내 프로젝트에 필요한 구현 범위와 검증 기준을 정하는 Codex 스킬 모음입니다.

Python 3.9+ / Codex (`$CODEX_HOME`, 기본값 `~/.codex`) / macOS·Linux (Windows는 일부 기능 제외)

- [Quick Start](#quick-start)
- [Demos (설치 없이 확인)](#demos)
- [Skills (15)](#skills)
- [Frontend Harness](#frontend-harness)
- [Workflow](#workflow)
- [OCR & PR Gate](#ocr--pr-gate)
- [Local Verification](#local-verification)
- [Maintainer: Upstream Check](#maintainer-upstream-check)
- [Notice & License](#notice--license)

## Quick Start

저장소를 클론하거나 [ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 내려받은 뒤 `install.py`가 있는 위치에서 실행합니다. (Windows PowerShell은 `python3` 대신 `py -3`)

```bash
python3 -I -B install.py
python3 -I -B install.py --check
```

설치 후 새 대화에서 `$jing-ot`를 호출하면 로컬 환경과 도구 준비 상태를 점검합니다.

### 업데이트 및 롤백

먼저 `--check`로 차이를 확인하세요. 업데이트할 때는 `--update`를, 복원할 때는 `suite-ID`를 실제 백업 폴더 이름으로 바꿔 `--restore`를 실행합니다.

```bash
python3 -I -B install.py --check   # 누락·변경·추가 파일 확인 (일치 0 / 차이 1)
python3 -I -B install.py --update  # 기존 버전을 백업하고 교체
python3 -I -B install.py --restore suite-ID
```

* 기본 설치 경로: `~/.codex/skills/`
* 기본 백업 경로: `~/.codex/jing-stack/backups/`
* 기존 다른 스킬과 `jing-stack/preferences.json`은 변경하지 않습니다.

### Codex에 설치 맡기기

```text
https://github.com/seoJing/jing-stack 의 AGENTS.md와 skills/jing-ot/SKILL.md를 먼저 읽어 줘.
$skill-installer로 install.py의 SKILLS에 적힌 15개를 같은 커밋에서 설치해 줘.
이미 설치한 버전이 있으면 먼저 차이를 보여 줘. 내 설정은 그대로 둬.
```

로컬 마켓플레이스 플러그인으로 설치하는 경우 [마켓플레이스 안내](docs/marketplace.md)를 따르세요. 두 방식 중 하나만 사용합니다.

## Demos

저장소 ZIP을 폴더째 풀고 아래 HTML 파일을 브라우저로 열면 계정이나 서버 없이 바로 확인할 수 있습니다.

| 실습 | 파일 | 내용 |
| --- | --- | --- |
| 코드 선택 | `demo/feature.html` | 시작 위치·공개 연출·지급 처리 선택에 따라 읽는 코드 변화 확인 |
| 카드 검수 | `demo/card-qa.html` | QA 상태 필터링 및 원본 크기 스크린샷 확인 |
| 수정과 재검토 | `demo/index.html` | 중복 검토 오류 재현 및 수정 전·후 비교 (외부 리뷰 응답은 모의 처리) |
| PR·블로그 미리보기 | `demo/pr.html` · `demo/blog.html` | GitHub 형식 PR 원문과 개발 글 비교 |

[PR 미리보기](docs/assets/pr-preview.png) · [PR 원문](demo/body.md) · [개발 글](demo/blog.md)

## Skills

| Skill | 역할 |
| --- | --- |
| [$jing-stack](skills/jing-stack/SKILL.md) | 요청한 단계만 연결하고 최종 결과 전달 |
| [$jing-plan](skills/jing-plan/SKILL.md) | 증상 재현, 원인 가설, 사양·대안 비교, 완료 조건 정의 |
| [$jing-search](skills/jing-search/SKILL.md) | 실제 서비스 동작·성능 관찰, 호출부·분기·테스트 대조 |
| [$jing-harness](skills/jing-harness/SKILL.md) | 기존 하네스 진단, 하네스가 없는 프론트엔드 레포에 팀 컨벤션과 검증 절차 연결 |
| [$jing-build](skills/jing-build/SKILL.md) | 재현 및 구현 |
| [$jing-simplify](skills/jing-simplify/SKILL.md) | 중복 상태와 불필요한 추상화 검토 |
| [$jing-verify](skills/jing-verify/SKILL.md) | 완료 조건별 관찰/미확인, 로컬 테스트와 원격 CI 구분 |
| [$jing-evidence](skills/jing-evidence/SKILL.md) | 캡처·영상·근거를 검수 보고서로 정리 |
| [$jing-review](skills/jing-review/SKILL.md) | 로컬 검토 또는 승인된 범위 내 독립 검토·수정 반복 |
| [$jing-ship](skills/jing-ship/SKILL.md) | PR 제목·본문 미리보기 편집, 승인된 PR 게시 |
| [$jing-blog](skills/jing-blog/SKILL.md) | 본인 글 1~3편의 문체와 사례를 반영한 Markdown·HTML 작성 |
| [$jing-learn](skills/jing-learn/SKILL.md) | 동일 입력으로 구현 방식 비교, 스터디 실습 범위 정리 |
| [$jing-retro](skills/jing-retro/SKILL.md) | 작업 회고와 다음 판단 기준 정리 |
| [$jing-setup](skills/jing-setup/SKILL.md) | 도구 및 연결 문제 진단 |
| [$jing-ot](skills/jing-ot/SKILL.md) | 초기 환경 진단, 모드 선택, 선호 설정 저장 |

## Frontend Harness

팀의 하네스가 있으면 **그 방식을 우선합니다**. 일반 개발 요청에는 하네스를 만들지 않습니다. 아직 없다면 아래처럼 요청하세요.

```text
$jing-harness 이 프론트엔드 레포의 지침과 검증 명령만 진단해 줘.
$jing-harness 하네스가 없으면 docs/conventions.md를 기준으로 만들어 줘.
$jing-stack 하네스가 없으면 기존 구조를 유지하고 공용 기본값으로 구축해 줘.
```

Git과 Node.js 20+만 있으면 됩니다. 생성한 저장소는 Jing Stack 없이도 `AGENTS.md`에서 구현·검증·PR·리뷰·학습 절차로 연결됩니다. 팀 문서는 원본을 참조하고 외부 자료는 공유 가능한 요약만 반영합니다. 별도 문서가 없으면 현행 설정과 코드에 맞춰 공용 기본값을 적용합니다.

[작동 방식과 한계](docs/frontend-harness.md) · [연구 근거와 평가](docs/harness-research.md) · [하네스 단독판과 배포 검증](docs/release.md)

## Workflow

카드 팩을 여는 기능을 예로 들어 보겠습니다.

```text
$jing-stack 카드 팩을 열면 카드가 가운데에서 퍼지며 뒤집히게 해 줘. 3D CSS로 만들고 검수해 줘.
```

| 단계 | 수행 내용 | 결과 |
| --- | --- | --- |
| `$jing-search` | Pack Forge 동작 확인, Draftmancer 호출부 추적 | 팩 수신 시점과 표시 시점 분리 |
| `$jing-plan` | 호출부가 한 묶음만 넘기는 것을 확인 | 공개·건너뛰기·다시 보기만 포함, 다음 묶음·서버 추첨 제외 |
| `$jing-build` · `$jing-simplify` | 중심 좌표 계산 14줄 이식, 회전 로직·테스트 비교 | 카드 라이브러리 추가 없이 함수 + CSS로 구현 |
| `$jing-verify` · `$jing-evidence` | 3개 화면 폭에서 출발 중심 오차 측정, Esc·다시 보기·동작 줄이기 확인 | 허용 기준 1px 이내, 최대 오차 `0.066px` |

[전체 사례](docs/cases/card-opening.md) · [카드 동작](docs/assets/card-opening.gif) · [검수 보고서](docs/assets/card-report.png) · [검수 데이터](docs/examples/card-qa.json)

### 단계별 호출 예시

```text
$jing-search 이 공개 주소에서 배송 안내를 펼쳤을 때 화면 변화, 대기 시간, fetch·XHR 건수를 확인해 줘.
$jing-plan 다시 보기를 누르면 카드가 두 배가 되는 증상이야. 명세는 없어. 원인 가설과 테스트를 정해 줘.
$jing-plan 카드마다 조회하는 API 사양을 검토해 줘. 실제 사례 대비 유지 조건과 대안 비용을 알려 줘.
$jing-ship PR 미리보기에서 제목과 Markdown 본문을 수정할게. 게시는 하지 마.
$jing-blog 내가 쓴 두 글을 참고해서 이번에 판단을 바꾼 테스트 중심으로 글을 써 줘.
```

* 단일 스킬만 지정하면 해당 단계에서 멈춥니다.
* 새 기능은 `탐색 → 코드 비교 → 계획 → 구현 → 간소화 → 검수` 순으로, 작은 수정은 프로젝트 내부 코드에서 시작합니다.
* 공개 페이지 관찰은 Playwright + Chrome 새 세션으로 경과 시간과 fetch·XHR 완료 건수를 측정합니다. (백그라운드 요청 포함 가능)
* UI 동작 비교가 필요할 때만 이식된 UI UX Pro Max 검색 코드, Open UI 예제, Transitions.dev 무료 CSS를 선택적으로 조회합니다.

## OCR & PR Gate

```text
$jing-stack 이번 변경을 검수하고 OCR을 거쳐 PR까지 만들어 줘. 보고서와 마지막 PR 미리보기에서 확인할게.
```

외부 리뷰(OpenCodeReview)와 PR 생성 전에는 두 번의 사용자 확인을 거칩니다.

| 시점 | 확인 항목 | 승인 후 동작 |
| --- | --- | --- |
| 1. OCR 전 | 화면 의도, 검수 결과, 전송 파일, 수정 범위·한도 | 차단 지적을 재현·수정하고 검증된 변경만 재검토 |
| 2. PR 생성 전 | 수정 내역, 최종 QA, 대상 저장소·브랜치, PR 문안 | 승인한 파일·문안 대조 후 PR 생성 (병합은 직접 수행) |

* 기본 한도: 최초 포함 5회, 준비 후 120분 (최대 20회 / 24시간 지정 가능).
* 범위 변경, 동일 후보 반복, 불완전한 응답, 만료·취소 시 즉시 중단합니다.
* `codex-only`: 로컬 검토 및 PR 초안까지 지원.
* `multi`: 전용 Git worktree, macOS/Linux, OpenCodeReview `1.13.12` (`f921d6a0`), Claude Code 직접 구독 필요. 승인 범위의 패치·수정본·파일 지문·규칙·지시문이 Anthropic으로 전송되며 구독 사용량이 발생할 수 있습니다.

[검토·게시 절차](skills/jing-stack/gate/README.md) · [PR 제목과 본문 편집](skills/jing-stack/evidence/README.md#제목과-본문-편집)

<a name="로컬-검증"></a>

## Local Verification

임시 저장소에서 실습 결과와 테스트를 다시 생성합니다. (macOS/Linux, Python 3.9+, Git 2.31+, Node.js 24.11+)

```bash
python3 -I -B tools/demo.py ./jing-demo   # jing-demo는 새 폴더
node --test tests/services.test.mjs
```

* HTML 보고서 4종: Node.js 24.11+
* 브라우저 관찰·캡처: 별도 npm 패키지, Chrome 153+
* 녹화 테스트: FFmpeg, ffprobe

[벤치마크](docs/benchmarks.md) · [전체 테스트와 배포](docs/release.md) · [실습 안내](docs/workshop.md) · [NOCTILUME 사례](docs/cases/noctilume.md)

## Maintainer: Upstream Check

배포·설치 대상 15개에 포함되지 않는 개발 저장소 전용 스킬(`.agents/skills/jing-integrate`)입니다.

```bash
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py list
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py check
python3 -I -B .agents/skills/jing-integrate/scripts/upstreams.py check rea rae ocr --online --diff
```

기본 검사는 오프라인이며, `--online --diff` 옵션은 공개 메타데이터로 고정 버전과 최신판의 차이를 비교만 합니다. 자동 설치나 적용은 하지 않습니다.

## Notice & License

Jing Stack 자체의 공개·상업적 배포 조건은 아직 정해지지 않았습니다.

저장소에 포함하거나 참고한 외부 코드·자료(Reverse API Engineer, UI UX Pro Max, Open UI, REA, Draftmancer, shadcn/ui, Lucide, Tailwind CSS, Marked, Transitions.dev 등)의 저작권 고지 및 라이선스는 [`NOTICE.md`](NOTICE.md)를 확인하세요.
