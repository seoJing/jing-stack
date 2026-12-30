# 참고 자료의 역할

사용자 지시·프로젝트 규칙을 우선한다. 아래 자료는 [고정한 원본](../upstreams.json) 중 필요한 부분만 참고한다. 다른 호스트의 명령을 그대로 실행하거나 권한·설치·게시 정책을 물려받지 않는다. 각 파일은 자동 등록되는 스킬이 아니다.

| 요청 | 참고 가이드 | 적용 기준 |
|---|---|---|
| 범위 다듬기 | [sharpen](../upstream/pstack/pstack/skills/sharpen/GUIDE.md) | 기능을 늘리지 않고 판단할 조건을 찾는다. |
| 설명 다듬기 | [unslop](../upstream/pstack/pstack/skills/unslop/GUIDE.md) | 글의 군더더기를 덜어낸다. 코드 간소화는 본문의 실제 사용 기준을 따른다. |
| 진행 요약 | [ketchup](../upstream/pstack/pstack/skills/ketchup/GUIDE.md) | 바뀐 점과 사용자가 결정할 일을 나눈다. |
| 영상 요약 | [ketchup-video](../upstream/pstack/pstack/skills/ketchup-video/GUIDE.md) | 요청 시에만. 설명용 영상은 실제 UI 검증 녹화와 구분한다. |
| 학습 | [teach](../upstream/pstack/pstack/skills/teach/GUIDE.md), [how](../upstream/pstack/pstack/skills/how/GUIDE.md), [why](../upstream/pstack/pstack/skills/why/GUIDE.md) | 실제 호출 흐름과 선택의 이유를 연결한다. |
| 구현·검증 | [coding-standards](../upstream/ecc/skills/coding-standards/GUIDE.md), [verification-loop](../upstream/ecc/skills/verification-loop/GUIDE.md) | 팀이 정한 도구·검사·커버리지 기준을 적용한다. 참고 자료의 자체 수치나 단계 번호를 프로젝트에 옮기지 않는다. 실제 실행과 캐시, 검증 대상 환경을 나눈다. |
