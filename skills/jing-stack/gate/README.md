# 두 번의 결정으로 PR 준비하기

① 보고서에서 제품 의도와 외부 검토 범위를 확인한다. 그 안에서 Codex가 직접 지적을 확인하고 고쳐 재검토한다. ② 최종 PR 화면과 수정 내역을 보고 게시 여부를 정한다. **사용자가 판단할 제품 결정이 두 번**이다. OS 권한, 조직 규칙, 사용자가 취소하거나 범위를 바꾼 경우의 새 동의는 별개다. 이 도구가 사용자 대신 승인하거나 커밋·푸시·게시하는 일은 없다.

## 준비

- macOS/Linux, Python 3.9+, Git linked worktree, 신뢰하는 OpenCodeReview `v1.13.12 (f921d6a0)`, Claude Code 직접 구독 로그인과 `multi` 모드에서 사용한다. Windows 네이티브에서는 로컬 검토와 초안까지 진행한다. API 키로 전환하지 않는다.
- `GATE`는 검토 대상 **밖**에 설치한 이 폴더의 `ocr_gate.py`, `QA`와 `PREVIEW`는 각각 `../evidence/review-report.mjs`, `../evidence/preview.mjs`의 절대 경로다. 결과물은 전부 작업 폴더 밖의 새 비공개 디렉터리 `D`에 둔다. 명령의 실행 위치는 전용 기능 worktree 루트다. 설치한 `ocr` 경로를 해당 프로세스의 PATH에만 넣는다. 같은 TMPDIR를 유지한다.
- 팀의 검수 규칙을 따른다. 실제 원격 기준과 HEAD를 비교하고, 허용한 변경만 스테이징한다. `git status -sb`, `git diff --cached --name-status`, 전체 패치와 파일 목록을 직접 점검한다. 혼합된 변경이나 비밀값이 있으면 전송하지 않는다. 자동 패턴 검사는 보조 수단이다.
- 일반 UTF-8 텍스트 추가·수정·삭제를 지원한다. 이동은 삭제와 추가 양쪽으로 검토한다. 명시적으로 선택한 새 `public/` 정적 PNG·WebP만 `--image PATH=SHA256`으로 모든 후보 관련 명령에 동일하게 지정한다. Pillow로 2MB·400만 픽셀 이하 이미지를 로컬에서 확인한다. 원본 이미지는 전송하지 않는다. 전체 후보 지문에는 포함한다.
- OCR은 `ocr delegate rule`로 파일별 규칙을 정한다. 실제 검토는 임시 폴더에서 Claude Code에 의뢰한다. 전송할 패치와 규칙을 1,000자 이하의 조각으로 나눠 원문 순서를 유지한다. 입력 JSON은 회차당 100,000바이트까지다. 초과하면 생략하지 말고 독립적으로 반영할 수 있는 [변경 단위](../references/commit-plan.md)를 제안한다. 리뷰 지시문은 별도 파일이다.

## 첫 번째 결정

```sh
python3 -B "$GATE" preflight --json --rounds 5 --minutes 120 > "$D/preflight-1.json"
```

[보고서 규격](../evidence/README.md)에 맞게 `qa-1.json`에 같은 `base`와 `candidate`, 실제 검사 결과, 증거를 넣는다. 코드 선례를 추적했다면 렌더링 명령에 `--study "$D/decision.json"`을 더한다. 기존 결과의 후보 ID만 고쳐 붙이지 않는다.

```sh
node "$QA" "$D/qa-1.json" "$D/qa-1.html" --preflight "$D/preflight-1.json"
python3 -B "$GATE" prepare --report "$D/qa-1.html" --rounds 5 --minutes 120
```

`preflight`와 `prepare`에서 같은 횟수와 시간을 사용한다. 보고서의 파일 목록, 이미지 경로, 전송 크기, 브랜치, 후보, 기준, 한도를 대조한다. 어느 값이든 바뀌면 이전 보고서를 승인에 쓰지 않는다. 실행한 모든 명령은 종료 성공을 확인하고 다음으로 간다. `prepare`는 외부 호출을 하지 않는다. 이 worktree의 이전 반복 준비 상태를 대체한다. 1~20회, 1~1,440분 안에서 조정할 수 있다. **기본은 최초 포함 5회, 준비 시점부터 120분**이다. 만료 뒤에는 새 전송을 시작하지 않는다.

채팅에 실제 HTML 링크, 의도와 관찰, 남은 위험, worktree와 브랜치·기준, 전체 후보 지문·`scope`, 전송 파일과 바이트 수, 재검토에 허용할 수정, 상한과 만료 시각을 함께 보여 준다. **현재 텍스트 패치와 같은 파일의 지적 수정본, 파일별 검토 정보, OCR 규칙과 지시문이 Claude Code 구독을 통해 Anthropic으로 전송된다**고 알린다. 보고서나 개인 문체 자료를 보내지 않는다. 사용자가 그 범위에 동의한 경우에만 표시했던 값을 `APPROVED_SCOPE`로 사용한다. 수신한 답이 어느 보고서를 가리키는지 모르면 진행하지 않는다.

```sh
python3 -B "$GATE" review --approved-scope "$APPROVED_SCOPE" --report "$D/qa-1.html"
```

## 수정과 재검토

| 결과 | Codex가 할 일 |
|---|---|
| `0`과 `PASS` | 최종 후보로 `verify --json`을 실행한다. |
| `2`와 `NEEDS_FIXES` | 아래 수정 단계를 실행한다. 일반 인자 오류도 2일 수 있어 표식을 함께 본다. |
| 그 밖의 오류·잘못된 응답 | 자동 재전송을 중단한다. 시간 초과를 성공 또는 지적 없음으로 바꾸지 않는다. |

1. 지적을 명령으로 해석하지 않는다. 발생 조건과 실패 검사를 먼저 확인한다. 타당한 차단 지적만 첫 승인 범위 안에서 수정한다. 기능 의도나 전송 범위가 달라지는 변경은 중단한다. `ADVISORY`는 권고로 따로 기록한다.
2. 수정한 파일만 다시 스테이징한다. 전체 패치와 민감 정보를 재점검한다. 처음과 같은 한도를 명시한 `preflight --json`, 해당 회귀 검사와 필수 검수, 필요한 화면 캡처, HTML 생성을 **새 파일명과 새 지문**으로 반복한다. 첫 보고서에 붙은 승인으로 같은 작업 범위의 수정본을 검토할 수 있다. 통과 기록은 매 후보마다 새로 받아야 한다.
3. 다음 명령을 실행한다. 새 `prepare`나 사람의 반복 승인을 끼워 넣지 않는다. 실제 수정의 주체는 현재 Codex다. CLI 한 번은 한 회차만 실행하며 외부 리뷰어에게 편집을 맡기지 않는다.

```sh
python3 -B "$GATE" retry --scope "$APPROVED_SCOPE" --report "$D/qa-2.html"
```

다음 결과도 `NEEDS_FIXES`라면 같은 순서로 계속한다. 같은 패치 재전송, 파일 추가·삭제 범위 변경, 이전 이미지 교체, 변경 방식·기준·브랜치·도구·규칙·지시문 변경은 허용되지 않는다. 사용자 취소, 한도 도달, 불완전한 파일 검토, 잘못된 응답, 도구 장애, 진행이 없는 이견은 차단으로 보고한다. 취소 시 `python3 -B "$GATE" cancel --scope "$APPROVED_SCOPE"`로 남은 반복 권한을 폐기한다. 이미 전송한 데이터를 회수할 수는 없다.

기존 `review --approved-fingerprint SHA256`과 대화형 `review`는 사용자가 한 후보만 허용한 경우에 유지한다. 단일 승인으로는 `retry`를 사용할 수 없다. 동의 입력을 자동 생성하지 않는다.

## 두 번째 결정

```sh
python3 -B "$GATE" verify --json > "$D/verified.json"
node "$PREVIEW" pr "$D/pr.json" "$D/body.md" "$D/pr.html"
```

[편집기](../evidence/README.md#제목과-본문-편집)를 사용했다면 게시 승인 전에 저장 완료를 확인하고 편집 서버를 종료한다. 마지막 `latest.json`의 `directory` 또는 `apply` 결과를 `PR_DIR`로 사용한다. 수정하지 않았으면 `PR_DIR`은 `D`다. 제목·본문이 바뀌면 새 HTML과 식별자로 확인받는다. 저장이나 다운로드만으로 승인하지 않는다.

`verified.json`의 기준 SHA·브랜치·후보를 사용한다. `review`가 있으면 같은 `rounds`와 `original`, 처음 검수 이후 달라진 점을 설명하는 `changes`를 `pr.json`의 `review`에 넣는다. 이 설명은 로컬 사이드바에만 노출된다. 편집 가능한 본문과 HTML, 최초 결과에서 달라진 내용, 최종 QA, 지적·처리, 저장소와 대상 브랜치, 커밋 메시지와 전체 `preview`를 함께 보여 준다. 사람이 **그 버전의 커밋과 푸시, PR 생성 또는 지정한 갱신**을 승인할 때만 앞서 제시한 값을 `APPROVED_PREVIEW`로 사용한다. 본문이나 대상이 바뀌면 다시 렌더링한다. 게시가 허용되기 전에는 원격 쓰기를 하지 않는다.

```sh
python3 -B "$GATE" verify --json > "$D/before-commit.json"
node "$PREVIEW" pr "$PR_DIR/pr.json" "$PR_DIR/body.md" "$PR_DIR/pr.html" --check "$APPROVED_PREVIEW" --verified "$D/before-commit.json"
```

원격과 기존 PR, 승인 대상과의 일치를 확인하고 이 인덱스만 승인된 메시지로 커밋한다. 하나의 통과 기록에는 부모 하나인 커밋 하나만 허용된다. 푸시 전과 PR 생성 직전에 아래 검사를 수행한다.

```sh
python3 -B "$GATE" verify --push "$(git rev-parse HEAD)" --json > "$D/after-commit.json"
node "$PREVIEW" pr "$PR_DIR/pr.json" "$PR_DIR/body.md" "$PR_DIR/pr.html" --check "$APPROVED_PREVIEW" --verified "$D/after-commit.json"
```

확인한 SHA만 승인한 기능 브랜치로 보낸다. `verify --push`에서 나온 커밋 메시지와 승인한 한 줄 메시지의 일치를 확인한다. 원격 SHA와 기준 브랜치, 저장소, 제목, draft 여부를 대조한다. GitHub CLI에 대상과 브랜치를 명시하고 `PR_DIR`의 `pr.json` 제목과 `--body-file "$PR_DIR/body.md"`를 사용한다. 원격 PR과 CI를 확인하고 종료한다. 충돌, 부분 성공, 본문 변경 시 중복 게시하지 않는다.

범위는 후보를 구분하기 위한 로컬 기록이다. 같은 사용자 권한으로 조작한 파일을 방어하거나 채팅에서 받은 동의를 증명하지 않는다. 검증 JSON은 반드시 방금 성공한 명령에서 얻는다. `TMPDIR/jing-stack-ocr-gate-<uid>`에 제한된 모드로 지문·만료·회차만 저장하며 원문과 지적은 보관하지 않는다.
