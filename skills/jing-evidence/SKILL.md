---
name: jing-evidence
description: 화면 캡처, 상호작용 녹화, 변경 전후 비교나 로컬 HTML 검수 리포트가 필요할 때 사용한다. 앱 소스나 배포 상태는 바꾸지 않는다.
---

# jing-evidence

**입력**: 대상 URL 또는 로컬 빌드, 기준과 후보 버전, 시나리오, 뷰포트, 원하는 결과물. 단독 요청은 이 정보만 확인하고 앱 구현이나 전체 검수를 시작하지 않는다.

1. [화면 검증 기준](../jing-stack/references/ui-evidence.md)에서 관련 조건만 고른다. 격리된 탭과 비민감 테스트 데이터를 사용한다. 기준과 후보는 같은 입력·뷰포트로 따로 실행한다. 비교 대상이 없으면 현재 상태만 표시한다. 한 장만 요청한 경우 해당 PNG만 전달한다.
2. 묶음의 [캡처 모듈](../jing-stack/evidence/README.md)과 의존성을 확인한다. 설치나 네트워크 접근은 허락 없이 하지 않는다. 저장소 밖의 임시 `.mjs`에서 신뢰하는 `../jing-stack/evidence/index.mjs`의 절대 파일 URL로 `captureEvidence`를 가져온다. `outputDir`은 비공개 외부 경로, `url`은 실제 대상이다. 콜백 안에서 동작 전후의 값을 단언하고 같은 탭에서 시연한다. `status`도 확인한다. 실패 리포트도 반환될 수 있다.
3. 한 실행의 `before.png`와 `after.png`는 **동작 전후**이지 코드 변경 전후가 아니다. 모바일·데스크톱은 `viewport: { width: 390, height: 844 }`처럼 크기를 지정해 별도로 촬영한다. 물리 기기 검증과 구분한다. 모듈이 없으면 허용된 브라우저로 가능한 범위만 확인하고 녹화 불가 등을 명시한다.
4. 여러 사례는 요구 → 기대·관찰 → 증거를 같은 기준과 후보에 묶어 `node review-report.mjs 입력.json 출력.html`로 렌더링한다. [제품별 근거](../jing-search/service.md)와 로직 비교를 함께 보여 줄 때는 `--study product.json --logic comparison.json`을 쓴다. 단일 코드 선례는 `--study decision.json`, 외부 검토 준비 시 전송 범위는 `--preflight preflight.json`을 연결한다. [전달 기준](../jing-stack/references/report-browser-handoff.md)에 따라 실제 파일을 열어 이미지 디코딩, 넓고 좁은 화면에서 미디어가 figure 안에 온전히 표시되는지, 재생 시간 증가, 결과·링크를 확인한다. 상대 경로 미디어는 HTML과 함께 둔다.

**반환**: 환경별 결과와 확인한 파일, 빠진 증거. 자동 업로드, 공개 호스팅, 스테이징, 승인 처리 금지.
