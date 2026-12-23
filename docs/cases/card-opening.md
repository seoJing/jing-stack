# 카드를 넘기기 전에 지급은 끝났을까요?

> 카드 팩을 열면 카드가 가운데에서 퍼지면서 한 장씩 뒤집히게 해 줘. 3D CSS로 만들고 싶어.

처음엔 카드가 뒤집힐 때마다 한 장씩 뽑으면 될 것 같았습니다. 그런데 첫 장이 열렸을 때 **건너뛰기**를 누르면 나머지 카드는 언제 받게 될까요? 이 질문 때문에 애니메이션을 만들기 전에 이미 서비스를 운영하는 쪽에서 지급과 공개를 어떻게 나눴는지 찾아봤습니다.

[실습 ZIP](https://github.com/seoJing/jing-stack/archive/refs/heads/main.zip)을 풀고 `demo/feature.html`을 여세요. **공개하기 → 건너뛰기 → 다시 보기**를 차례로 눌러 보면 아래 장면이 나옵니다.

![세 장을 펼치고 난 뒤에도 지급 수가 다섯 장인 카드 실습](../assets/card-result.png)

## 1. 다음 장을 눌렀을 때 무엇이 바뀔까?

서비스 이름을 모르면 `pack opening simulator`와 `booster pack opener demo`처럼 사용자가 하는 동작으로 검색할 수 있습니다. 이번에는 한 장씩 넘길 수 있는 [Pack Forge](https://shazeus.github.io/pokemon-pack-simulator/)를 로그인하지 않은 새 브라우저 세션에서 열었습니다.

| 동작 | 획득 카드 | 팩 이력 |
|---|---:|---:|
| 처음 접속 | 0장 | 0건 |
| Open Pack 직후, 다음 버튼이 나타나기 전 | 10장 | 1건 |
| Draw Next로 다음 장 공개 | 10장 | 1건 |

[팩을 여는 코드](https://github.com/shazeus/pokemon-pack-simulator/blob/f68c9c974428c32229620333da119b4c1578a518/src/App.tsx#L377-L391)와 [다음 장으로 이동하는 코드](https://github.com/shazeus/pokemon-pack-simulator/blob/f68c9c974428c32229620333da119b4c1578a518/src/App.tsx#L393-L404)를 비교했습니다. 한 번 정한 결과에서 보여 줄 위치만 옮깁니다. 팩을 한 번 열었을 때의 결과를 따로 갖고 있으면 애니메이션을 건너뛰어도 설명이 됩니다.

2026년 12월 23일 [화면에서 관찰한 값과 공개 코드의 위치](../../skills/jing-search/examples/draw.verified.json)를 따로 기록했습니다. 실제 배포본의 커밋과 소스 재사용 조건은 확인하지 못해 이 서비스에서는 구현 파일과 카드 이미지를 가져오지 않았습니다.

## 2. 화면에 다음 버튼이 있으면 우리도 만들어야 할까?

[Draftmancer](https://draftmancer.com/)의 [화면 컴포넌트](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/components/SealedPresentation.vue#L26-L30)에는 여러 묶음을 넘기는 조건이 있습니다. 이 파일만 읽었다면 현재 묶음 번호와 다음 버튼도 만들었을 겁니다.

한 단계 거슬러 올라가 [이 화면을 여는 호출부](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/App.ts#L1416-L1426)를 보니 이 경로에서는 강조할 카드를 **한 묶음**에 담아 보냅니다. 그래서 실습에도 고정된 다섯 장과 그중 강조할 세 장만 뒀습니다. 한 장씩 넘기거나 중단한 곳부터 이어 보는 요구가 생길 때 현재 위치를 추가하면 됩니다.

| 실습에서 고른 범위 | 읽은 구간 | 채택한 동작 |
|---|---|---|
| [시작 위치](../../skills/jing-search/examples/origin.verified.json) | [진입 시점](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/components/SealedPresentation.vue#L8-L24) → [중심 좌표 계산](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228) | 각 카드의 도착점을 먼저 배치한 뒤 공통 출발점까지의 차이를 구합니다. |
| [공개 연출](../../skills/jing-search/examples/reveal.verified.json) | 호출부 → 표시할 묶음 → [이동과 회전](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/css/booster-open.css#L148-L187) | 먼저 세 장을 펼친 뒤 시간차를 두고 뒤집습니다. |
| [지급 처리](../../skills/jing-search/examples/pool.verified.json) | 수량 확인 → [목록 저장과 전송](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/src/Session.ts#L3294-L3320) → [테스트](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/test/test.ts#L2531-L2541) | 결과를 먼저 기록합니다. 다른 사용자와의 분배, 세션, 소켓은 제외했습니다. |

## 3. 가져온 14줄에서 바꾼 점

Draftmancer의 [MIT 라이선스](../../skills/jing-search/examples/LICENSE)가 적용되는 좌표 계산을 [`pileOrigin`](../../skills/jing-search/examples/baseline.mjs)에 맞게 옮겼습니다. 컨테이너의 중심이 260px이고 첫 번째 카드의 중심이 120px이면 첫 카드를 오른쪽으로 140px 옮겨 놓고 시작합니다. 같은 계산을 나머지 카드에도 적용하면 세 장이 한 점에서 출발합니다.

화면을 두 배로 확대했다면 측정한 거리도 두 배가 됩니다. 이 값을 그대로 CSS 이동 거리에 쓰면 출발점이 어긋납니다. 그래서 변형이 없는 바깥 칸을 측정하고 축별 배율로 거리를 나눈 뒤 [안쪽 요소만 움직였습니다](../../tools/ui/feature.mjs). 카드 앞뒷면은 [react-card-flip의 상태 처리와 테스트](../../skills/jing-search/examples/flip.verified.json)도 비교하고 [CSS](../../tools/ui/feature.css)로 구현했습니다.

## 4. 원본에서 확인한 것과 직접 검사한 것

원본 테스트는 전달한 묶음의 수를 검사합니다. 다시 보기가 지급 수를 그대로 유지하는지는 우리 쪽에서 따로 검증했습니다.

- [함수 테스트](../../tests/services.test.mjs)에서 같은 결과를 두 번 받아도 최초 목록을 유지하는지, 강조할 카드가 없어도 받은 카드가 남는지 확인했습니다.
- [브라우저 테스트](../../tools/check-demo.mjs)에서 공개 도중 건너뛰기와 Esc, 다시 보기, 동작 줄이기를 확인했습니다. Chrome·Firefox·WebKit에서 1440px, 390px, 320px로 열어 봤습니다.
- 이 예제의 다섯 장은 한 페이지의 메모리에만 남습니다. 새로고침, 여러 기기, 실제 결제에서 중복 지급을 막으려면 서버의 기록과 요청 식별자를 따로 검토해야 합니다.

## 내 기능에 대입해 보기

실습의 **시작 위치**만 고르면 읽을 파일은 라이선스와 주소 확인용 HTML까지 4개입니다. 아래 명령은 네트워크 연결 없이 필요한 경로와 제외한 구간을 보여 줍니다. `origin`을 `reveal`이나 `pool`로 바꿔 비교해 보세요.

```sh
python3 -I -B -S skills/jing-search/scripts/feature.py skills/jing-search/examples/draftmancer.json --focus origin --plan
node --test tests/services.test.mjs
```

[서비스를 찾고 실제 코드를 확인하는 과정](../../skills/jing-search/service.md) · [읽은 파일과 바이트 수](../benchmarks.md) · [다음 실습에서 검수와 PR까지 보기](../workshop.md) · [README](../../README.md)
