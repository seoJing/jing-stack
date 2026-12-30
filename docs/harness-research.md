# 프론트엔드 하네스를 설계한 근거

2026-12-30 확인. 논문 개정판, 기업의 자체 실험, 공개 배포 지표와 로컬 검증은 서로 다른 질문에 답합니다. [사용법](frontend-harness.md)에서 각 판단이 적용되는 지점을 확인할 수 있습니다.

## 문서를 늘리면 더 잘할까?

| 출처 | 확인한 결과와 한계 | 적용한 판단 |
| --- | --- | --- |
| [SkillsBench v4](https://arxiv.org/abs/2602.12670v4) · 6월 | 87개 작업, 18개 모델·하네스 조합에서 선별한 스킬 사용 시 평균 통과율이 33.9%에서 50.5%로 상승했습니다. 여러 분야를 묶은 수치입니다. | 작업별 지침을 나누고 입구에는 목적과 첫 경로를 둡니다. 모듈 개수를 절대 기준으로 쓰지 않습니다. |
| [Evaluating AGENTS.md v3](https://arxiv.org/abs/2602.11988v3) · 9월 | 두 코딩 평가에서 일반적인 성공률 개선은 확인되지 않았고 평균 추론 비용은 20% 넘게 증가했습니다. | 저장소 소개를 계속 주입하는 대신 예외와 라우팅을 짧게 둡니다. 자동으로 확인할 수 있는 사실은 실행 시 읽습니다. |
| [Downstream Utility v2](https://arxiv.org/abs/2610.08875v2) · 10월 | 같은 스킬의 효과가 실행 환경별로 부호까지 달라진 작업이 36.78%였습니다. 필요한 조작의 지원 여부로 후보를 다시 정렬했을 때 첫 선택의 결과가 나아졌습니다. | 키워드보다 필요한 동작·복구 조건·현재 버전을 확인합니다. 도구가 없는 상태에서는 명령을 지어내지 않습니다. |
| [SWE-Skills-Bench v2](https://arxiv.org/abs/2603.15401v2) · 10월 | 공개 스킬 98개 중 92개에서 유의한 효과가 없었습니다. 전체 평균은 76.6%에서 76.9%로 바뀌었습니다. 템플릿이 명시한 요구를 밀어내는 실패가 관찰됐습니다. | 기존 하네스가 있으면 쓰기 0건입니다. 제공한 컨벤션과 공용 기본 컨벤션은 동시에 설치하지 않습니다. |
| [What Makes an Agent Skill Effective?](https://arxiv.org/abs/2612.12725) · 12월 | 두 모델과 과제 24개, 1,728회 실행에서 수정 위치를 알려 주는 효과가 컸습니다. 이미 대상이 명시된 과제에는 뚜렷한 성공률 차이가 없었습니다. 작은 표본에서 한 섹션의 효과를 보편화하기 어렵습니다. | 프로젝트별 규칙에서 실제 진입점 → 상태 소유자 → 소비자 → 테스트를 연결합니다. 라우터가 없는 경우 실제 컴포넌트부터 시작합니다. |
| [HarnessOpt-Bench](https://arxiv.org/abs/2608.06301) | 개선 결과는 평가 대상과 출발점에 따라 달랐습니다. 반복 최적화와 마지막 평가를 분리했습니다. | 개발 중 반복한 예시와 별도의 사용자 요청으로 검증합니다. 실행 회수만으로 성능 개선을 주장하지 않습니다. |

[Vercel의 Next.js 16 자체 실험](https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals)에서는 8KB 문서 색인 방식이 100%, 스킬 사용을 명시한 방식이 최대 79%였습니다. 제한된 API 과제와 특정 환경의 결과입니다. 문서 전체를 항상 읽히기보다 놓치면 큰 비용이 드는 진입점만 상시 노출했습니다. [OpenAI의 하네스 사례](https://openai.com/index/harness-engineering/)와 [에이전트 스킬 명세](https://agentskills.io/specification)도 필요한 시점에 상세 지침을 찾게 하는 근거입니다.

## 많이 채택된 방식에서 선택한 것

[skills.sh 누적 목록](https://skills.sh/)을 확인했을 때 frontend-design은 약 130만, web-design-guidelines와 vercel-react-best-practices는 각각 약 100만으로 표시됐습니다. [Vercel의 집계 설명](https://vercel.com/blog/state-of-agent-skills)과 함께 본 변화 가능한 설치 지표입니다. 순위는 조사할 후보를 찾는 데만 사용했습니다. 아래 제품의 지시문이나 코드는 생성물로 가져오지 않습니다.

| 공개 자료 | 채택 | 제외 |
| --- | --- | --- |
| [Vercel React Best Practices](https://github.com/vercel-labs/agent-skills/tree/main/skills/react-best-practices) | 독립 요청의 직렬화, 번들 경계처럼 영향이 큰 항목부터 측정 | 모든 프레임워크에 Next 전용 최적화 적용 |
| [Anthropic Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) · [Web Design Guidelines](https://github.com/vercel-labs/agent-skills/tree/main/skills/web-design-guidelines) | 의도와 실제 화면, 상호작용과 접근성을 함께 확인 | 기존 디자인 시스템 대체, 평소 작업마다 외부 규칙 다운로드 |
| [Superpowers 검증](https://skills.sh/obra/superpowers/verification-before-completion) · [TDD](https://skills.sh/obra/superpowers/test-driven-development) | 실패 입력과 수정 후 같은 조건의 근거, 실제 종료 코드 확인 | 변경의 위험도와 무관한 고정 절차, 기존 코드 삭제 |
| [Anthropic Skill Creator](https://skills.sh/anthropics/skills/skill-creator) · [OpenAI 스킬 평가](https://developers.openai.com/blog/eval-skills) | 사용자 요청과 반례, 실행 결과와 부작용을 함께 평가 | 지침 문구 일치만으로 성공 판정, 승인 없는 유료 모델 호출 |
| [Anthropic 평가 방법](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) · [장기 작업 하네스](https://www.anthropic.com/research/harness-design-long-running-apps) | 사용자 행동으로 판정 가능한 완료 조건과 독립적인 결과 확인 | 모든 작업에 여러 모델과 장시간 검토를 의무화 |

[Codex의 경로별 지침 우선순위](https://developers.openai.com/codex/guides/agents-md)를 고려해 하위 지침만 있어도 덮지 않습니다. [스킬 탐색 방식](https://developers.openai.com/codex/skills)이 버전에 따라 달라질 수 있어 이름·진입점·설명을 함께 유지합니다. [Claude Code의 가져오기 동작](https://code.claude.com/docs/en/memory)에 맞춰 중복된 지침 본문을 두지 않습니다.

## 프론트엔드 기본값의 근거

- **구조** — [FSD의 계층](https://feature-sliced.design/docs/reference/layers)은 코드를 어디에 둘지 판단할 때 씁니다. 빈 계층을 미리 만들지 않습니다. 공개 export와 실제 소비자가 공용화의 기준입니다.
- **상태와 경계** — [React의 Effect 지침](https://react.dev/learn/you-might-not-need-an-effect)과 [클라이언트 경계](https://react.dev/reference/rsc/use-client)를 적용할 수 있는 앱부터 구분합니다. [쿼리 키](https://tanstack.com/query/latest/docs/framework/react/guides/query-keys)는 서버 데이터의 범위를 가릅니다. [TypeScript strict](https://www.typescriptlang.org/tsconfig/strict.html)와 실제 런타임 입력 검사는 각각 확인합니다.
- **인터랙션** — [ARIA 버튼](https://www.w3.org/WAI/ARIA/apg/patterns/button/)과 [링크](https://www.w3.org/WAI/ARIA/apg/patterns/link/)의 동작을 구분합니다. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)에서 키보드·초점 가림·오류 식별을 점검 항목으로 골랐습니다. 이 검사만으로 적합성 인증을 주장할 수 없습니다.
- **검증** — [Testing Library 선택자](https://testing-library.com/docs/queries/about/)와 [Playwright 격리](https://playwright.dev/docs/best-practices)를 참고했습니다. [Storybook 접근성 검사](https://storybook.js.org/docs/writing-tests/accessibility-testing)는 실제 실행과 정책을 확인합니다. [Core Web Vitals](https://web.dev/articles/vitals)는 실사용 분포와 로컬 측정을 구분합니다.

## 재현과 판단

[행동 테스트](../tests/test_harness.py)는 임시 Git 저장소에 작은 앱을 만들고 실제 생성기와 생성된 검사기를 실행합니다. [작업 순서](frontend-harness.md)와 함께 아래 조건을 검증하세요.

```sh
python3 -B -m unittest discover -s tests -p test_harness.py -v
node --test skills/jing-harness/assets/harness.test.mjs
```

- 빠졌을 때만 생성하고 기존 파일·삭제 중인 파일·중첩 규칙·사용자 수정을 보존합니다. 같은 저장소에서 재실행해 새 쓰기가 없는지 확인합니다.
- 팀 문서, 공유용 요약, 공용 기본값을 따로 검증합니다. 경로와 문서가 유효하지 않으면 적용 전에 실패해야 합니다.
- 공용 변경이 간접 소비자에 도달하는지 확인합니다. 실행할 테스트가 없는 루트 위임 명령, 브라우저로 확인할 수 없는 경로, 잘못된 기준 커밋을 성공으로 표시하면 회귀입니다.
- 별도 모델 실험을 할 때는 같은 저장소·입력·도구·모델·예산에서 기존 버전과 후보를 번갈아 실행합니다. 완료 행동, 불필요한 쓰기, 실제 검사 누락, 비용과 시간을 따로 기록합니다. 한쪽에만 힌트를 주지 말고 개발에 사용하지 않은 과제를 남깁니다.

## 이번 개정에서 관찰한 실패

| 반복 | 재현한 문제 | 고친 뒤 같은 입력의 결과 |
| --- | --- | --- |
| 초기 12개 | 2개에서 새 폴더와 설정 파일을 추가하는 것만으로 검사를 차단 | 명령·의존 관계와 위치 안내를 분리한 뒤 12개 통과 |
| 24개로 확대 | 첫 커밋 전·정적 사이트·순환 소비자·매니저 불명·부작용을 점검하고 변경 전 영향 조회를 추가 | 24개 통과 |
| 29개로 확대 | 삭제한 파일로 프론트엔드를 판정하거나 괄호가 있는 문서, 루트 소비자, 콘텐츠 Markdown, 검사 공백을 놓침 | 새 5개 실패를 재현한 뒤 전체 29개 통과. 별도의 단독판 링크 누락도 수정 |
| 32개로 확대 | 같은 이름으로 테스트 환경이 바뀌거나 빈 스크립트가 검사로 잡힘. Storybook 중복과 선언 파일 빌드의 범위를 구별하지 못함 | 새 3개 실패를 재현한 뒤 전체 32개 통과 |

독립 실행에서는 문서가 지정된 앱, 하위 지침만 있는 앱, 테스트만 요청한 앱을 따로 확인했습니다. 별도의 앱에서는 전역 스킬을 읽지 않고도 공용 컴포넌트 두 종류와 각 소비자·검사 공백을 찾아냈습니다. 실제 적용 중 드러난 ESLint 전역 변수 오류는 Node 내장 모듈을 명시적으로 가져와 해결했습니다.

[실전 평가 시나리오](harness-evals.md)로 작업을 다시 확인할 수 있습니다. 위 결과는 기능과 안전장치에 대한 표본입니다. 사용자 생산성 배수, 전체 모델의 성공률, 실제 고객 환경의 신뢰도는 측정하지 않았습니다.
