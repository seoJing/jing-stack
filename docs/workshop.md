# 브라우저에서 두 가지 판단 연습하기

[GitHub ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 풀고 `demo/`를 여세요. 저장소를 복제했다면 그 안의 `demo/`도 그대로 쓸 수 있습니다. 로그인은 필요 없습니다. 검수 과정을 직접 다시 실행해 보려면 저장소 루트에서 `python3 -I -B tools/demo.py ./jing-demo`를 실행하세요.

## Jing Stack이 구현 범위를 정하고 검수하는 과정

[두 서비스를 읽고 구현 범위를 줄인 사례](cases/card-opening.md)에서 코드와 실제 결과를 먼저 비교할 수 있습니다.

1. `feature.html`을 열고 공개 도중 **건너뛰기**를 누릅니다. 다시 보기와 Esc도 시도하세요. 고정된 다섯 장을 한 번 지급하고 그중 세 장만 펼칩니다. 기기의 동작 줄이기 설정을 사용하면 곧바로 결과가 나타납니다.
2. **시작 위치**를 고르면 진입 훅과 [좌표 계산](../skills/jing-search/examples/baseline.mjs)만 남습니다. **공개 연출**을 고르면 호출자가 넘기는 묶음과 CSS 회전 범위를 추가로 확인합니다. 아래의 **근거와 제외한 범위 보기**를 열면 react-card-flip의 비교 근거도 나옵니다.
3. **지급 처리**에서는 사용자에게 카드가 보이기 전 서버가 어떤 상태를 기록하는지 확인합니다. 원본의 테스트가 검증하는 것은 묶음의 수입니다. 같은 결과를 두 번 표시해도 지급 수가 그대로인지는 [우리 검사](../tests/services.test.mjs)에서 별도로 확인합니다.
4. **관찰과 코드 보기**에는 한 장씩 공개하는 [두 번째 서비스](../skills/jing-search/examples/pack-forge.json)의 관찰 기록이 있습니다. 각 서비스에서 가져온 판단과 실제로 채택한 코드의 차이를 확인하세요.
5. **검수 보고서 보기**에서 `card-qa.html`을 엽니다. [전후 화면](assets/card-report.png)을 누르면 같은 탭에서 촬영한 이미지를 확대할 수 있습니다. **QA 항목 보기**를 누른 뒤 상태를 **미실행**으로 바꾸면 물리 기기에서 따로 확인할 항목만 남습니다. [전체 검사 표](assets/card-checks.png)에서 기대와 관찰을 비교하세요.

기능 탐색을 다시 해 보려면 [서비스 찾기와 추적](../skills/jing-search/service.md)을 따르세요. 공개 소스를 새로 읽지 않아도 `--plan`으로 각 기능에 필요한 파일을 비교할 수 있습니다.

## 재시도 조건을 직접 결정하기

**질문** — 재검토 3회가 허용됐습니다. 첫 번째에 차단 지적을 받았고, 파일을 고치지 않은 채 두 번째 검토를 요청했습니다. 계속해야 할까요?

1. `index.html`을 열어 답을 예측해 보세요. 실습 생성 시 임시 Git worktree와 격리된 테스트용 명령만 사용합니다. 실제 OCR, Claude Code, GitHub와 통신하지 않습니다. `jing-demo`는 새 폴더여야 합니다.
2. `study.html`에서 세 프로젝트의 선택을 비교하세요. 첫 검수에서는 새 후보와 횟수 제한만 확인했습니다. 마지막 입력 `('A', 'A', 1, 3)`에서 첫 구현은 `True`를 반환합니다. 모의 차단 지적을 이 입력으로 재현합니다.
3. `qa-1.html`과 `qa-2.html`을 비교합니다. 수정 뒤에는 같은 입력이 `False`를 반환하며 세 번째 검사가 생깁니다. 두 보고서의 기준 커밋은 같고 후보 지문은 달라야 합니다. 검토 범위는 같아야 합니다.
4. `pr.html`의 **Markdown 편집**에서 제목과 본문을 고쳐 보세요. 넓은 화면에서는 결과가 옆에, 좁은 화면에서는 **미리보기** 탭에 나타납니다. **수정본 다운로드**로 받은 JSON을 대화에 첨부하면 원본 `body.md`를 덮어쓰지 않고 새 초안을 만들 수 있습니다. 실습용 PR은 게시 대조를 통과하지 못합니다. `blog.md`와 `blog.html`은 같은 과정을 독자가 풀어 볼 글로 바꾼 예시입니다. 실습 결과물은 개인 문체를 포함하지 않습니다.

## 같은 문제를 세 프로그램이 다룬 방식

| 읽은 소스 | 관찰한 조건 | 적용과 제외 |
|---|---|---|
| [pre-commit](https://github.com/pre-commit/pre-commit/blob/aa48766b888990e7b118d12cf757109d96e65a7e/pre_commit/commands/run.py#L202-L213) | 종료 코드가 0이어도 전후 diff가 다르면 실패합니다. | [검토 전후 대조](../skills/jing-stack/gate/ocr_gate.py)에 적용합니다. 훅 설치 환경은 가져오지 않습니다. |
| [p-retry](https://github.com/sindresorhus/p-retry/blob/043395ab00c4c902ee5e0305ce2d738a9cc87a3a/index.js#L92-L117) | 재시도가 가능한 실패인지와 남은 기회·시간을 분리합니다. | 지적을 확인하고 고친 후보만 보냅니다. 통신이 끊겼을 때 같은 요청을 예약하지 않습니다. |
| [GitHub CLI](https://github.com/cli/cli/blob/c20a4a2ae9751ca3224189c5247de241c62e9202/pkg/cmd/pr/create/create.go#L553-L576) | 동작 분기 이전에 브랜치 푸시 처리가 올 수 있습니다. | [로컬 렌더러](../skills/jing-stack/evidence/preview.mjs)가 원문을 대조합니다. 승인 전 PR 생성 명령은 호출하지 않습니다. |

[입력](examples/source-study.json)에는 실제 호출부·구현·테스트의 전체 SHA와 예상 문자열, [확인 결과](examples/source-study.verified.json)에는 위치와 지문이 있습니다. 실습은 확인 결과를 그대로 읽습니다. 공개 원문을 다시 읽고 싶을 때만 다음 단계를 진행하세요.

```sh
python3 -I -B -S skills/jing-search/scripts/trace.py docs/examples/source-study.json --github --show --out ./checked.json
diff -u docs/examples/source-study.verified.json ./checked.json
```

`diff` 출력이 없으면 고정한 구간과 판단 자료가 일치합니다. 이 확인만으로 테스트를 실행했거나 선택이 옳다고 결론 내릴 수는 없습니다. 이번 실습의 두 후보는 재현용 예제입니다. 실제 게이트의 **A → B → A** 차단과 검토 중 파일 변경 차단은 [테스트](../skills/jing-stack/gate/test_gate.py)에서 별도로 확인합니다.

## 내 프로젝트에 적용하기

- 먼저 `$jing-search`에 입력과 바라는 결과를 말합니다. “같은 주문을 두 번 눌렀는데 응답만 끊겼어. 실무 구현과 테스트를 읽고 어디까지 방어해야 할까?”와 같이 쓰세요.
- 답에 우리 프로젝트의 호출 경로, 소스의 분기와 테스트 위치, 채택·보류 및 다시 검토할 조건이 담겼는지 봅니다. 주문이 실제로 처리됐는지 확인할 수 없다면 단순한 지연 재시도를 도입할 근거가 부족합니다.
- `$jing-stack 앞의 실패를 먼저 재현하고 선택한 처리만 적용해 줘. 검수까지 부탁해.`라고 요청하세요. 실제로 실패했던 입력과 수정 후 결과를 같은 기준으로 남깁니다.
- `$jing-blog`에 본인이 쓴 글과 대상 독자를 지정하세요. [문체 도구](../skills/jing-blog/SKILL.md)의 문단·문장 통계와 실제 글의 도입·예제·풀이 순서를 함께 씁니다. 이전 글이 없으면 우선 현재 대화의 독자 수준으로 초안을 만듭니다.
