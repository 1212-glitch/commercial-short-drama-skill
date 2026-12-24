import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'write-short-drama/scripts/drama.py'

class DramaCheck(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()) / 'p'
        self.run_cmd('new', str(self.d), '测试', '--count', '1', '--seconds', '10')
        dev = ''.join(f'# {h}\n姑娘与沈姨\n' for h in ('项目与世界','人物小传','人物关系','故事大纲'))
        self.write('开发.md', dev)
        self.write('报告.md', ''.join(f'# {h}\n内容\n' for h in ('总体结论','创意与修订','观众与剧作','制作与风险','未决事项')))
        self.write('大纲.txt', '1|开门|姑娘开伞，只能当众对质。')
        self.write('承诺.txt', '车费|1-1|1-1|她退了奖金')
        self.write('逐集.txt', '1|5|建立首问|拿到实据|伞在她手里|读过一遍')
        self.write('复盘.txt', '1|核对过衔接|完成阶段目标')

    def tearDown(self):
        shutil.rmtree(self.d.parent)

    def write(self, name, text):
        (self.d / name).write_text(text, encoding='utf-8')

    def run_cmd(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding='utf-8')

    def check(self, extra='', cmd='check'):
        self.write('episodes/001.md', '\n'.join(['第1集《开门》', '1-1 伞铺 内 日', '△【场景】窄柜台贴着敞开的临街窗。',
            '△ 姑娘按住伞的卡扣。', '姑娘：这把一开，整条街都听得见。', '沈姨：那你也得开。', extra]))
        return self.run_cmd(cmd, str(self.d))

    def test_accepted(self):
        for line in ('', '姑娘：……', '姑娘：这种细节此处省略不了。'):
            with self.subTest(line=line):
                r = self.check(line); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_rejected(self):
        for line in ('姑娘突然冲出门外大喊：别走', '【旁白】多年以后她仍记得。', '（此处省略两场）', '姑娘：此处省略'):
            with self.subTest(line=line):
                r = self.check(line); self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_markdown_rule_and_export(self):
        with (self.d / '开发.md').open('a', encoding='utf-8') as f:
            f.write('---\n')
        r = self.check(cmd='export'); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

if __name__ == '__main__':
    unittest.main()
