---
name: jing-ot
description: First-run orientation for jing-stack in Codex. Use for jing-stack 설치 직후, OT, 환경 진단, 모드 변경, Claude Code 구독·Playwright·Notion·Slack 연결 점검. Never start feature development from a setup-only request.
---

# jing-stack · OT

**설치 다음 첫 단계.** 사용자 언어로 진행한다. 사용자가 요청한 원래 작업과 이미 정한 선택을 기억하고 다시 묻지 않는다. 이 스킬 경로를 기준으로 `scripts/ot.py`를 찾는다. 진단 대상으로 삼은 저장소 루트에서 실행한다. 아래 `OT`는 그 스크립트의 절대 경로다. Python 3.9+ (`python3`, Windows `py -3`) 표준 라이브러리만 쓴다. 설치되지 않았으면 아래 검사를 수동으로 하고 세션에서만 설정한다.

1. **진단부터**: `python3 -I -B "$OT"` 실행. 자동 설치, 전역 설정 변경, 유료 모델 호출, 문서 조회는 하지 않는다. 기존 선호만 필요하면 `show`를 붙인다. Codex 로그인, Claude Code 구독, Git·Node·gh·OCR·영상 도구, 프로젝트/검증 패키지의 Playwright, MCP 등록을 구분한다. 현재 Codex에 실제 노출된 앱·도구도 비교한다. 키, 원본 인증 출력, 계정 정보, MCP 전체 설정은 표시하지 않는다. `not-listed`는 같은 이름의 CLI 등록이 안 보인다는 뜻이다. 앱이나 다른 이름의 연결까지 없다고 단정하지 않는다. `config-error`는 로그아웃과 다르다. 기존 설정을 고치지 말고 해당 CLI 버전 호환성을 확인한다.
2. **한 번에 선택**: 이번에 가능한 조합을 먼저 말한다. 명시된 선택은 재질문하지 않는다. 예: “Codex만 쓸까요, Claude Code도 함께 쓸까요? 화면 검증이나 Notion·Slack 중 필요한 연결이 있나요? 이번 대화에만 적용할까요, 이 기기의 기본값으로 둘까요?” 답이 없으면 저장·호출하지 않는다. 외부 연결 없이도 로컬 선례 조사 가능.
   - `codex-only`: 현재 Codex가 계획·구현·테스트를 맡는다. 새 읽기 전용 Codex 세션으로 교차 확인할 수 있지만 다른 공급자 검토나 OCR 통과로 표시하지 않는다. Claude 호출 금지.
   - `multi`: Codex가 작업을 조율하고 기본 구현·검증을 맡는다. Claude Code는 설계 대안·별도 구현·검토를 맡을 수 있다. `subscription: true`가 필요하다. 역할별 실행은 [$jing-stack 실행 규칙](../jing-stack/runners.md)을 따른다. 어느 쪽이든 모든 단계 호출 가능. 환경이 없는 단계는 차단 이유를 알린다. 자동 강등·API 결제 전환 금지.
3. **실제 호출은 구분**: [선택 기능 점검](references/checks.md)에서 선택한 항목만 검사한다. 사용자가 구독 연결 테스트를 허용하면 `python3 -I -B "$OT" probe codex --approved` 및 multi일 때만 `python3 -I -B "$OT" probe claude --approved`. 고정된 한 줄만 보내며 프로젝트 자료는 보내지 않는다. 네트워크가 제한되면 계정 문제로 단정하지 말고, 허용한 명령 하나에만 호스트의 실행 승인을 요청한다. 승인받을 수 없으면 중단한다. 실행 중이면 새로 호출하지 말고 기존 프로세스의 종료 상태와 응답을 확인한다. 설치와 로그인만 보고 호출 성공을 주장하지 않는다. 실제 작업의 외부 전달·OCR·게시는 별도다.
4. **선택 저장**: 기본값 저장을 선택한 경우에만 `python3 -I -B "$OT" save multi --use playwright`처럼 실제 선택을 조립한다. `codex-only` 또는 `multi`, 선택별 `--use notion`, `--use slack`, `--use playwright`만 허용한다. 기존 선택 전체를 대체하므로 변경 요청이 없는 항목은 보존한다. `show`로 확인한다. `$CODEX_HOME/jing-stack/preferences.json` (기본 `~/.codex/jing-stack/preferences.json`)은 선호만 보관한다. 기존 손상 파일은 덮어쓰지 않는다. `show`가 null이면 첫 사용이다. 저장은 접근·전송·게시 권한이 아니다.
5. **마무리**: `선택한 방식 / 실제 성공 / 미검증 또는 막힘 / 지금 가능한 일`만 짧게 답한다. 원래 개발 요청이 있으면 같은 대화에서 `$jing-stack`으로 돌아간다. 설치·진단만 요청했으면 여기서 멈춘다.
