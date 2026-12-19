import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chromium } from 'playwright';
import { renderReview } from './review-report.mjs';

const sample = () => ({ title:'<PDF>', label:'확인용', summary:'설명', decision:'실기기 확인', risk:'실기기 미검증', base:'a', candidate:'b', requirements:[{ id:'R1', title:'미리보기' }], cases:[
  {id:'QA-01', requirement:'R1', title:'자동 확인', environment:'Chrome', method:'에뮬레이션', expected:'페이지 표시', observed:'표시됨', status:'pass', evidence:['E1']},
  {id:'QA-02', requirement:'R1', title:'실기기 확인', environment:'Galaxy', method:'실기기', expected:'페이지 표시', status:'not-run'},
  {id:'QA-03', requirement:'R1', title:'차단 확인', environment:'Safari', method:'실기기', expected:'원본 열림', status:'blocked', observed:'장비 없음'},
  {id:'QA-04', requirement:'R1', title:'실패 확인', environment:'Desktop', method:'자동', expected:'원본 열림', status:'fail', observed:'열리지 않음', evidence:['E1']},
  {id:'QA-05', requirement:'R1', title:'이력 확인', environment:'Desktop', method:'자동', expected:'원본 열림', status:'unknown'},
], evidence:[{id:'E1',title:'실제 기록',base:'a',candidate:'b',note:'로컬 확인',media:[]}] });

test('rejects a pass without evidence and evidence from another candidate', () => {
  const a=sample(); a.cases[0].evidence=[]; assert.throws(() => renderReview(a), /evidence/i);
  const b=sample(); b.evidence[0].candidate='stale'; assert.throws(() => renderReview(b), /candidate/i);
  const c=sample(); c.cases[0].evidence=['missing']; assert.throws(() => renderReview(c), /evidence/i);
  const d=sample(); d.evidence[0].media=[{label:'외부',alt:'외부',src:'https://example.invalid/private.png'}]; assert.throws(() => renderReview(d), /media/i);
});

test('renders safe labels, truthful totals, and direct evidence links', async () => {
  const html=renderReview(sample()); assert.ok(html.includes('&lt;PDF&gt;')); assert.ok(!html.includes('<PDF>'));
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const page=await browser.newPage({viewport:{ width:390, height:844 }}); await page.setContent(html);
    for (const status of ['pass','not-run','blocked','fail','unknown']) {
      assert.equal(await page.locator(`[data-total="${status}"]`).textContent(),'1');
      assert.equal(await page.locator(`tr[data-status="${status}"]`).count(),1);
    }
    const evidenceLink=page.locator('tr[data-status=pass] a[href="#E1"]');
    assert.equal(await evidenceLink.count(),1);
    await evidenceLink.click();
    await page.getByRole('combobox', {name:'QA 상태 필터'}).selectOption('not-run');
    assert.equal(await page.locator('tbody tr:visible').count(),1);
    assert.equal(await page.locator('tbody tr:visible').getAttribute('data-status'),'not-run');
    assert.equal(await page.locator('#E1').count(),1);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
  } finally { await browser.close(); }
});