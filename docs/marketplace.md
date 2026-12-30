# Jing Stack · 로컬 플러그인

`demo/feature.html`에서 Jing Stack이 실제 서비스의 코드를 고른 근거를 비교하고 **검수 보고서 보기**로 `demo/card-qa.html`을 여세요. `demo/index.html`에는 별도의 모의 리뷰와 PR 실습이 있습니다. 계정 없이 사용할 수 있습니다.

이 압축본은 기존 Codex에서 선택해 설치하는 로컬 카탈로그입니다. 다른 방법으로 동일 스킬을 설치한 환경에서는 중복 등록을 피하세요. 배포 파일을 신뢰할 수 있는 폴더에 풀고 폴더를 유지합니다. 설치 자체에 모델 호출이나 프로젝트 편집은 필요 없습니다.

이 문서와 `plugins/`가 나란히 있는 폴더에서 실행합니다. `codex plugin` 명령이 없는 환경은 일반 ZIP의 `install.py` 방식을 사용하세요.

```sh
codex plugin marketplace add .
codex plugin list --marketplace jing-local --available --json
codex plugin add jing-stack@jing-local
codex plugin list --marketplace jing-local --json
```

목록에서 Jing Stack을 확인한 뒤 새 대화에서 `$jing-ot`를 호출하세요. 설치 프로그램이 제안하는 대화 예시로 시작하거나 아래처럼 요청할 수 있습니다.

```text
$jing-search 현업에서 이 요구를 어떻게 다루는지 호출부부터 테스트까지 확인하고 필요한 부분만 골라 줘.
$jing-harness 지침만 확인해 줘. 기존 하네스가 없으면 어떤 구성이 적합할지 알려 줘.
$jing-ship 지금 변경의 PR 미리보기만 HTML로 보여 줘.
```

플러그인 내부의 `plugins/jing-stack/NOTICE.md`와 각 스킬의 `SKILL.md`에서 출처와 필요한 도구를 확인할 수 있습니다. 화면 녹화처럼 npm 설치가 필요한 기능은 원본 ZIP을 풀어 신뢰하는 별도 경로에서 준비하세요. 플러그인 캐시는 직접 고치지 않습니다.

제거하려면 같은 프로필에서 `codex plugin remove jing-stack@jing-local`을 실행하세요. 다른 플러그인이 이 소스를 쓰지 않을 때 `codex plugin marketplace remove jing-local`로 해당 로컬 소스도 제거할 수 있습니다. 등록 규격은 [OpenAI 플러그인 패키징 문서](https://developers.openai.com/plugins/build/plugins)를 따릅니다.
