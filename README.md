# jing-stack

> **이 링크로 설치하는 AI는 [OT](skills/jing-ot/SKILL.md)부터 확인하세요.** `install.py`에 명시된 스킬을 한 묶음으로 설치합니다. 첫 설정은 `$jing-ot`, 전체 개발은 `$jing-stack`입니다. 설치 자체가 모델 호출이나 계정 연결을 허용하지는 않습니다.

**기존 코드와 선례를 먼저 보고, 필요한 만큼만 구현합니다.**

저는 AI에 구현을 맡길 때도 먼저 프로젝트에서 비슷한 문제를 어떻게 풀었는지 확인합니다. 기존 방식으로 충분하면 새 의존성을 추가하지 않습니다. 결과를 받을 때는 바뀐 코드와 함께 어떤 동작을 확인했는지 봅니다. 이 과정을 여러 저장소에서 반복하려고 만든 Codex 스킬입니다. 팀의 하네스와 검증 규칙은 그대로 둡니다.

## 하나만 부르거나 이어서 쓰기

```text
$jing-search 목록 밖에서 마우스를 놓아도 항목이 따라오는 문제야. 기존 처리 방식만 찾아 줘.
$jing-stack 앞에서 선택한 방식으로 수정하고 검수해 줘. 다른 목록의 동작은 유지해 줘.
$jing-simplify 방금 변경에 중복 상태가 생겼는지만 봐 줘.
```

`$jing-stack 선례만`과 `$jing-search`는 같은 지침을 읽고 같은 지점에서 멈춥니다. 전체 구현 요청이라면 계획 → 선례 → 구현 → 간소화 → 검수 순으로 이어집니다. UI가 바뀌면 증거를 남기고, 검수에서 문제가 발견되면 해당 작업만 다시 확인합니다. 외부 리뷰와 게시는 요청한 경우에만 진행하며 각각 승인이 필요합니다.

| 호출 | 맡기는 일 |
|---|---|
| [$jing-stack](skills/jing-stack/SKILL.md) | 요청한 범위 안에서 단계 선택과 결과 전달 |
| [$jing-plan](skills/jing-plan/SKILL.md) | 현재와 기대 동작, 제외 범위, 완료 조건 정리 |
| [$jing-search](skills/jing-search/SKILL.md) | 호출부와 테스트에서 선례를 찾아 가져올 것과 뺄 것 결정 |
| [$jing-build](skills/jing-build/SKILL.md) | 직접 구현하거나 허용한 구현자 한 명에게 전달 |
| [$jing-simplify](skills/jing-simplify/SKILL.md) | 중복 상태와 추상화 검토. 요청 시에만 수정 |
| [$jing-verify](skills/jing-verify/SKILL.md) | 실제 동작과 테스트 결과, 로컬 검사와 원격 CI 구분 |
| [$jing-evidence](skills/jing-evidence/SKILL.md) | 화면 캡처, 녹화, HTML 리포트 생성과 재생 검증 |
| [$jing-review](skills/jing-review/SKILL.md) | 로컬 검토 또는 승인한 후보의 독립 리뷰와 통과 기록 확인 |
| [$jing-ship](skills/jing-ship/SKILL.md) | 커밋 계획과 PR 초안 작성, 별도 승인 후 게시 |
| [$jing-learn](skills/jing-learn/SKILL.md) | 작은 예제로 구현 원리와 대안 비교 |
| [$jing-retro](skills/jing-retro/SKILL.md) | 결정이 바뀐 근거와 다시 쓸 교훈 정리 |
| [$jing-setup](skills/jing-setup/SKILL.md) | 특정 도구의 설치·인증·실행 문제 점검 |
| [$jing-ot](skills/jing-ot/SKILL.md) | 첫 환경 진단과 모드 선택, 요청 시 기본값 저장 |

각 스킬은 따로 호출합니다. 설치할 때는 13개를 같은 버전으로 함께 둡니다. `jing-stack`의 검증 도구와 참고 자료, `jing-ot`의 진단 스크립트를 공유하기 때문입니다. 스킬 지침은 Codex가 읽고 수행하며, 단계를 잇기 위해 모델이나 서버를 추가로 띄우지 않습니다.

## 실제 적용 사례 · NOCTILUME

증분형 클릭커 게임 제작 요청을 입력으로 삼아, 계획 → 선례 조사 → 구현 → 간소화 → 검수 → 화면 증거 수집을 실행했습니다. React 게임의 클릭·자동 생산·세 주파수 공명·환생·저장을 구현하고 검수 중 발견한 화면 결함을 수정했습니다.

| 관찰 지표 | 결과 |
|---|---:|
| 제품 결정 추가 질문 | 0회 |
| 선례 근거 링크 / 직접 런타임 의존성 | 6개 / 2개 |
| 게임 엔진 테스트 | 11/11 통과 |
| 실제 브라우저 시나리오 | 6/6 통과 |
| 실제 플레이 녹화 | 3개 |
| 발견한 결함 | 게임 1건·QA 렌더러 1건 |

첫 환생은 실제 경제 엔진을 가속한 정책별 시뮬레이션에서 48.5~64.8분에 도달했습니다. [개발 흐름·선례·실패와 수정 기록·평가 범위](docs/cases/noctilume.md)에 상세 지표와 반복 평가 양식을 정리했습니다. 단일 로컬 사례이며 실제 1시간 플레이와 물리 기기 검증은 미실행으로 기록했습니다.

## 설치

Codex에서 이 저장소의 GitHub 링크와 아래 문장을 함께 전달하세요.

```text
이 저장소의 AGENTS.md와 skills/jing-ot/SKILL.md를 먼저 읽어 줘.
$skill-installer로 install.py의 SKILLS에 적힌 13개 스킬을 같은 버전으로 설치하고
$jing-ot의 로컬 점검부터 진행해 줘. 설정을 저장하기 전에 보여 줘.
```

ZIP으로 받았다면 압축을 풀고 `install.py`가 있는 폴더에서 다음 중 하나를 실행하세요. Python 3.9 이상이 필요합니다. 기존 동명 폴더는 덮어쓰지 않습니다. Codex의 다른 설정이나 모델, 프로젝트의 `AGENTS.md`는 바꾸지 않습니다.

```sh
# macOS / Linux
python3 -I -B install.py
# Windows PowerShell
py -3 -I -B install.py
```

`$CODEX_HOME/skills`(기본 `~/.codex/skills`) 아래에 위 스킬 폴더만 복사합니다. 처음 열 때 목록에 없으면 Codex를 다시 열고 `$jing-ot`를 입력하세요. 기본값 저장은 선택이며 `$CODEX_HOME/jing-stack/preferences.json`에 모드와 선택 도구 이름만 남깁니다. 업데이트할 때는 이 묶음과 이름이 겹치는 기존 폴더(초기 버전은 `jing-ot`와 `jing-stack`)를 스킬 경로 밖에 백업한 뒤 새 버전을 설치하고 `$jing-ot`로 확인하세요. 화면 검증 패키지는 새 폴더에 다시 설치합니다. 제거할 때는 위 목록에 있는 이 묶음의 폴더만 지우고, 필요 없어진 설정과 직접 설치한 전용 도구만 별도로 삭제하세요. 다른 Codex 설정은 그대로 둡니다.

**선례 조사 예시** · 가상의 정렬 기능

| 선례 | 선택 | 검증 |
|---|---|---|
| 기존 목록의 드래그 종료 처리와 테스트 | 같은 목록 안에서 이동하는 동작만 재사용. 범용 정렬 라이브러리는 보류 | 목록 밖에서 버튼을 놓아도 이동 상태가 끝나는지 확인 |

## 무엇을 맡길지 고릅니다

| 기능 | Codex만 | Codex + Claude Code |
|---|---|---|
| 선례·계획·구현·간소화·테스트·학습·회고 | Codex | Codex가 조율, Claude Code는 설계 대안과 선택적 구현 |
| UI 증거와 로컬 검수 | 선택한 브라우저 도구 | 동일 |
| Notion·Slack | 연결한 도구에서 선택적으로 확인 | 동일. 문서가 Claude에 자동 전달되지 않음 |
| 외부 검토·게시 | 로컬 검토 및 PR 초안까지 | 별도 승인을 받은 변경만 독립 Claude Code 검토, 이후 게시 재승인 |

Codex는 ChatGPT 로그인, Claude Code는 지원되는 직접 구독 로그인을 확인합니다. API 키를 대신 사용하지 않습니다. 샘플 호출도 계정 사용량을 소모할 수 있습니다. 두 모델이 동시에 코드를 쓰지 않으며, 리뷰를 통과해도 머지는 사용자가 합니다. 선택한 기능의 도구가 없으면 해당 단계만 중단합니다. 외부 호출 권한이 막히면 해당 명령 한 번에 한해서만 승인을 요청합니다. 전체 권한을 열 필요는 없습니다.

- [OT와 선택 연결](skills/jing-ot/references/checks.md) · 설치, 구독 인증, 실제 응답을 구분합니다. 앱 도구는 현재 세션과 권한에 따라 다릅니다.
- [개발 흐름](skills/jing-stack/SKILL.md) · [모델 분담](skills/jing-stack/runners.md) · [선례 조사](skills/jing-stack/references/prior-art.md)
- [화면 캡처와 리포트](skills/jing-stack/evidence/README.md) · Node 24.11+, Chrome 153+, 테스트에 FFmpeg/ffprobe. 설치한 스킬의 `evidence` 폴더에서 의존성을 준비합니다. Reticle은 선택입니다.
- [리뷰 검증](skills/jing-stack/gate/README.md) · **macOS/Linux 전용**. OpenCodeReview 1.13.12 (`f921d6a0`), Git linked worktree와 Claude Code 구독이 필요합니다. Windows 네이티브는 이 단계까지 지원한다고 가정하지 않습니다. 전체 흐름은 macOS 중심으로 검증합니다.

## 로컬 검증

저장소 루트에서 실행합니다. Python 게이트 테스트는 Pillow가 필요하고 임시 저장소와 테스트 전용 CLI를 사용합니다. 실제 리뷰나 게시는 하지 않습니다.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/jing-stack/gate -v
cd skills/jing-stack/evidence
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

## 출처와 범위

개인용 Devflow에서 선례 조사, 검수 리포트, 리뷰 승인 절차를 Codex용으로 분리했습니다. [Cursor pstack](skills/jing-stack/upstream/pstack/pstack/LICENSE)과 [ECC](skills/jing-stack/upstream/ecc/LICENSE)의 원본 가이드는 MIT 고지와 함께 참고 자료로 보관합니다. 원본 가이드 자체는 실행 스킬로 등록하지 않습니다. [가이드별 활용 범위](skills/jing-stack/references/guides.md)와 [고정 버전·출처](skills/jing-stack/upstreams.json)를 확인하세요. 외부 모델·OCR 실행 파일·브라우저·로그인 정보는 배포본에 포함하지 않습니다. 외부 저작물의 라이선스는 해당 자료에만 적용됩니다.
