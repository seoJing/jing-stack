# HTML 화면을 수정할 때

시작 화면·검수·PR·블로그는 [shadcn/ui](https://ui.shadcn.com/docs)의 [new-york-v4 컴포넌트](https://github.com/shadcn-ui/ui/tree/b37b8de86abf8da35698ac8a0249118959330ed6/apps/v4/registry/new-york-v4/ui)를 사용합니다. `components/`에는 Button, Badge, Card, Item, Native Select, Separator가 있습니다. 원본에서 `cn`, Radix와 내부 파일의 import 경로만 이 폴더 구조에 맞췄습니다. [고지](../../NOTICE.md)를 유지하세요.

1. 이 폴더에서 `npm ci --ignore-scripts --no-audit --no-fund`를 실행합니다. UI 소스를 바꾸거나 결과를 재현할 때만 필요합니다.
2. [테마 변수](https://ui.shadcn.com/docs/theming)는 `theme.css`에서 관리합니다. 기본은 무채색이고, `--primary`는 밝은 화면에서 `#1d4ed8`, 어두운 화면에서 같은 파란색의 밝은 톤입니다. 상태마다 문구와 모양을 달리합니다.
3. 공통 화면은 `surfaces.tsx`, 카드 실습은 `feature.tsx`, `feature.css`, `feature.mjs`에서 수정합니다. `npm run build`로 `workshop.template`, `feature.template`과 `../../skills/jing-stack/evidence/shadcn.json`을 갱신합니다. `npm run check`는 차이가 있으면 실패합니다. PR 편집기 `pr-editor.mjs`는 렌더러와 `evidence/markdown.mjs`를 공유하며 같은 빌드에서 `evidence/pr-editor.js`로 묶습니다. 파생 파일은 직접 편집하지 않습니다.
4. [실습](../../docs/workshop.md)과 [브라우저 검사](../../docs/release.md)를 다시 실행합니다. 시작 템플릿은 실습 결과물과 함께 `demo/index.html`로 열어야 동작합니다.

React 서버 렌더링과 Tailwind 컴파일은 빌드할 때 끝납니다. 출력은 로컬 HTML입니다. 사용자가 제공한 텍스트는 렌더러에서 이스케이프한 뒤 슬롯에 넣습니다. 원본에 포함된 React 컴포넌트나 JavaScript를 실행하지 않습니다.
