# Jing Stack 배포 자료

이 후보 버전에 새 프로젝트 라이선스를 지정하지 않았습니다. Jing Stack 자체의 공개·상업적 배포 조건은 소유자가 별도로 정합니다. 아래 고지는 각 외부 자료에 적용됩니다.

| 포함한 자료 | 원본과 고지 | 용도 |
|---|---|---|
| REA | [인접 목록](https://github.com/morluto/rea/blob/bf7edeb7805e5867ae9feb9f92fb9cdd7554e7c7/src/domain/javascript/javascriptFeatureGraphIndex.ts#L63-L90) · [탐색](https://github.com/morluto/rea/blob/bf7edeb7805e5867ae9feb9f92fb9cdd7554e7c7/src/domain/javascript/javascriptFeatureTraversal.ts#L23-L77) · [MIT 고지](skills/jing-stack/upstream/rea/LICENSE) | 두 함수를 독립 ES 모듈로 옮기고 그래프 캐시를 제거했습니다. 선택적 중단점을 추가했습니다. |
| Draftmancer | [원본 함수](https://github.com/Senryoku/Draftmancer/blob/d11708ad5adbef3117c5a053e114796e08725e21/client/src/helper.ts#L215-L228) · [MIT 고지](skills/jing-search/examples/LICENSE) | 카드 위치 계산을 [실습용 모듈](skills/jing-search/examples/baseline.mjs)로 옮겼습니다. 좌표계·대칭 각도를 조정하고 수령 예시는 별도로 작성했습니다. |
| Cursor pstack 가이드 | [고정 버전](https://github.com/cursor/plugins/tree/e58dd043600587dbaf58ba315e7f2b38373eeb43/pstack) · [MIT 고지](skills/jing-stack/upstream/pstack/pstack/LICENSE) | 개발과 검증 방식 참고 |
| ECC 가이드 | [고정 버전](https://github.com/affaan-m/ECC/tree/3f14a103a8694e51c1df9a806217a6d0b5f7a6f7) · [MIT 고지](skills/jing-stack/upstream/ecc/LICENSE) | 코딩 규칙과 검증 방식 참고 |
| shadcn/ui | [고정 버전](https://github.com/shadcn-ui/ui/tree/b37b8de86abf8da35698ac8a0249118959330ed6/apps/v4/registry/new-york-v4/ui) · [MIT 고지](skills/jing-stack/upstream/shadcn/LICENSE) | 빌드용 컴포넌트 6개와 정적 HTML |
| Lucide | [ISC 및 MIT 고지](skills/jing-stack/upstream/shadcn/lucide-react-LICENSE) | 정적 아이콘 |
| Tailwind CSS | [MIT 고지](skills/jing-stack/upstream/shadcn/tailwindcss-LICENSE) | 정적 CSS |
| Marked 18.0.11 | [배포 파일](https://registry.npmjs.org/marked/-/marked-18.0.11.tgz) · [전체 고지](skills/jing-stack/upstream/marked/LICENSE) | npm 패키지의 `lib/marked.esm.js`를 `marked.mjs`로 보관해 로컬 Markdown 렌더링에 사용 |

고정한 버전과 파일 정보는 [upstreams.json](skills/jing-stack/upstreams.json)에 있습니다. Marked 갱신 시 공식 배포물의 무결성 값과 모듈·라이선스의 SHA-256을 함께 확인합니다. 각 프로젝트의 스킬 원문은 `GUIDE.md`로 구분합니다.

예제에는 Pack Forge, react-card-flip, pre-commit, p-retry, GitHub CLI의 소스 위치와 해당 위치를 찾기 위한 짧은 식별자, 자체 관찰 결과를 담았습니다. 이들 제품의 구현 파일, 게임 에셋, 원문 캐시는 포함하지 않습니다. Chrome, Playwright, chrome-capture, FFmpeg, Reticle, OCR, GitHub CLI, Codex와 Claude Code는 별도로 사용하는 도구입니다. 제품명과 서비스 표기는 호환 대상과 자료 출처를 설명하기 위함입니다.
