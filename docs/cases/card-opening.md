# Jing Stack 활용 사례 · 3D 카드 연출의 구현 범위를 정하는 과정

```text
$jing-stack 카드 팩을 열면 카드가 가운데에서 퍼지며 뒤집히게 해 줘. 3D CSS로 만들고 검수해 줘.
```

이번 작업을 한 줄로 다시 요청한다면 이렇게 쓸 수 있습니다. 사이트 이름도, 컴포넌트 이름도, 사용할 라이브러리도 지정하지 않았습니다. 그 상태에서 Jing Stack이 결정해야 할 일은 **참고할 서비스를 찾고, 그중 어떤 코드가 이 요청에 꼭 필요한지 설명하는 것**이었습니다.

[실습 ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 풀고 `demo/feature.html`을 열면 왼쪽에서 결과를 실행하고 오른쪽에서 선택한 코드와 제외한 범위를 비교할 수 있습니다. 아래의 스킬 이름은 `$jing-stack`이 연결하는 단계입니다. 필요한 단계만 따로 호출해도 됩니다.

## 1. `$jing-search`는 이름을 모르는 서비스를 어떻게 찾았나

“3D CSS”로만 검색하면 회전 효과 예제가 많이 나옵니다. 그런데 이번에는 카드가 **어떤 데이터를 받아서 언제 펼쳐지는지**도 알아야 했습니다. 그래서 사용자의 행동을 `pack opening simulator`, `mtg draft simulator` 같은 검색어로 바꾸고 실제 사용 가능한 서비스와 공개 저장소의 연결을 확인했습니다.

| 찾은 후보 | 어떤 근거를 확인했나 | 이 작업에 쓸 수 있는 것 |
|---|---|---|
| [Pack Forge](https://shazeus.github.io/pokemon-pack-simulator/) | 비로그인 화면에서 팩을 열자 획득 수가 0장에서 10장으로 바뀌고 다음 장을 넘겨도 10장이었습니다. [팩 생성과 다음 장 공개](https://github.com/shazeus/pokemon-pack-simulator/blob/f68c9c974428c32229620333da119b4c1578a518/src/App.tsx#L377-L404)가 코드에서도 분리돼 있었습니다. | 설계의 근거로 사용했습니다. 코드 재사용 조건은 확인하지 못해 구현 파일과 카드 그림을 제외했습니다. |
| [Draftmancer](https://draftmancer.com/) | [호출부](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/App.ts#L1416-L1426)에서 [화면 진입](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/components/SealedPresentation.vue#L8-L24)과 [좌표 계산](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228)까지 이어졌습니다. | [MIT 고지](../../skills/jing-search/examples/LICENSE)를 보존하고 중심 좌표 계산을 현 프로젝트에 맞춰 이식했습니다. |
| [react-card-flip](https://github.com/AaronCCWong/react-card-flip/blob/233baf7455ccdb0b537cd9d25604bd0c5ea4a8cc/src/ReactCardFlip.tsx#L62-L110) | [같은 상태로 다시 그리는 테스트](https://github.com/AaronCCWong/react-card-flip/blob/233baf7455ccdb0b537cd9d25604bd0c5ea4a8cc/test/ReactCardFlip.test.tsx#L114-L145)를 비교했습니다. | 공개된 상태를 유지하는 기준으로 참고했습니다. 이 실습에는 양방향 무한 회전이나 별도 라이브러리가 필요하지 않았습니다. |

[공개 화면의 관찰 기록](../../skills/jing-search/examples/draw.verified.json)과 [고정한 커밋의 코드 위치](../../skills/jing-search/examples/reveal.verified.json)는 따로 남겼습니다. 운영 중인 사이트와 이 커밋의 버전이 같은지는 확인하지 못했습니다.

## 2. `$jing-search`는 필요한 부분을 어디에서 잘랐나

서비스를 찾은 다음에는 기능을 더 좁힐 수 있습니다. **“가운데에 모이는 시작 위치만 필요해”**라고 요청하면 아래 두 구간이면 됩니다.

1. [`SealedPresentation.vue` 8–24행](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/components/SealedPresentation.vue#L8-L24)에서 카드가 나타날 때 어떤 함수를 호출하는지 확인합니다.
2. [`helper.ts` 215–228행](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228)에서 부모와 각 카드의 중심 차이를 구하는 함수에 도달하면 추적을 멈춥니다.

이때 [`feature.py`](../../skills/jing-search/scripts/feature.py)는 코드에서 확인한 호출 관계를 [기능별로 정리한 자료](../../skills/jing-search/examples/draftmancer.json)에서 읽습니다. [REA에서 가져온 탐색 코드](../../skills/jing-stack/upstream/rea/feature.mjs)가 시작점부터 연결된 구간을 따라가고, 지정한 함수에서 멈춥니다. 선택한 파일의 원문을 읽어 위치와 공통 식별자, 해시를 대조합니다. 새 기능의 검색과 호출 관계 확인은 Codex가 맡습니다.

| 사용자가 필요한 부분 | 추적 결과 | 읽은 파일 | 다음 판단 |
|---|---|---:|---|
| [시작 위치만](../../skills/jing-search/examples/origin.verified.json) | 2개 구간 선택 · 12개 제외 | 4개 | 좌표 계산에서 멈춤 |
| [이동과 회전까지](../../skills/jing-search/examples/reveal.verified.json) | 7개 선택 · 7개 제외 | 6개 | 화면에 넘기는 데이터와 CSS까지 확인 |
| [지급 처리까지](../../skills/jing-search/examples/pool.verified.json) | 8개 선택 · 6개 제외 | 7개 | 서버의 수량 검사, 기록, 전송과 테스트까지 확인 |

파일 수에는 서비스 주소 확인용 HTML과 라이선스가 포함됩니다. “14줄을 이식했다”와 “14줄만 읽었다”는 범위가 다릅니다. [측정 기준과 원문 크기](../benchmarks.md)를 함께 기록했습니다.

## 3. `$jing-plan`은 어떤 기능을 빼기로 했나

**화면 파일만 봤을 때와 호출부까지 봤을 때의 계획이 달라졌습니다.** [화면 컴포넌트](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/components/SealedPresentation.vue#L26-L30)에는 다음 묶음으로 넘기는 분기가 있습니다. 그런데 이 경로에서 [화면을 여는 코드](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/App.ts#L1416-L1426)는 강조할 카드를 한 묶음으로 전달합니다.

| 후보 기능 | 이번 계획 | 언제 다시 검토할까 |
|---|---|---|
| 중앙에서 흩어지는 이동과 시간차 회전 | 요청한 연출이므로 구현 | 다른 축이나 배치가 필요할 때 |
| 현재 묶음 번호, 다음 묶음 버튼 | 입력이 한 묶음이라 생략 | 여러 묶음을 연속으로 열 때 |
| 추첨 서버, 소켓, 사용자별 저장 | 고정된 예제로 충분해 생략 | 실제 재화나 여러 기기의 동기화가 필요할 때 |
| 다시 보기와 건너뛰기 | 결과를 보존하는지 확인하기 위해 구현 | 중단한 지점에서 이어 보기가 필요할 때 |

다른 프로젝트에서도 같은 기준을 쓸 수 있습니다. 기능이 많은 서비스에서 버튼 하나를 발견하면 **내 경로에서 그 버튼이 필요해지는 입력이 실제로 들어오는지** 호출부에서 먼저 확인합니다.

## 4. `$jing-build`와 `$jing-simplify`는 무엇을 남겼나

[`pileOrigin`](../../skills/jing-search/examples/baseline.mjs)에 중심 거리 계산을 옮겼습니다. 컨테이너 중심이 260px이고 카드 중심이 120px이라면 시작점까지 이동할 거리는 140px입니다. 화면 배율이 두 배면 화면에서 측정한 차이도 두 배가 되므로, 축별 배율로 나눠 CSS 이동 거리를 계산합니다.

[실습 코드](../../tools/ui/feature.mjs)는 위치가 고정된 바깥 칸을 측정하고 [안쪽 요소에만 CSS 이동과 회전](../../tools/ui/feature.css)을 적용합니다. 결과를 보관하는 `acceptOnce`는 실습에서 새로 작성했습니다. 이 페이지 안에서 다섯 장을 한 번 정하고 세 장만 펼칩니다. 다시 보기는 화면 상태만 바꿉니다.

![카드 공개 결과와 선택한 소스 범위를 한 화면에 보여 주는 실습](../assets/card-result.png)

## 5. `$jing-verify`와 `$jing-evidence`는 무엇을 확인했나

“가운데에서 퍼지게”는 눈으로만 봐서는 회귀 테스트를 만들기 어렵습니다. 그래서 세 카드의 중심이 공개 전에는 무대 중심에서 1px 안에 있는지 검사했습니다. 세 화면 폭에서 측정한 최대 차이는 0.066px였습니다. 애니메이션이 시작되는 순서도 CSS에서 읽어 430ms, 600ms, 770ms로 확인했습니다.

[원본 테스트](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/test/test.ts#L2531-L2541)가 확인하는 것은 전달한 묶음 수입니다. 건너뛰기나 다시 보기로 결과가 바뀌지 않는지는 [함수 테스트](../../tests/services.test.mjs)와 [브라우저 검사](../../tools/check-demo.mjs)에서 따로 다뤘습니다.

[![같은 탭에서 공개 전후를 촬영한 Jing Stack 검수 보고서](../assets/card-report.png)](../assets/card-report.png)

[![요구사항별 검사 방법, 기대값, 관찰값과 근거가 연결된 시나리오 표](../assets/card-checks.png)](../assets/card-checks.png)

**브라우저 검사 6건 통과, 실제 기기 터치 1건 미실행.** [검수 데이터](../examples/card-qa.json)는 Chrome 159에서 1440px, 390px, 320px로 확인한 기록입니다. `demo/card-qa.html`을 열면 원본 사진을 확대하고 조건별로 검사 결과를 필터링할 수 있습니다. 보고서 아래의 코드 링크는 비교한 원문으로, 근거 링크는 실습에서 확인한 결과로 이어집니다.

## 내 프로젝트에서 같은 과정을 쓰려면

```text
$jing-search 목록을 드래그하다 창 밖에서 놓으면 원위치로 돌아오게 하고 싶어.
비슷한 서비스를 찾고 취소를 처리하는 코드까지만 보여 줘. 저장과 동기화는 제외해 줘.
```

여기서 멈추면 구현 기준과 근거만 받습니다. 이어서 `$jing-stack 앞서 고른 부분만 적용하고 검수 보고서까지 만들어 줘.`라고 요청하면 같은 경계로 구현과 검수를 진행합니다.

<details>
<summary>저장소에서 카드 예제의 추적 범위와 테스트를 직접 확인하기</summary>

아래 명령은 네트워크 연결 없이 추적할 경로를 보여 줍니다. `origin`을 `reveal`, `pool`로 바꾸면 선택하는 구간이 달라집니다. `--plan`은 원문을 새로 읽지 않습니다.

```sh
python3 -I -B -S skills/jing-search/scripts/feature.py skills/jing-search/examples/draftmancer.json --focus origin --plan
node --test tests/services.test.mjs
```

</details>

[서비스와 소스 추적 절차](../../skills/jing-search/service.md) · [검수 후 PR과 블로그 실습](../workshop.md) · [README](../../README.md)
