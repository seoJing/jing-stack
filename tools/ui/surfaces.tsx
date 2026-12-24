import * as React from 'react';
import { renderToStaticMarkup as render } from 'react-dom/server';
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Bold,
  Heading2,
  Italic,
  Link2,
  List,
  Quote,
  Download,
  Check,
  ChevronDown,
  CircleDashed,
  CirclePause,
  CircleX,
  CodeXml,
  Copy,
  FileDiff,
  GitPullRequest,
  ListCheck,
  MonitorOff,
  Moon,
  NotebookPen,
  Sun,
  X,
  ZoomIn,
} from 'lucide-react';
import { Badge } from './components/badge';
import { Button } from './components/button';
import { Card, CardContent, CardHeader, CardTitle } from './components/card';
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemSeparator,
  ItemTitle,
} from './components/item';
import { NativeSelect, NativeSelectOption } from './components/native-select';
import { Separator } from './components/separator';

const examples = [
  ['study.html', '코드 선례', '세 프로젝트의 호출부와 구현, 테스트에서 적용할 부분을 고릅니다.', BookOpen],
  ['qa-1.html', '최초 검수', '처음 통과한 두 검사에 어떤 입력이 빠졌는지 살펴봅니다.', ListCheck],
  ['qa-2.html', '수정 후 검수', '같은 입력에서 결과가 달라진 회귀 검사를 확인합니다.', FileDiff],
  ['pr.html', 'PR 미리보기', '게시할 내용과 Markdown 원문을 비교합니다.', GitPullRequest],
  ['blog.html', '개발 블로그', '처음 판단이 바뀐 이유를 독자와 함께 풀어 봅니다.', NotebookPen],
] as const;

export function Brand() {
  return (
    <span className="inline-flex items-center gap-2 text-[15px] font-semibold tracking-tight">
      <svg aria-hidden="true" width="25" height="25" viewBox="0 0 128 128" className="text-primary">
        <rect width="128" height="128" rx="31" fill="currentColor" />
        <path
          d="M33 33h62 M33 56h28 M86 56v18a27 27 0 0 1-52 10"
          fill="none"
          className="text-primary-foreground"
          stroke="currentColor"
          strokeLinecap="round"
          strokeWidth="13"
        />
      </svg>
      Jing Stack
    </span>
  );
}

function Workshop() {
  return (
    <div className="mx-auto max-w-3xl px-5 sm:px-8">
      <header className="flex items-center justify-between gap-3 py-5">
        <Brand />
        <Badge variant="outline" className="gap-1.5 rounded-md py-1 font-normal text-muted-foreground">
          <MonitorOff aria-hidden />
          오프라인 실습
        </Badge>
      </header>
      <Separator />
      <main>
        <aside className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-3">
          <div>
            <p className="text-sm font-medium">Jing Stack이 3D 카드 연출을 만드는 과정</p>
            <p className="mt-1 text-sm text-muted-foreground">
              서비스 탐색부터 코드 선택과 검수 보고서까지 살펴보세요.
            </p>
          </div>
          <Button asChild variant="outline" size="sm">
            <a href="feature.html">
              카드 실습 <ArrowRight aria-hidden />
            </a>
          </Button>
        </aside>
        <section className="pt-10 pb-8 sm:pt-14">
          <h1 className="text-[28px] leading-tight font-semibold tracking-[-0.04em] text-balance sm:text-4xl">
            같은 패치를 다시 보내도 될까요?
          </h1>
          <p className="mt-3 max-w-[41em] text-[15px] leading-7 text-muted-foreground">
            리뷰 기회는 세 번입니다. 첫 검토를 마친 뒤 코드를 한 줄도 고치지 않고 다시 요청했어요. 이때도 검토
            기회를 써야 할까요?
          </p>
          <Card className="mt-6 gap-0 overflow-hidden rounded-lg py-0 shadow-none">
            <CardHeader className="flex items-center justify-between border-b px-4 py-3 [.border-b]:pb-3 sm:px-5">
              <CardTitle className="flex items-center gap-2 font-mono text-[13px] font-medium">
                <CodeXml aria-hidden className="size-4 text-muted-foreground" />
                policy.py
              </CardTitle>
              <span className="text-xs text-muted-foreground">첫 구현</span>
            </CardHeader>
            <CardContent className="px-0">
              <pre className="bg-muted/50 px-4 py-5 text-[13px] leading-6 whitespace-pre-wrap sm:px-5 sm:text-sm">
                <code>
                  {
                    'def can_retry(previous, current,\n              attempts, limit):\n    return attempts < limit\n\n'
                  }
                  <span className="font-medium text-primary">{"can_retry('A', 'A', 1, 3)"}</span>
                </code>
              </pre>
              <details className="group border-t px-4 py-3 sm:px-5">
                <Button asChild size="sm" className="list-none [&::-webkit-details-marker]:hidden">
                  <summary>
                    <span className="group-open:hidden">실행 결과 확인</span>
                    <span className="hidden group-open:inline">풀이 접기</span>
                    <ChevronDown aria-hidden className="group-open:rotate-180" />
                  </summary>
                </Button>
                <div className="pt-4 pb-2 text-sm leading-6">
                  <p>
                    첫 구현은 <code>True</code>를 반환합니다. 남은 횟수만 확인하기 때문입니다. 직전 변경과
                    비교하도록 고친 뒤에는 같은 입력이 <code>False</code>가 됐습니다.
                  </p>
                  <p className="mt-2 text-muted-foreground">
                    A → B → A는 어떨까요? 실습의 함수는 바로 앞의 B만 봅니다. 실제 검토 게이트는 첫 번째 A도
                    기억해 다시 보내지 않습니다.
                  </p>
                </div>
              </details>
            </CardContent>
          </Card>
        </section>
        <section aria-labelledby="artifacts">
          <h2 id="artifacts" className="mb-2 text-lg font-semibold tracking-tight">
            작업 결과
          </h2>
          <ItemGroup>
            {examples.map(([path, title, description, Icon], index) => (
              <React.Fragment key={path}>
                {index > 0 && <ItemSeparator />}
                <div role="listitem">
                  <Item asChild className="-mx-3 flex-nowrap gap-3 px-3 py-4 hover:bg-muted">
                    <a href={path}>
                      <ItemMedia className="pt-0.5 text-muted-foreground">
                        <Icon size={19} strokeWidth={1.7} aria-hidden />
                      </ItemMedia>
                      <ItemContent className="min-w-0 gap-1">
                        <ItemTitle className="text-[15px] font-semibold">{title}</ItemTitle>
                        <ItemDescription className="line-clamp-none text-pretty">
                          {description}
                        </ItemDescription>
                      </ItemContent>
                      <ItemActions>
                        <ArrowRight aria-hidden className="size-4 text-muted-foreground" />
                      </ItemActions>
                    </a>
                  </Item>
                </div>
              </React.Fragment>
            ))}
          </ItemGroup>
        </section>
      </main>
      <footer className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t pt-5 pb-10 text-xs text-muted-foreground">
        <span>모의 리뷰를 사용했습니다. 외부 전송과 게시가 없습니다.</span>
        <div className="flex items-center gap-4">
          <a href="body.md" className="inline-flex items-center gap-1">
            PR 원문
            <ArrowUpRight className="size-3" aria-hidden />
          </a>
          <a href="blog.md" className="inline-flex items-center gap-1">
            글 원문
            <ArrowUpRight className="size-3" aria-hidden />
          </a>
        </div>
      </footer>
    </div>
  );
}

const slot = '%%JING_CONTENT%%';
const shared = {
  brand: <Brand />,
  panel: <Card className="gap-0 rounded-lg p-4 shadow-none sm:p-5">{slot}</Card>,
  frame: <Card className="gap-0 overflow-hidden rounded-lg py-0 shadow-none">{slot}</Card>,
  metric: (
    <Badge variant="outline" className="gap-1.5 rounded-md py-1 font-normal">
      {slot}
    </Badge>
  ),
  status: (
    <Badge variant="secondary" className="rounded-md px-2 py-1">
      {slot}
    </Badge>
  ),
  accent: <Badge className="rounded-md px-2 py-1">{slot}</Badge>,
  author: (
    <Badge variant="outline" className="ml-auto text-muted-foreground">
      Author
    </Badge>
  ),
  theme: (
    <Button type="button" variant="outline" size="sm" id="theme" aria-pressed="false">
      <Moon aria-hidden className="dark:hidden" />
      <Sun aria-hidden className="hidden dark:block" />
      <span>어둡게</span>
    </Button>
  ),
  format: (
    <div className="format" role="group" aria-label="Markdown 서식">
      {([
        ['heading', '소제목', Heading2], ['bold', '굵게', Bold], ['italic', '기울임', Italic],
        ['quote', '인용', Quote], ['code', '코드', CodeXml], ['link', '링크', Link2],
        ['list', '글머리 기호', List], ['task', '체크리스트', ListCheck],
      ] as const).map(([key, label, Icon]) => (
        <Button key={key} type="button" variant="ghost" size="sm" data-format={key} aria-label={label} title={label}>
          <Icon aria-hidden />
        </Button>
      ))}
    </div>
  ),
  saveDraft: (
    <Button type="button" variant="outline" size="sm" id="save" disabled>
      <Download aria-hidden />
      <span>수정본 다운로드</span>
    </Button>
  ),
  copy: (
    <Button type="button" variant="outline" size="sm" id="copy">
      <Copy aria-hidden />
      본문 복사
    </Button>
  ),
  viewImage: (
    <Button type="button" variant="ghost" size="sm" aria-haspopup="dialog" className="text-xs">
      <ZoomIn aria-hidden />
      원본 보기
    </Button>
  ),
  closeImage: (
    <Button type="button" variant="outline" size="sm">
      <X aria-hidden />
      닫기
    </Button>
  ),
  filter: (
    <NativeSelect size="sm" aria-label="QA 상태 필터" defaultValue="all">
      <NativeSelectOption value="all">전체</NativeSelectOption>
      {slot}
    </NativeSelect>
  ),
  pass: <Check aria-hidden />,
  fail: <CircleX aria-hidden />,
  blocked: <CirclePause aria-hidden />,
  'not-run': <CircleDashed aria-hidden />,
  unknown: <CircleDashed aria-hidden />,
};
export const parts = Object.fromEntries(
  Object.entries(shared).map(([name, component]) => [name, render(component)]),
);
export const workshop = render(<Workshop />);
