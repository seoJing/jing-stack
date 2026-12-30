# Jing Stack 배포 자료

이 후보 버전에 새 프로젝트 라이선스를 지정하지 않았습니다. Jing Stack 자체의 공개·상업적 배포 조건은 소유자가 별도로 정합니다. 아래 고지는 각 외부 자료에 적용됩니다.

| 포함한 자료 | 원본과 고지 | 용도 |
|---|---|---|
| Reverse API Engineer | [정적 리소스 판별](https://github.com/kalil0321/reverse-api-engineer/blob/dca472c9d3ac82ec568c71670dd68b83a2abfd19/src/reverse_api/isolation/traffic.py#L41-L72) · [관찰 집계](https://github.com/kalil0321/reverse-api-engineer/blob/dca472c9d3ac82ec568c71670dd68b83a2abfd19/src/reverse_api/isolation/traffic.py#L85-L129) · [MIT 고지](skills/jing-stack/upstream/rae/LICENSE) | [로컬 집계 모듈](skills/jing-stack/upstream/rae/traffic.py)에 `_static`을 보존하고 `observe`를 한 메서드·동일 출처의 고정 경로에 대한 상태별 집계로 좁혔습니다. MIME은 소문자와 매개변수만 정리해 미등록 형식은 원본과 판정이 다를 수 있습니다. 브라우저 관찰·기록 선택·REA 구간 연결은 Jing Stack 코드입니다. 원본 스킬·CLI·클라이언트 생성기는 제외했습니다. |
| UI UX Pro Max 2.15.0 | [검색](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6/src/ui-ux-pro-max/scripts/core.py#L570-L631) · [UX 원본](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6/src/ui-ux-pro-max/data/ux-guidelines.csv) · [MIT 고지](skills/jing-stack/upstream/uipro/LICENSE) | [검색 모듈](skills/jing-stack/upstream/uipro/core.py)에 BM25와 UX 질의 처리를 이식했습니다. [원문 7행](skills/jing-stack/upstream/uipro/ux-guidelines.csv)과 관련 동의어만 사용하고 스타일 추천과 캐시를 제외했습니다. |
| Open UI 커뮤니티 그룹 | [원본 보고서](https://github.com/openui/open-ui/tree/46ce358149868cef570577f47f342e13d71fa76c/site/src/pages/components) · [W3C Software and Document License 2015 및 변경 고지](skills/jing-stack/upstream/openui/LICENSE) | [실행 예제](skills/jing-stack/upstream/openui/controls.html)에 맞춤 선택과 팝오버의 HTML·CSS·지원 판별 함수를 그대로 옮기고 표와 필터 문서 발췌, 한국어 안내를 붙였습니다. |
| REA | [인접 목록](https://github.com/morluto/rea/blob/bf7edeb7805e5867ae9feb9f92fb9cdd7554e7c7/src/domain/javascript/javascriptFeatureGraphIndex.ts#L63-L90) · [탐색](https://github.com/morluto/rea/blob/bf7edeb7805e5867ae9feb9f92fb9cdd7554e7c7/src/domain/javascript/javascriptFeatureTraversal.ts#L23-L77) · [MIT 고지](skills/jing-stack/upstream/rea/LICENSE) | 두 함수를 독립 ES 모듈로 옮기고 그래프 캐시를 제거했습니다. 선택적 중단점을 추가했습니다. |
| Draftmancer | [원본 함수](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228) · [MIT 고지](skills/jing-search/examples/LICENSE) | 카드 위치 계산을 [실습용 모듈](skills/jing-search/examples/baseline.mjs)로 옮겼습니다. 좌표계·대칭 각도를 조정하고 수령 예시는 별도로 작성했습니다. |
| Cursor pstack 가이드 | [고정 버전](https://github.com/cursor/plugins/tree/e58dd043600587dbaf58ba315e7f2b38373eeb43/pstack) · [MIT 고지](skills/jing-stack/upstream/pstack/pstack/LICENSE) | 개발과 검증 방식 참고 |
| ECC 가이드 | [고정 버전](https://github.com/affaan-m/ECC/tree/b5aa19e15c8fd370319ea22f8d1104d42aa0af34) · [MIT 고지](skills/jing-stack/upstream/ecc/LICENSE) | 코딩 규칙 및 검증 가이드 발췌(21–44, 216–232행). 로컬 명령과 환경별 증거만 참고하며 도구 설치 예시는 제외했습니다. |
| shadcn/ui | [고정 버전](https://github.com/shadcn-ui/ui/tree/b37b8de86abf8da35698ac8a0249118959330ed6/apps/v4/registry/new-york-v4/ui) · [MIT 고지](skills/jing-stack/upstream/shadcn/LICENSE) | 빌드용 컴포넌트 6개와 정적 HTML |
| Lucide | [ISC 및 MIT 고지](skills/jing-stack/upstream/shadcn/lucide-react-LICENSE) | 정적 아이콘 |
| Tailwind CSS | [MIT 고지](skills/jing-stack/upstream/shadcn/tailwindcss-LICENSE) | 정적 CSS |
| Marked 18.4.5 | [배포 파일](https://registry.npmjs.org/marked/-/marked-18.4.5.tgz) · [전체 고지](skills/jing-stack/upstream/marked/LICENSE) | npm 패키지의 `lib/marked.esm.js`를 `marked.mjs`로 보관해 로컬 Markdown 렌더링에 사용 |

Transitions.dev © 2026 Jakub Antalik의 [무료 Menu dropdown](https://github.com/Jakubantalik/transitions.dev/blob/cc33d357f8b58122b30d722fd08468a16ca30716/transitions/menu-dropdown.md#L14-L71)은 [저장소의 별도 조건](https://github.com/Jakubantalik/transitions.dev/blob/cc33d357f8b58122b30d722fd08468a16ca30716/LICENSE)과 [공식 약관](https://transitions.dev/terms.html)을 따릅니다. 도구의 MIT 조건을 전환 예제에 적용하지 않습니다. 원문·CSS는 배포하지 않으며 요청 시 무료 원본의 고정 CSS만 메모리에서 비교합니다.

고정한 버전과 파일 정보는 [upstreams.json](skills/jing-stack/upstreams.json)에 있습니다. Marked 갱신 시 공식 배포물의 무결성 값과 모듈·라이선스의 SHA-256을 함께 확인합니다. 각 프로젝트의 스킬 원문은 `GUIDE.md`로 구분합니다.

예제에는 Pack Forge, react-card-flip, pre-commit, p-retry, GitHub CLI의 소스 위치와 해당 위치를 찾기 위한 짧은 식별자, 자체 관찰 결과를 담았습니다. 이들 제품의 구현 파일, 게임 에셋, 원문 캐시는 포함하지 않습니다. Chrome, Playwright, chrome-capture, FFmpeg, Reticle, OCR, GitHub CLI, Codex와 Claude Code는 별도로 사용하는 도구입니다. 제품명과 서비스 표기는 호환 대상과 자료 출처를 설명하기 위함입니다.
