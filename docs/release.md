# 배포와 검증

일반 ZIP은 설치기와 개발 도구를 포함합니다. [마켓플레이스 ZIP](marketplace.md)은 별도 카탈로그 아래 같은 스킬과 플러그인용 메타데이터를 넣습니다. 양쪽의 `demo/`는 빌드 시 격리해 생성한 실습 결과입니다. 둘 중 하나만 설치하세요. 플러그인 규격은 [OpenAI의 패키징 안내](https://developers.openai.com/plugins/build/plugins)를 기준으로 작성했습니다.

## 프론트엔드 하네스 단독판

`python3 -I -B tools/build_release.py --harness-only "$D/frontend"`로 별도 폴더에 단독 ZIP과 체크섬을 만듭니다. 기본 두 ZIP에는 같은 `jing-harness`가 들어 있습니다. 단독판은 생성 스킬, 사용법, 연구 근거, 독립 검사만 담습니다. 다른 스킬·도구·계정·데모를 실행할 필요가 없습니다. [사용법](frontend-harness.md)에서 생성과 프로젝트별 보완을 구분합니다.

압축을 푼 루트에서 `python3 -B -m unittest discover -s tests -p test_harness.py -v`를 실행하면 임시 저장소들로 검증합니다. 일반 사용에는 Python이 필요하지 않습니다. 공개·상업적 재배포 조건과 문의 경로는 프로젝트 소유자가 별도로 결정합니다.

## 받은 사람이 확인할 것

GitHub의 **Code → Download ZIP**은 저장소의 소스 사본입니다. `demo/`와 `install.py`를 바로 사용할 수 있습니다. 아래의 두 체크섬 파일은 `tools/build_release.py`로 만든 배포본에만 있습니다.

1. 믿을 수 있는 경로로 전달받은 `SHA256SUMS`와 두 ZIP을 같은 폴더에 둡니다. macOS에서는 `shasum -a 256 -c SHA256SUMS`, Linux에서는 `sha256sum -c SHA256SUMS`로 확인합니다. 한 파일만 받았다면 해당 줄과 그 파일의 값을 비교하세요. 해시 대조는 발행자 서명을 대신하지 않습니다.
2. 한 버전을 새 디렉터리에 풉니다. 최상위 폴더의 `CONTENTS.sha256`도 같은 방법으로 확인할 수 있습니다. 일반 ZIP의 `README.md` 또는 마켓플레이스 ZIP의 안내를 따릅니다. 기존 설정은 자동 변경하지 않습니다.
3. 일반 ZIP의 `python3 -I -B install.py --check`는 버전 숫자 외에 스킬의 실제 파일 내용을 대조합니다. `extra`에 수동으로 추가한 파일이 보이면 업데이트하기 전에 확인하세요. `node_modules`, 캐시, 숨김 파일은 비교에서 제외됩니다. 업데이트 후 선택적 화면 녹화 의존성은 별도로 준비합니다.
4. 제거할 때는 이 버전의 `install.py`에 적힌 스킬 폴더만 현재 스킬 루트 밖으로 옮기세요. 필요 없어진 백업이나 선호 설정도 본인 확인 후 별도로 정리합니다. 마켓플레이스는 [해당 제거 방법](marketplace.md)을 사용합니다.

## 개발자 확인

POSIX, Python 3.9+, Git, Node 24.11+에서 실행합니다. 이미지 검증 테스트에 Pillow가 필요합니다. 브라우저 검증은 Google Chrome 153+, FFmpeg, ffprobe가 필요합니다. 의존성 설치에는 네트워크나 로컬 npm 캐시가 필요합니다. `D`는 개인 임시 폴더입니다.

```sh
D="$(mktemp -d)"
python3 -B -m unittest discover -s tests -v
node --test tests/services.test.mjs
python3 -B -m unittest discover -s skills/jing-stack/gate -v
python3 -I -B tools/demo.py "$D/demo"
npm ci --ignore-scripts --no-audit --no-fund --prefix skills/jing-stack/evidence
node --test skills/jing-stack/evidence/public-ux.test.mjs
JING_TEST_LOCAL_UI=1 python3 -B -m unittest discover -s tests -p test_services.py -k loopback -k openui -v
JING_STACK_EVIDENCE_DIR="$D/video" npm test --prefix skills/jing-stack/evidence
node tools/check-demo.mjs "$D/demo" "$D/screens"
npm ci --ignore-scripts --no-audit --no-fund --prefix tools/ui
npm run check --prefix tools/ui
python3 -I -B tools/build_release.py "$D/release"
```

브라우저 검사는 모의 HTTPS 페이지의 0건·관찰 불가와 보고서 인계, 루프백 앱에서 단일 클릭과 REA 구간, 오프라인 Open UI 예제의 선택 표시와 팝오버를 확인합니다. 녹화 도구는 필요 없습니다. 일반 테스트에서는 Transitions.dev 원문 대신 합성 입력으로 무료 여부와 무결성 검사를 확인합니다. 원본 동작을 확인할 때만 [공개 CSS 조회](../skills/jing-search/service.md#조작부와-영향-영역)를 선택하세요.

`tools/build_release.py`는 `tools/release-files.txt`에 명시된 소스, 파생 메타데이터, 빌드 중 생성한 예제만 포함합니다. 저장소의 `demo/`와 새로 생성한 예제의 파일명 또는 내용이 다르면 빌드를 중단합니다. [UI 개발 안내](../tools/ui/README.md)에 따라 화면을 갱신한 뒤 위에서 만든 `"$D/demo"`와 `demo/`를 `diff -qr demo "$D/demo"`로 비교하세요. 의도한 변경만 검토해 반영하고, 새 파일은 목록에 정렬해 추가하세요. 공개 실습 캡처에는 개인 브라우저나 실제 검토 자료를 사용하지 않습니다.

같은 소스와 같은 Python·zlib로 두 번 만든 ZIP 및 체크섬이 일치해야 합니다. 빌드는 사용자 홈, 배포 사이트나 원격 저장소를 변경하지 않습니다. 각 검증에는 새 출력 폴더를 사용합니다.

Playwright가 요구하는 해당 엔진이 설치된 경우 `JING_TEST_BROWSER=firefox node tools/check-demo.mjs "$D/demo"`와 `JING_TEST_BROWSER=webkit node tools/check-demo.mjs "$D/demo"`로 같은 화면을 검증할 수 있습니다. 클립보드는 테스트용으로 대체합니다. 기기 화면 너비는 브라우저에서 재현하며 실제 휴대전화 인증을 뜻하지 않습니다.

실습과 테스트는 임시 저장소·가짜 리뷰 응답으로 검토 승인과 중단 동작을 확인합니다. 검토 서비스의 실제 응답, 원격 PR 생성, Windows 네이티브와 원격 CI 결과를 의미하지 않습니다. [리뷰 절차](../skills/jing-stack/gate/README.md)에서 외부 전송, 실패 시 중단과 두 번째 결정을 확인하세요.

## 카드 검수 예제를 갱신할 때

`demo/card-qa.html`은 [확인한 결과](examples/card-qa.json)와 해당 시점의 카드 이미지를 렌더링합니다. `tools/demo.py`는 실습 페이지와 원본 PNG 네 장의 SHA-256을 대조합니다. 이 단계에서 브라우저 검사를 새로 실행하지는 않습니다.

UI를 변경했다면 템플릿을 빌드하고 새 임시 폴더에 `demo/`를 복사하세요. 그 안의 `feature.html`을 새 `tools/ui/feature.template`으로 교체한 뒤 `node tools/check-demo.mjs`에 그 폴더와 새 캡처 폴더를 지정합니다. 변경한 페이지에서 다시 측정한 조건과 미실행 항목을 검토하고, 공개용 카드 영역 네 장과 해당 측정값·해시를 함께 갱신합니다. 페이지 본문과 사진을 확인하기 전에 지문만 바꾸지 마세요.

`tools/demo.py`로 새 보고서를 생성하고 브라우저 검사를 다시 실행합니다. `card-report.png`와 `card-checks.png`는 각각 실제 보고서 상단과 검사 표입니다. 개인 브라우저, 프로젝트 전체 보고서, 원본 녹화 폴더는 추가하지 않습니다.

## 공개 전 확인

- [제3자 고지](../NOTICE.md)와 프로젝트 자체 배포 조건을 확인합니다. 현재 후보에 새 라이선스를 지정하지 않았습니다.
- 시연에는 일반 예제만 씁니다. 개인 프로필, 글 샘플, 토큰, 캐시, 회사 경로와 리뷰 내역을 포함하지 않습니다.
- 배포 채널과 공개 범위, 지원 대상, 문의 경로는 소유자가 선택합니다. 위 명령은 로컬 파일로 끝납니다.
