# Jing Stack

**어디까지 구현해야 할지 막힐 때, 비슷한 서비스가 그 문제를 어떻게 풀었는지 코드로 확인하는 Codex 스킬 모음입니다.**

서비스 이름이나 저장소 주소를 몰라도 됩니다. 원하는 동작을 설명하면 Codex가 실제 서비스를 찾고, 공개된 소스에서 호출부와 구현, 테스트를 따라갑니다. 내 프로젝트와 비교해 쓸 부분과 뺄 부분을 정하고 그 이유를 검수 보고서, PR 초안, 개발 글에 남깁니다.

[실습 포함 ZIP 받기](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip) · [설치](#설치-및-업데이트) · [14개 스킬](#14개-스킬) · [변경 전후 비교 실습](docs/workshop.md)

```text
$jing-stack 카드 팩을 열면 가운데에서 카드가 퍼지며 뒤집히게 해 줘.
비슷한 서비스의 코드를 찾아서 이 연출에 필요한 부분만 골라 줘. 우선 계획까지만.
```

[![한 팩을 열어 다섯 장을 받고, 그중 세 장이 중앙에서 퍼지며 뒤집히는 CSS 실습](docs/assets/card-opening.gif)](docs/cases/card-opening.md)

### 카드를 다시 보면 한 팩을 더 받게 될까요?

[Pack Forge](https://shazeus.github.io/pokemon-pack-simulator/)에서 팩을 열자 다음 장을 넘기기도 전에 획득 수가 0장에서 10장으로 바뀌었습니다. 다음 장을 눌러도 10장이었습니다. [소스](https://github.com/shazeus/pokemon-pack-simulator/blob/f68c9c974428c32229620333da119b4c1578a518/src/App.tsx#L377-L404)를 보니 팩을 만드는 함수와 다음 장을 보여 주는 함수가 따로 있었습니다.

[Draftmancer](https://draftmancer.com/)에서는 [한 묶음을 넘기는 호출부](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/App.ts#L1416-L1426)까지 읽었습니다. 화면에 여러 묶음을 넘기는 기능이 있어도 이 경로에는 한 묶음만 들어옵니다. 그래서 실습에서는 **중앙 좌표를 계산하는 14줄**을 참고해 [위치 함수](skills/jing-search/examples/baseline.mjs)를 만들고, 지급은 한 번만 처리했습니다. 다시 보기를 누르면 카드 세 장만 다시 펼쳐집니다.

[조사부터 구현까지 읽기](docs/cases/card-opening.md) · [기능별로 읽은 코드의 양](docs/benchmarks.md) · [REA에서 가져온 탐색 코드](skills/jing-stack/upstream/rea/feature.mjs)

## 설치 없이 실습하기

[저장소 ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 **폴더째 풀고** 아래 HTML을 브라우저로 여세요. 계정, 서버, 패키지 설치가 필요 없습니다. GitHub의 파일 화면에서는 HTML 소스가 보입니다.

| 열 파일 | 해 볼 일 | GitHub에서 바로 읽기 |
|---|---|---|
| `demo/feature.html` | 공개 중 Esc를 누르고 다시 보세요. 지급 5장과 공개 3장이 유지됩니다. | [카드 사례](docs/cases/card-opening.md) |
| `demo/index.html` | 다섯 단계를 따라가며 같은 변경을 두 번 검토하는 오류를 찾아보세요. | [실습 안내](docs/workshop.md) |
| `demo/qa-1.html` → `demo/qa-2.html` | 수정 후에 어떤 검사가 추가됐는지 비교하세요. | [처음](demo/qa-1.json) · [수정 후](demo/qa-2.json) |
| `demo/pr.html` | 미리보기와 Markdown을 오가며 게시할 내용을 대조하세요. | [화면](docs/assets/pr-preview.png) · [PR 원문](demo/body.md) |
| `demo/blog.html` | 한 줄의 조건이 달라진 이유를 독자 입장에서 읽어 보세요. | [개발 글](demo/blog.md) |

카드 실습과 검토 실습은 서로 다른 예제입니다. 두 번째 예제는 임시 Git 저장소에서 실제 코드를 바꾸고 테스트합니다. 외부 리뷰 응답은 모의 처리하며 GitHub에 PR을 만들지 않습니다.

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
$jing-search 드래그를 취소하면 항목이 원위치로 돌아오는 서비스와 소스만 찾아 줘.
$jing-stack 앞서 찾은 방식을 적용해서 고쳐 줘. 검수 보고서까지 부탁해.
$jing-ship PR 본문을 GitHub 형식의 HTML로 보여 줘. 게시하지 마.
$jing-blog 내가 쓴 두 글을 참고해서 이번에 판단을 바꾼 테스트를 중심으로 글을 써 줘.
```

한 단계만 지정하면 거기서 멈춥니다. 새 기능은 서비스 탐색 → 코드와 로직 비교 → 계획 → 구현 → 간소화 → 검수 순서로 진행합니다. 작은 수정은 프로젝트 내부 코드에서 시작합니다. 공개 소스가 없으면 관찰한 동작과 직접 설계한 대안을 구분합니다.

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
| [$jing-plan](skills/jing-plan/SKILL.md) | 기대 동작, 제외 범위와 완료 조건 |
| [$jing-search](skills/jing-search/SKILL.md) | 기능으로 실제 서비스 탐색, 호출부·분기·테스트 추적과 부분 이식 판단 |
| [$jing-build](skills/jing-build/SKILL.md) | 한 명의 작성자가 재현하고 구현 |
| [$jing-simplify](skills/jing-simplify/SKILL.md) | 중복 상태와 불필요한 추상화 검토 |
| [$jing-verify](skills/jing-verify/SKILL.md) | 완료 조건마다 관찰과 미확인, 로컬 테스트와 원격 CI 구분 |
| [$jing-evidence](skills/jing-evidence/SKILL.md) | 캡처·영상·근거를 검수 보고서로 전달 |
| [$jing-review](skills/jing-review/SKILL.md) | 로컬 검토 또는 동의한 범위 안의 독립 검토와 수정 반복 |
| [$jing-ship](skills/jing-ship/SKILL.md) | GitHub 형식 HTML과 원문 대조, 승인된 PR 게시 |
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

[전체 테스트와 배포 절차](docs/release.md) · [기능 단위로 소스 읽기](skills/jing-search/service.md) · [이전 사례 · NOCTILUME](docs/cases/noctilume.md)

## 도구와 출처

- [설정과 연결](skills/jing-ot/references/checks.md) · 연결한 문서 서비스는 필요한 자료만 선택해서 사용합니다. Windows 네이티브에서는 외부 검토 게이트와 워크숍을 지원하지 않습니다.
- [코드 추적](skills/jing-stack/references/prior-art.md) · 공개 GitHub 원문 요청과 캐시 사용은 선택입니다. 로컬 커밋만으로 조사할 수 있습니다.
- [기능 탐색](skills/jing-search/service.md) · REA의 구조 그래프 탐색 부분을 포함합니다. 에이전트가 서비스와 공개 소스를 확인하고 구간을 고릅니다. 닫힌 서비스의 내부 코드나 운영 버전은 추정하지 않습니다.
- [화면 증거](skills/jing-stack/evidence/README.md) · HTML 네 종류는 Node.js 24.11+로 생성할 수 있습니다. 캡처에만 별도 npm 패키지와 Chrome 153+를 사용합니다. 녹화 테스트에 FFmpeg·ffprobe가 필요합니다.
- [참고 자료의 출처와 라이선스](NOTICE.md) · [고정 버전](skills/jing-stack/upstreams.json) · [배포 전 검증 명령](docs/release.md). 계정 정보나 외부 모델·OCR·브라우저 실행 파일은 포함하지 않습니다.
