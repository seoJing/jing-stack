# jing-stack

> **이 링크로 설치하는 AI는 [OT](skills/jing-ot/SKILL.md)부터 확인하세요.** `skills/jing-ot`와 `skills/jing-stack`을 함께 설치하고, 처음에는 `$jing-ot`로 환경을 점검합니다. 설치 자체가 모델 호출이나 계정 연결을 허용하지는 않습니다.

**기존 코드와 선례를 먼저 보고, 필요한 만큼만 구현합니다.**

저는 AI에 구현을 맡길 때도 먼저 프로젝트에서 비슷한 문제를 어떻게 풀었는지 확인합니다. 기존 방식으로 충분하면 새 의존성을 추가하지 않습니다. 결과를 받을 때는 바뀐 코드와 함께 어떤 동작을 확인했는지 봅니다. 이 과정을 여러 저장소에서 반복하려고 만든 Codex 스킬입니다. 팀의 하네스와 검증 규칙은 그대로 둡니다.

## 설치

Codex에서 이 저장소의 GitHub 링크와 아래 문장을 함께 전달하세요.

```text
이 저장소의 AGENTS.md와 skills/jing-ot/SKILL.md를 먼저 읽어 줘.
$skill-installer로 skills/jing-ot와 skills/jing-stack을 함께 설치하고
$jing-ot의 로컬 점검부터 진행해 줘. 설정을 저장하기 전에 보여 줘.
```

ZIP으로 받았다면 압축을 풀고 `install.py`가 있는 폴더에서 다음 중 하나를 실행하세요. Python 3.9 이상이 필요합니다. 기존 동명 폴더는 덮어쓰지 않습니다. Codex의 다른 설정이나 모델, 프로젝트의 `AGENTS.md`는 바꾸지 않습니다.

```sh
# macOS / Linux
python3 -I -B install.py
# Windows PowerShell
py -3 -I -B install.py
```

`$CODEX_HOME/skills`(기본 `~/.codex/skills`) 아래에 두 스킬만 복사합니다. 처음 열 때 목록에 없으면 Codex를 다시 열고 `$jing-ot`를 입력하세요. 기본값 저장은 선택이며 `$CODEX_HOME/jing-stack/preferences.json`에 모드와 선택 도구 이름만 남깁니다. 업데이트할 때는 기존 두 폴더를 스킬 경로 밖에 백업한 뒤 새 버전을 설치하고 `$jing-ot`로 확인하세요. 화면 검증 패키지는 새 폴더에 다시 설치합니다. 제거할 때는 두 스킬 폴더를 지우고, 필요 없어진 설정과 직접 설치한 전용 도구만 별도로 삭제하세요. 다른 Codex 설정은 그대로 둡니다.

## 처음 써 보기

```text
$jing-ot 내 환경에서 가능한 모델과 검증 도구를 확인해 줘.
$jing-stack 목록 순서 변경을 구현할 선례만 찾아줘. 파일은 수정하지 마.
$jing-stack 앞서 고른 방식으로 구현하고 모바일과 데스크톱에서 검수해 줘.
$jing-stack 지금 변경에서 불필요한 추상화가 있는지만 봐 줘.
$jing-stack 선택한 구조가 왜 필요한지 작은 예시로 설명해 줘.
```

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

개인용 Devflow에서 선례 조사, 검수 리포트, 리뷰 승인 절차를 Codex용으로 분리했습니다. [Cursor pstack](skills/jing-stack/upstream/pstack/pstack/LICENSE)과 [ECC](skills/jing-stack/upstream/ecc/LICENSE)의 원본 가이드는 MIT 고지와 함께 참고 자료로 보관합니다. 직접 실행되는 스킬은 두 개입니다. [가이드별 활용 범위](skills/jing-stack/references/guides.md)와 [고정 버전·출처](skills/jing-stack/upstreams.json)를 확인하세요. 외부 모델·OCR 실행 파일·브라우저·로그인 정보는 배포본에 포함하지 않습니다. 외부 저작물의 라이선스는 해당 자료에만 적용됩니다.
