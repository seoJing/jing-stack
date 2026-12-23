import { pileOrigin, acceptOnce } from '../../skills/jing-search/examples/baseline.mjs';

const stage = document.querySelector('#stage');
const slots = [...stage.querySelectorAll('.slot')];
const button = document.querySelector('#start');
const skip = document.querySelector('#skip');
const tally = document.querySelector('#tally');
const status = document.querySelector('#result');
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const sample = ['파동', '선', '공전', '점', '개화'];
let receipt;
let run = 0;

function measure() {
  const outer = stage.getBoundingClientRect();
  if (!outer.width || !outer.height) return;
  const boxes = slots.map((el) => el.getBoundingClientRect());
  slots.forEach((slot, i) => {
    const { x, y, angle } = pileOrigin(
      outer,
      boxes[i],
      i,
      slots.length,
      outer.width / stage.offsetWidth,
      outer.height / stage.offsetHeight,
    );
    slot.style.setProperty('--x', x + 'px');
    slot.style.setProperty('--y', y + 'px');
    slot.style.setProperty('--turn', angle * 9 + 'deg');
    slot.style.setProperty('--delay', 430 + 170 * i + 'ms');
  });
}

function finish(token) {
  if (token !== run || stage.dataset.state !== 'running') return;
  stage.dataset.state = 'shown';
  if (document.activeElement === skip) button.focus();
  skip.disabled = true;
  button.setAttribute('aria-disabled', 'false');
  button.querySelector('span').textContent = '다시 보기';
  tally.textContent = `지급 ${receipt.owned.length}장 · 공개 ${receipt.visible.length}장`;
  status.textContent = `${receipt.visible.join(' · ')} 공개 완료. 다시 봐도 지급된 5장은 그대로입니다.`;
}

button.addEventListener('click', () => {
  if (stage.dataset.state === 'running') return;
  const token = ++run;
  receipt = acceptOnce(receipt, sample, (id) => slots.some((s) => s.dataset.id === id));
  tally.textContent = `지급 ${receipt.owned.length}장 · 공개 중`;
  status.textContent = '지급이 끝났습니다. 지금 건너뛰어도 받은 카드가 바뀌지 않습니다.';
  button.setAttribute('aria-disabled', 'true');
  skip.disabled = false;
  stage.dataset.state = 'running';
  if (reduce.matches) return finish(token);
  const animations = stage.getAnimations({ subtree: true });
  Promise.allSettled(animations.map((a) => a.finished)).then(() => finish(token));
});

skip.addEventListener('click', () => finish(run));
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') finish(run);
});
reduce.addEventListener('change', () => {
  if (reduce.matches) finish(run);
});
const choices = [...document.querySelectorAll('[data-select]')];
for (const choice of choices) {
  choice.addEventListener('click', () => {
    for (const item of choices) item.setAttribute('aria-pressed', String(item === choice));
    for (const panel of document.querySelectorAll('[data-panel]'))
      panel.hidden = panel.dataset.panel !== choice.dataset.select;
  });
}
measure();
new ResizeObserver(measure).observe(stage);
