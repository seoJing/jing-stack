import * as React from 'react';
import { renderToStaticMarkup as render } from 'react-dom/server';
import { ArrowLeft, ArrowRight, ArrowUpRight, ChevronDown, Layers, Play, SkipForward } from 'lucide-react';
import { Brand } from './surfaces';
import { Badge } from './components/badge';
import { Button } from './components/button';
import { Card, CardHeader, CardTitle, CardContent } from './components/card';
import { Separator } from './components/separator';
import origin from '../../skills/jing-search/examples/origin.verified.json';
import reveal from '../../skills/jing-search/examples/reveal.verified.json';
import pool from '../../skills/jing-search/examples/pool.verified.json';

const source = origin.sources[0];
const link = `https://github.com/${source.repo}/blob/${source.revision}`;
const choices = [
  {
    study: origin,
    name: '시작 위치',
    title: '한 점에서 출발하기',
    lines: ['진입 훅', '중심 좌표 차이'],
    body: '카드 중심에서 부모 중심까지의 거리를 구하는 함수 14줄을 골랐습니다. 양쪽 카드가 대칭을 이루도록 각도를 조정했습니다.',
  },
  {
    study: reveal,
    name: '공개 연출',
    title: '한 묶음만 펼치기',
    lines: ['공개할 카드', '진입 훅', '이동', '회전'],
    body: '화면에는 다음 묶음으로 넘기는 코드가 있습니다. 여기서는 호출부가 한 묶음만 넘기므로 다음 버튼을 만들지 않았습니다.',
  },
  {
    study: pool,
    name: '지급 처리',
    title: '먼저 지급하고 나중에 보여 주기',
    lines: ['요청 수량 검사', '카드 배정', '클라이언트 전달'],
    body: '원본 서버는 전체 결과를 기록한 뒤 전송합니다. 이 예제는 고정된 한 묶음을 메모리에 한 번만 저장합니다. 다시 보기는 화면만 바꿉니다.',
  },
];

function Print({ pattern }: { pattern: number }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 100 100" fill="none" stroke="currentColor" strokeWidth="1.25">
      {pattern === 0 &&
        Array.from({ length: 13 }, (_, i) => (
          <path key={i} d={`M6 ${28 + i * 3.8} C32 ${1 + i * 3.8}, 62 ${62 + i * 3.8}, 94 ${28 + i * 3.8}`} />
        ))}
      {pattern === 1 &&
        Array.from({ length: 12 }, (_, i) => (
          <ellipse key={i} cx="50" cy="50" rx="41" ry="17" transform={`rotate(${i * 15} 50 50)`} />
        ))}
      {pattern === 2 &&
        Array.from({ length: 16 }, (_, i) => (
          <ellipse key={i} cx="50" cy="30" rx="10" ry="22" transform={`rotate(${i * 22.5} 50 50)`} />
        ))}
      {pattern === 3 &&
        Array.from({ length: 12 }, (_, i) => (
          <rect
            key={i}
            x={17 + i * 1.9}
            y={17 + i * 1.9}
            width={66 - i * 3.8}
            height={66 - i * 3.8}
            rx={3}
            transform={`rotate(${i * 5} 50 50)`}
          />
        ))}
    </svg>
  );
}

function Stage() {
  return (
    <Card className="min-w-0 gap-0 rounded-xl py-0 shadow-none">
      <CardHeader className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3 [.border-b]:pb-3 sm:px-5">
        <CardTitle className="inline-flex items-center gap-2 text-sm font-medium">
          <Layers className="size-4 text-primary" aria-hidden /> 카드 공개
        </CardTitle>
        <Badge variant="secondary" className="rounded-md font-normal">
          고정된 결과 1개
        </Badge>
      </CardHeader>
      <CardContent className="p-0">
        <div id="stage" className="stage" data-state="ready" aria-hidden="true">
          {['파동', '공전', '개화'].map((name, i) => (
            <div key={name} className="slot" data-id={name}>
              <div className="move">
                <div className="turn">
                  <div className="face front">
                    <span>0{i + 1}</span>
                    <Print pattern={i} />
                    <b>{name}</b>
                  </div>
                  <div className="face back">
                    <Print pattern={3} />
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
        <div className="border-t px-4 pt-4 pb-5 sm:px-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-sm font-medium tabular-nums" id="tally">
              지급 0장 · 공개 0장
            </span>
            <div className="flex items-center gap-2">
              <Button id="skip" type="button" variant="outline" size="sm" disabled>
                <SkipForward aria-hidden /> 건너뛰기
              </Button>
              <Button id="start" type="button" size="sm">
                <Play aria-hidden />
                <span>공개하기</span>
              </Button>
            </div>
          </div>
          <p id="result" className="mt-3 text-sm leading-6 text-muted-foreground" role="status">
            카드 5장 중 강조할 3장만 펼칩니다. 공개 중에 건너뛰어 보세요.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

function Analysis() {
  return (
    <section aria-label="기능 선택" className="min-w-0">
      <div role="group" aria-label="분석할 부분" className="flex gap-1 rounded-lg bg-muted p-1">
        {choices.map(({ study, name }) => (
          <Button
            key={name}
            type="button"
            variant="ghost"
            size="sm"
            className="min-w-0 flex-1 px-1 text-muted-foreground aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-xs"
            data-select={study.sources[0].product.focus}
            aria-pressed={study === reveal}
          >
            {name}
          </Button>
        ))}
      </div>
      {choices.map(({ study, title, lines, body }) => {
        const { anchors, product } = study.sources[0];
        const { focus, files, bytes, omitted } = product;
        return (
          <div key={focus} data-panel={focus} hidden={study !== reveal}>
            <h2 className="mt-5 text-lg font-semibold tracking-tight">{title}</h2>
            <div className="mt-2 flex flex-wrap items-center gap-x-1.5 gap-y-2 text-xs text-primary">
              {lines.map((s, i) => (
                <React.Fragment key={s}>
                  {i > 0 && <ArrowRight className="size-3" aria-hidden />}
                  {s}
                </React.Fragment>
              ))}
            </div>
            <p className="mt-4 text-sm leading-6 text-muted-foreground">{body}</p>
            <dl className="mt-4 grid grid-cols-2 gap-3 border-t pt-4 text-xs text-muted-foreground">
              <div>
                <dt>선택한 구간</dt>
                <dd className="mt-1 text-sm font-medium text-foreground">
                  {anchors.length}개 사용 · {omitted.nodes}개 제외
                </dd>
              </div>
              <div>
                <dt>출처와 라이선스 포함</dt>
                <dd className="mt-1 text-sm font-medium text-foreground">
                  {files}개 파일 · {bytes.toLocaleString('en-US')} B
                </dd>
              </div>
            </dl>
            <Button asChild size="sm" variant="link" className="mt-3 px-0">
              <a href={focus + '.html'}>
                근거와 제외한 범위 보기 <ArrowRight aria-hidden />
              </a>
            </Button>
          </div>
        );
      })}
    </section>
  );
}

export function feature(code: string, license: string) {
  return render(
    <div className="mx-auto max-w-5xl px-5 sm:px-8">
      <header className="flex items-center justify-between gap-3 py-5">
        <Brand />
        <Button size="sm" variant="ghost" asChild>
          <a href="index.html">
            <ArrowLeft aria-hidden />
            실습 목록
          </a>
        </Button>
      </header>
      <Separator />
      <main>
        <div className="pt-9 pb-7 sm:pt-12 sm:pb-8">
          <p className="flex flex-wrap items-center gap-2 text-xs font-medium text-muted-foreground">
            <Badge variant="outline" className="rounded-md font-normal text-primary">
              $jing-stack
            </Badge>
            서비스 탐색 → 구현 범위 결정 → 검수
          </p>
          <h1 className="mt-4 text-[27px] leading-tight font-semibold tracking-[-0.04em] text-balance sm:text-4xl">
            3D 카드 연출에 필요한 코드 고르기
          </h1>
          <p className="mt-3 text-[15px] leading-7 text-muted-foreground">
            “카드가 가운데에서 퍼지며 뒤집히게 해 줘.” 이 요청에서 출발해 두 서비스를 찾고, Draftmancer의 좌표
            계산 14줄을 골랐습니다.
          </p>
        </div>
        <div className="grid items-start gap-7 lg:grid-cols-[1.3fr_1fr] lg:gap-9">
          <Stage />
          <Analysis />
        </div>
        <aside className="mt-7 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-muted px-4 py-4 sm:px-5">
          <div className="max-w-[43em] text-sm">
            <p className="font-medium">$jing-search · Pack Forge에서 확인한 동작</p>
            <p className="mt-1 leading-6 text-muted-foreground">
              팩을 여는 코드와 다음 장을 보여 주는 코드가 분리돼 있어, 실습도 결과를 먼저 확정합니다.
            </p>
          </div>
          <Button asChild size="sm" variant="outline">
            <a href="draw.html">
              관찰과 코드 보기 <ArrowRight aria-hidden />
            </a>
          </Button>
        </aside>
        <aside className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-4 sm:px-5">
          <div className="max-w-[43em] text-sm">
            <p className="font-medium">$jing-verify · $jing-evidence</p>
            <p className="mt-1 leading-6 text-muted-foreground">
              카드의 출발 위치와 공개 순서, 건너뛰기와 다시 보기를 실제로 검사했습니다.
            </p>
          </div>
          <Button asChild size="sm" variant="outline">
            <a href="card-qa.html">
              검수 보고서 보기 <ArrowRight aria-hidden />
            </a>
          </Button>
        </aside>
        <div className="mt-6 border-t text-sm">
          <details className="group border-b py-4">
            <summary className="flex list-none items-center justify-between gap-3 font-medium">
              $jing-build · 원본 함수와 실습 코드 비교{' '}
              <ChevronDown className="size-4 group-open:rotate-180" aria-hidden />
            </summary>
            <p className="mt-3 max-w-[48em] leading-6 text-muted-foreground">
              <a href={link + '/client/src/helper.ts#L215-L228'} rel="noreferrer noopener" target="_blank">
                Draftmancer {source.revision.slice(0, 8)} 원본 함수 ↗
              </a>
              에서 중심 좌표 계산을 옮겼습니다. 화면 크기 보정과 같은 결과를 다시 받았을 때의 처리는 실습에서
              추가했습니다.
            </p>
            <pre
              className="mt-4 max-w-full overflow-auto rounded-lg bg-muted p-4 text-xs leading-5"
              tabIndex={0}
            >
              <code>{code.trim()}</code>
            </pre>
          </details>
          <details className="group border-b py-4">
            <summary className="flex list-none items-center justify-between gap-3 font-medium">
              출처와 사용 조건 <ChevronDown className="size-4 group-open:rotate-180" aria-hidden />
            </summary>
            <p className="mt-3 leading-6 text-muted-foreground">
              ‘pack opening simulator’와 ‘mtg draft simulator’로 찾은 후보 중
              <a
                href={source.product.url}
                target="_blank"
                rel="noreferrer noopener"
                className="mx-1 inline-flex items-center gap-0.5"
              >
                Draftmancer <ArrowUpRight className="size-3" aria-hidden />
              </a>
              의 공개 소스를 읽었습니다. 현재 운영 버전과의 일치는 확인하지 않았습니다. 예시 그림은 실습용으로
              제작했습니다.
            </p>
            <pre className="mt-4 text-xs leading-5 whitespace-pre-wrap text-muted-foreground">
              {license.trim()}
            </pre>
          </details>
        </div>
      </main>
      <footer className="pt-5 pb-9 text-xs leading-5 text-muted-foreground">
        오프라인 예제 · 소스와 동작을 비교하는 실습입니다. 추첨, 결제, 서버 저장은 없습니다.
      </footer>
    </div>,
  );
}
