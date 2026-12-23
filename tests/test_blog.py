from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

CLI = Path(__file__).resolve().parents[1] / 'skills/jing-blog/scripts/voice.py'


class VoiceTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.article = self.root / 'only-mine.html'
        self.article.write_text(
            """
          <main><nav>로그인</nav><article>다른 글</article>
          <div data-article-content="true"><h2>질문 1. 어제는 어땠을까요?</h2>
          <p>오늘은 제가 그동안 오래 고민한 분기점을 설명할게요. 정말 그렇게 했나요?</p>
          <template id="P:a"></template><div data-presentation-skip="true"><p>무관한 글</p></div>
          </div></main>
          <div hidden id="S:a"><p>작은 화면이 잘려서 직접 크기를 비교했습니다. 원인은 상위 영역에 있었습니다.</p>
          <pre><code>privateSource()</code></pre><h3>질문 의도</h3></div>
          <div hidden id="S:b"><p>다른 글의 목록이 여기에 표시됩니다.</p></div>
          <script>throw Error('no execution')</script>""",
            encoding='utf-8',
        )
        self.profile = self.root / 'voice.json'
        self.md = self.root / 'review.md'
        self.md.write_text(
            """# 구현 이야기

## 기능이 꼭 필요할까요?

처음에는 확인 버튼 하나만 넣으면 충분하다고 생각했어요. 코드가 바뀌면 어떻게 해야 할까요?

~~~python
print('privateSource()')
~~~

실행 전후로 비교하면 판별할 수 있습니다. 이렇게 해서 바뀐 경우에만 검증했어요.
""",
            encoding='utf-8',
        )

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, '-I', '-B', CLI, *args], cwd=self.root, capture_output=True, text=True
        )

    def test_streamed_article_and_markdown_only_store_statistics(self):
        run = self.invoke('profile', self.article, self.md, '--out', self.profile)
        self.assertEqual(run.returncode, 0, run.stderr)
        data = json.loads(self.profile.read_text())
        self.assertEqual(len(data['samples']), 2)
        self.assertNotIn('privateSource', self.profile.read_text())
        self.assertNotIn('작은 화면', self.profile.read_text())
        self.assertNotIn(self.article.name, self.profile.read_text())
        for sample in data['samples']:
            self.assertEqual(sample['paragraphs'], 2)
            self.assertEqual(sample['codeBlocks'], 1)
            self.assertGreaterEqual(sample['questions'], 1)
            self.assertGreater(sample['formal'], 0)
            self.assertGreater(sample['conversational'], 0)
        self.assertEqual(data['samples'][0]['intentionHeadings'], 1)
        self.assertNotEqual(self.invoke('profile', self.md, '--out', self.profile).returncode, 0)
        check = self.invoke('compare', self.profile, self.md)
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(json.loads(check.stdout)['draft'], data['samples'][1])
        self.assertNotIn('privateSource', check.stdout)

    def test_missing_fragment_or_no_article_never_uses_navigation(self):
        for html in [
            '<nav>navigation</nav>',
            '<article><p>짧은 글</p></article>',
            self.article.read_text().replace('id="S:a"', 'id="S:missing"'),
        ]:
            self.article.write_text(html, encoding='utf-8')
            run = self.invoke('profile', self.article, '--out', self.profile)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(self.profile.exists())

    def test_visible_link_labels_and_nested_examples_do_not_inflate_voice_length(self):
        original = self.md.read_text()
        expected = json.loads(self.invoke('profile', self.md).stdout)['samples']
        linked = original.replace('확인 버튼', '[확인 버튼](https://example.test/' + 'x' * 200 + ')')
        self.md.write_text(
            linked.replace('~~~python', '~~~~md\n~~~python').replace('~~~\n\n실행', '~~~\n~~~~\n\n실행')
        )
        self.assertEqual(json.loads(self.invoke('profile', self.md).stdout)['samples'], expected)

    def test_rejects_a_synthetic_sample_duplicate(self):
        self.assertNotEqual(self.invoke('profile', self.md, self.md, '--out', self.profile).returncode, 0)
        self.assertFalse(self.profile.exists())
