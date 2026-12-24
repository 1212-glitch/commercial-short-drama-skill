"""Build, audit and compile a short-drama project. Requires Python 3.9+, python-docx for export."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import zipfile

DEV = ['项目与世界','人物小传','人物关系','故事大纲']
REP = ['总体结论','创意与修订','观众与剧作','制作与风险','未决事项']
STUB = re.compile(r'^(?:略|同上|待补|待填|待写|未写|示例|占位|省略|[.…—\-\s]+)$|\bTODO\b',re.I)
# 占位语只在整行或括号内出现时拦截，避免误伤正常台词
PHRASE = r'(?:此处省略|后续雷同|以下省略|待补充正文|其余.{0,5}类推)'
PLACEHOLDER = re.compile(r'^(?:△\s*)?'+PHRASE+r'.{0,10}$|[（(【\[]\s*'+PHRASE)
RULE = re.compile(r'^(?:-{3,}|\*{3,}|_{3,})$')
VOICE_TAG = re.compile(r'^【(?:旁白|画外音|内心独白|OS|VO)】',re.I)
ACTION_LIKE = re.compile(r'[，,。！？!?]|(?:说|喊|道|叫|问|吼)$')
PAUSE = re.compile(r'^[….。！？!?—]+$')
HEAD = re.compile(r'^第0*(\d+)集\s*《(.+)》$')
SCENE = re.compile(r'^(\d+)-(\d+)\s+(.+?)\s+(内外|内|外)(?:景)?\s+(.+)$')
SETTING = '△【场景】'
EMPTY_SETTING = {'同上','同前','同前场','同上场','同上一场','同上集','略','省略','待补','待补充','待填写','待写','待定','场景描述','空镜','此处填写场景描述'}

def valid_setting(line, location):
    if not line.startswith(SETTING):
        return False
    body=line[len(SETTING):].strip()
    words=normalized(body)
    return bool(words and words not in EMPTY_SETTING and words!=normalized(location)
                and not STUB.search(body) and SETTING not in body)

LINE = re.compile(r'^([^：:（(]{1,32}?)(?:[（(]([^）)]*)[）)])?[：:]\s*(.+)$')
SAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')

def read(p):
    return p.read_text(encoding='utf-8-sig').strip() if p.is_file() else ''

def positive(x, zero=False):
    n=float(x)
    if not math.isfinite(n) or n<0 or (not zero and n==0):
        raise ValueError(f'数值无效 {x}')
    return n

def normalized(x):
    return re.sub(r'[\W_]+','',x).casefold()

def new(a):
    root=a.path
    name=a.title.strip().strip('《》')
    if not name or SAFE.search(name) or a.count<1 or a.seconds<1:
        raise ValueError('请核对项目名和集数、时长正整数')
    root.mkdir(parents=True,exist_ok=True)
    if any(root.iterdir()):
        raise ValueError('目录非空，请先查看 status 或改用新工作目录')
    config={'title':name,'count':a.count,'seconds':a.seconds,'cap':a.cap,'cps':4.0}
    (root/'project.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf8')
    (root/'episodes').mkdir()
    for name in ('开发.md','报告.md','进度.md','大纲.txt','逐集.txt','复盘.txt','承诺.txt'):
        (root/name).touch()
    print(root,config)

class Project:
    def __init__(self,root):
        self.root=root
        c=json.loads((root/'project.json').read_text(encoding='utf-8-sig'))
        self.title=c['title']
        self.n=int(c['count'])
        self.sec=int(c['seconds'])
        self.cap=c.get('cap',False)
        self.cps=positive(c['cps'])
        if self.n<1 or self.sec<1 or not self.title.strip() or SAFE.search(self.title):
            raise ValueError('项目配置错误')
        self.err=[]; self.warn=[]
        self.scripts={}; self.times={}; self.places=Counter(); self.cast={}
        self.scenes={}; self.bybody={}; self.heads={}; self.tails={}
        self.fingerprints={}; self.cuts={}

    def ep(self,i):
        return self.root/'episodes'/f'{i:03d}.md'

    def status(self):
        saved=[i for i in range(1,self.n+1) if read(self.ep(i))]
        print(f'《{self.title}》 {self.n}集 × {self.sec}秒  已存正文文件 {len(saved)} 集，未代表通过复审')
        print('首个缺正文的集数',next((i for i in range(1,self.n+1) if i not in saved),'无'))
        for f in sorted(self.root.glob('*.txt')):
            print(f.name,len(read(f).splitlines()),'行')
        print(read(self.root/'进度.md')[-1200:])

    def prose(self,name,heads):
        raw=read(self.root/name)
        for h in heads:
            section=re.search(r'^# +'+re.escape(h)+r'[ \t]*\n(.*?)(?=^# |\Z)',raw,re.M|re.S)
            if not section or not re.sub(r'^#+.*','',section.group(1),flags=re.M).strip():
                self.err.append(f'{name} 缺标题或内容 # {h}')
        if any(STUB.search(t) or PLACEHOLDER.search(t) for t in map(str.strip,raw.splitlines()) if t and not RULE.match(t)):
            self.err.append(name+' 有占位内容')
        return raw

    def table(self,f,cols,wanted=None,upto=None):
        data={} if wanted is not None else []
        widths=(cols,) if isinstance(cols,int) else cols
        for j,l in enumerate(read(self.root/f).splitlines(),1):
            if not l.strip(): continue
            row=[t.strip() for t in re.split('[|｜]',l)]
            if len(row) not in widths or any(not t or (STUB.search(t) and not(f=='复盘.txt' and k==2 and t=='-')) for k,t in enumerate(row)):
                self.err.append(f'{f} 行{j} 应有 {widths[0]} 栏有效内容，请查分隔符或占位文本')
                continue
            if wanted is None:
                data.append(row); continue
            try:
                i=int(row[0])
            except ValueError:
                self.err.append(f'{f} 行{j} 缺数字编号');continue
            if not 1<=i<=self.n:
                self.err.append(f'{f} 集号越界 {i}');continue
            if upto and i>upto: continue
            if i in data or i not in wanted:
                self.err.append(f'{f} 编号重复或不在预期范围 {i}');continue
            data[i]=row[1:]
        if wanted is not None:
            absent=sorted(set(wanted)-set(data))
            if absent:self.err.append(f'{f} 缺记录 {absent}')
        elif not data:self.err.append(f'{f} 至少写入一项实际承诺')
        return data

    def duplicate(self,seen,x,i,kind,hard=False):
        key=normalized(x)
        if not key: return
        if key in seen:
            (self.err if hard else self.warn).append(f'第{seen[key]}与{i}集{kind}相同，请复核')
        else:seen[key]=i

    def similarity(self,i,units):
        # Character shingles survive small edits, renumbering and speaker changes.
        body=re.sub(r'\d+','#',normalized(''.join(units)))
        if len(body)<32:return
        grams={body[j:j+6] for j in range(len(body)-5)}
        if not grams:return
        best=0; other=0
        for ep,old in self.fingerprints.items():
            shared=len(grams & old)
            score=2*shared/(len(grams)+len(old))
            if score>best:best=score;other=ep
        if best>=.58:
            self.warn.append(f'第{other}与{i}集动作对白文字高度相似（{best:.0%}），查是否只换数字、称谓或地点。若为有意义的复现，说明新增后果')
        self.fingerprints[i]=grams

    def seams(self):
        for i in sorted(self.cuts):
            head,tail=self.cuts[i]
            if i==1:print(f'第1集首场  {head}')
            if i-1 in self.cuts:
                prev=self.cuts[i-1][1]
                print(f'{i-1} → {i}  {prev}  ／  {head}')
                if i in self.notes and i-1 in self.notes:
                    print(f'记录比对  {self.notes[i-1][2]}  →  {self.notes[i][1]}')
            if i==self.n:print(f'终集收束  {tail}')

    def plan(self):
        self.dev=self.prose('开发.md',DEV)
        self.outlines=self.table('大纲.txt',(3,7),range(1,self.n+1))
        self.promises=self.table('承诺.txt',4)
        self.legacy=[]  # Preserve older planning notes during incremental rewrites.
        titles={}; stories={}
        for i,(title,*parts) in self.outlines.items():
            self.duplicate(titles,title,i,'标题')
            if len(parts)>1:
                self.legacy.append(i)
                continue
            story=parts[0]
            self.duplicate(stories,story,i,'分集梗概')
            if len(set(re.findall(r'(?:^|[。！？\s])(?:【)?(开场|承接|变化|回报|集尾|尾钩|终局)(?:】|[：:　])',story)))>=2:
                self.warn.append(f'第{i}集疑似分栏笔记，请核对是否已写成完整故事')
        if self.legacy:
            self.warn.append(f'旧版七栏分集笔记请按原意改写成连贯梗概。涉及集数 {sorted(self.legacy)}')
        for name,source,dest,_ in self.promises:
            if not all(re.fullmatch(r'[1-9]\d*-[1-9]\d*',s) for s in (source,dest)):
                self.err.append(f'承诺场号无效 {name}');continue
            lo,hi=(tuple(map(int,s.split('-'))) for s in (source,dest))
            if not (lo<=hi and hi[0]<=self.n):self.err.append(f'回收早于铺设或超过全剧范围 {name}')

    def packet(self,i=None):
        self.plan()
        if self.err:return
        if i is None:
            i=next((a for a in range(1,self.n+1) if not read(self.ep(a))),None)
        if i is None:
            print('全部正文文件已存在，运行 check 和 seams 并按实际进度复审')
            return
        if not 1<=i<=self.n:raise ValueError('集号越界')
        print(f'《{self.title}》 {i}/{self.n} 集  目标 {self.sec} 秒')
        print(f'逐场检查：每个场头下一行用 {SETTING} 写具体空间、主体位置和影响行动的细节。回切写变化。')
        print('工作记录',read(self.root/'进度.md')[-1500:])
        print('邻近分集梗概（核对上集后果和下集开头）')
        for j in range(max(1,i-1),min(i+2,self.n)+1):
            print(j,' / '.join(self.outlines[j]))
        print('本集涉及或尚在进行的长线承诺（计划不代表实际发生）')
        for name,a,b,how in self.promises:
            if int(a.split('-')[0])<=i<=int(b.split('-')[0]):
                print(name,a,'→',b,how)
        if i>1:
            print('近五集已记录的变化')
            log=self.table('逐集.txt',6,range(1,i),i-1)
            for j in range(max(1,i-5),i):
                if j in log:print(j,' / '.join(log[j][1:]))
            prev=read(self.ep(i-1))
            if not prev:self.err.append('未找到上一集，请先确认起写点')
            print('上一集完整正文')
            print(prev)
        if read(self.ep(i)):print('本集已有正文，先核对原稿，修订时保留旧版证据')

    def parse(self,i):
        lines=[s.strip() for s in read(self.ep(i)).splitlines() if s.strip()]
        label=f'第{i}集'
        if not lines:
            self.err.append(label+' 缺正文');return
        h=HEAD.fullmatch(lines[0])
        if not h or int(h[1])!=i or (i in self.outlines and h[2]!=self.outlines[i][0]):
            self.err.append(label+' 标题格式、编号或大纲标题不一致')
        part=0; act=0; spoken=0; moments=[]; filled=False; unit=[]
        for j,l in enumerate(lines[1:],2):
            if STUB.search(l) or PLACEHOLDER.search(l) or HEAD.match(l) or re.search('^(编审|审改记录|本集钩子|下集看点|节奏分析|前情承接)[：:]',l):
                self.err.append(f'{label} 行{j} 异常或占位内容')
            match=SCENE.fullmatch(l)
            if match:
                if part and not filled:self.err.append(f'{label} 第{part}场空场')
                filled=False;part+=1
                if (int(match[1]),int(match[2]))!=(i,part):self.err.append(f'{label} 场号错序 {l}')
                self.places[(match[3],match[4],match[5])]+=1
                # j is the 1-based header line, hence also the next 0-based index.
                if j>=len(lines) or not valid_setting(lines[j], match[3]):
                    self.err.append(f'{i}-{part} {match[3]} 场头后须立即写 {SETTING} 和具体场景描述，不能留空或用占位词')
                continue
            if l.startswith(SETTING) and not SCENE.fullmatch(lines[j-2]):
                self.err.append(f'{i}-{part} 行{j} 场景描述必须紧跟场头，换场请另起场头')
            if not part:self.err.append(f'{label} 行{j} 场头缺失或不符合格式')
            if VOICE_TAG.match(l):
                self.err.append(f'{label} 行{j} 旁白类内容须写成“旁白：内容”，否则不计时')
                continue
            if l.startswith('【') and '】' in l:
                if not l.startswith(('【片名】','【集名】')):
                    moments.append(l)
                continue
            if l.startswith('△') and normalized(l):
                act+=1; filled=True; unit.append(l); moments.append(l); continue
            line=LINE.fullmatch(l)
            if not line or not (normalized(line[3]) or PAUSE.match(line[3])):
                self.err.append(f'{label} 行{j} 检查场号、动作或台词格式 {l[:30]}');continue
            name=line[1].strip()
            if PLACEHOLDER.search(line[3]):
                self.err.append(f'{label} 行{j} 台词为占位内容')
            if name not in self.dev and ACTION_LIKE.search(name):
                self.err.append(f'{label} 行{j} 疑似漏写 △ 的动作行 {l[:30]}')
            self.cast.setdefault(name,(f'{i}-{part}',line[2] or ''))
            spoken+=len(normalized(re.sub(r'[（(][^）)]*[）)]','',line[3])))
            moments.append(l);unit.append(line[3]);filled=True
            if len(normalized(line[3]))>55:self.warn.append(f'{i}-{part} {name} 有长句，检查是否能改用行动')
        if not part or not filled or not act or len(unit)<2:
            self.err.append(label+' 缺完整场次、动作或正文')
        self.scenes[i]=part
        self.scripts[i]=lines
        self.duplicate(self.bybody,''.join(unit),i,'整集内容',True)
        self.similarity(i,unit)
        if not moments or i not in self.notes:return
        self.cuts[i]=(' '.join(moments[:2]),' '.join(moments[-2:]))
        self.duplicate(self.heads,moments[0],i,'首段')
        self.duplicate(self.tails,moments[-1],i,'末段')
        try:
            t=self.notes[i][0].split('/')
            if len(t)>2:raise ValueError()
            silent=positive(t[0],True)
            speed=positive(t[1]) if len(t)==2 else self.cps
        except ValueError:
            self.err.append(label+' 独占动作时长或语速格式无效');return
        est=spoken/speed+silent
        self.times[i]=(spoken,silent,speed,est)
        if self.cap and est>self.sec+0.001:
            self.err.append(f'{label} 估时 {est:.1f} 秒，超过硬上限 {self.sec} 秒')
        elif abs(est-self.sec)>self.sec*.10:
            self.warn.append(f'{label} 估时 {est:.1f} 秒，目标 {self.sec} 秒，请读演修正')
        if len(normalized(''.join(unit)))<self.sec or silent>self.sec*.72 or not spoken:
            self.warn.append(label+' 动作占比或篇幅异常，请查有无以摘要代替成戏、虚加停顿的情况')
        if not 2.4<=speed<=5.6:
            self.warn.append(label+' 语速偏离常见中文试读起点，请核实')

    def check(self,last=None):
        self.plan()
        k=self.n if last is None else last
        if not 1<=k<=self.n:raise ValueError('检查范围超过剧集')
        self.notes=self.table('逐集.txt',6,range(1,k+1),k)
        required=[i for i in range(1,k+1) if i%5==0 or i==self.n]
        self.groups=self.table('复盘.txt',3,required,k)
        for i,(_,stage) in self.groups.items():
            if (i%10==0 or i==self.n) and stage=='-':self.err.append(f'缺截至第{i}集的阶段复核')
        for i in range(1,k+1):self.parse(i)
        for name,start,end,_ in self.promises:
            for ref in (start,end):
                if not re.fullmatch(r'[1-9]\d*-[1-9]\d*',ref):continue
                i,j=map(int,ref.split('-'))
                if i<=k and self.scenes.get(i,0)<j:self.err.append(f'承诺 {name} 指向不存在的场次 {ref}')
        if last is None:
            self.report=self.prose('报告.md',REP)
            for f in (self.root/'episodes').glob('*.md'):
                if not f.stem.isdigit() or not 1<=int(f.stem)<=self.n or self.ep(int(f.stem))!=f:
                    self.err.append(f'非标准集文件请移到历史稿目录 {f.name}')
            for name in self.cast:
                if name not in self.dev:self.warn.append('开发稿未匹配说话标记，核对别名或补档 '+name)
        if self.times:
            vals=[r[-1] for r in self.times.values()]
            print(f'已读取 {len(self.scripts)}/{self.n} 集，{sum(self.scenes.values())} 场，{len(self.cast)} 个发声标记，估时 {min(vals):.1f}–{max(vals):.1f} 秒/集')

    def summary(self):
        for text in self.warn:print('复核',text)
        for text in self.err:print('错误',text)
        print(f'共 {len(self.err)} 项结构错误，{len(self.warn)} 项需读演核对。工具不判定剧作质量。')
        return bool(self.err)

def export(p):
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.style import WD_STYLE_TYPE
    folder=Path(tempfile.mkdtemp(prefix='export-',dir=p.root))
    title='《'+p.title+'》'
    def font(node,size,color,bold=False):
        node.font.name='Calibri'; node.font.size=Pt(size)
        node.font.bold=bold;node.font.color.rgb=RGBColor.from_string(color)
        node._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑' if bold else '宋体')

    def begin(label,script=False):
        d=Document(); s=d.sections[0]
        s.page_width=Cm(21);s.page_height=Cm(29.7)
        s.top_margin=Cm(2.15);s.bottom_margin=Cm(2.05)
        s.left_margin=Cm(2.35);s.right_margin=Cm(2.35)
        s.header_distance=Cm(1.1);s.footer_distance=Cm(1.05)
        d.core_properties.title=title+label
        d.core_properties.author='编剧工作稿'
        for kind,size,color,bold,before,after in [
            ('Normal',11,'222C36',False,0,4),('Heading 1',17,'152E43',True,10,7),
            ('Heading 2',13,'116B69',True,8,4),('Scene',11.5,'116B69',True,8,4),
            ('Stage',10.5,'405566',False,1,4),('Small',9.5,'526878',False,0,4),
            ('CaptionLine',10,'116B69',True,4,3),('ScriptLine',11.5,'192936',False,0,3)]:
            sty=d.styles[kind] if kind in d.styles else d.styles.add_style(kind,WD_STYLE_TYPE.PARAGRAPH)
            font(sty,size,color,bold)
            fmt=sty.paragraph_format
            fmt.space_before=Pt(before);fmt.space_after=Pt(after)
            fmt.line_spacing=1.27 if script else 1.35
            fmt.widow_control=True
            fmt.keep_with_next=bold; fmt.keep_together=bold or kind in ('Stage','ScriptLine')
            if kind=='ScriptLine':fmt.left_indent=Cm(.45)
        header=s.header.paragraphs[0]
        font(header.add_run(title+'     /     '+label),9,'486171',True)
        foot=s.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
        font(foot.add_run(f'{p.n} 集    ·    每集目标 {p.sec} 秒          /          '),9,'667A87')
        field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
        if not script:
            d.add_paragraph(title,'CaptionLine')
            x=d.add_paragraph();x.paragraph_format.keep_with_next=True
            font(x.add_run(label),21,'152E43',True)
        return d

    def prose(d,raw):
        for l in raw.splitlines():
            l=l.strip()
            if not l or RULE.match(l): continue
            if l.startswith('# '):d.add_heading(l[2:],1)
            elif l.startswith('## '):d.add_heading(l[3:],2)
            elif l.startswith('- '):d.add_paragraph('•  '+l[2:])
            else:d.add_paragraph(l)

    def detail(d,key,body):
        para=d.add_paragraph()
        font(para.add_run(key+'　'),10,'116B69',True)
        para.add_run(body)
        return para

    def save(d,label,expected):
        path=folder/(title+'_'+label+'.docx')
        d.save(path)
        with zipfile.ZipFile(path) as z:
            if z.testzip():raise ValueError(label+' 文件损坏')
        lines=[r.text for r in Document(path).paragraphs]
        if not lines or lines!=[r.text for r in d.paragraphs]:
            raise ValueError(label+' 回读不一致')
        if expected is not None and expected!=lines:
            raise ValueError(label+' 正文与原文件不一致')
        return path

    label='人物小传与完整故事大纲'
    d=begin(label)
    prose(d,p.dev)
    d.add_heading('分集大纲',1)
    for i in range(1,p.n+1):
        name,story=p.outlines[i]
        d.add_heading(f'第{i}集《{name}》',2)
        d.add_paragraph(story)
    if p.cast:
        d.add_heading('首次发声索引',1)
        d.add_paragraph('按剧本中的发声标记排序。身份、别名和实际首次出场以人物小传为准。','Small')
        for name,(sc,_) in p.cast.items():detail(d,sc,name)
    paths=[save(d,label,None)]
    label='全剧完整文学剧本'
    d=begin(label,True)
    expected=[]
    for i in range(1,p.n+1):
        lines=p.scripts[i]
        expected.extend(lines)
        h=d.add_heading(lines[0],1)
        h.paragraph_format.page_break_before=i>1
        for l in lines[1:]:
            if SCENE.match(l):d.add_paragraph(l,'Scene')
            elif l.startswith(SETTING):
                row=d.add_paragraph(style='Stage')
                font(row.add_run(SETTING),10,'116B69',True)
                row.add_run(l[len(SETTING):])
            elif l.startswith(('△','【')):d.add_paragraph(l,'Stage')
            else:
                r=d.add_paragraph(style='ScriptLine')
                j=LINE.fullmatch(l).start(3)
                font(r.add_run(l[:j]),11,'19374F',True);r.add_run(l[j:])
    paths.append(save(d,label,expected))

    label='剧本质量检查与修订报告'
    d=begin(label)
    prose(d,p.report)
    d.add_heading('阶段复盘',1)
    start=1;stage=1
    for i in sorted(p.groups):
        small,big=p.groups[i]
        detail(d,f'第{start}–{i}集',small)
        start=i+1
        if big!='-':
            detail(d,f'阶段复核  {stage}–{i}',big)
            if i%10==0 or i==p.n:stage=i+1
    d.add_heading('长线承诺与回收',1)
    for name,a,b,how in p.promises:
        d.add_paragraph(name,'CaptionLine');detail(d,f'{a} → {b}',how)
    d.add_heading('场景与表演负担',1)
    d.add_paragraph(f'已按场头核对场景描述格式，共 {sum(p.scenes.values())} 场。空间关系、回切变化与可拍性见逐集复核。','Small')
    d.add_paragraph(f'共 {sum(p.scenes.values())} 场。按场头原文统计，地点、内外景和时段的组合共 {len(p.places)} 种。发声标记共 {len(p.cast)} 个，别名可能对应同一人。')
    for (place,side,when),num in p.places.most_common():detail(d,f'{num} 场',f'{place} · {side} · {when}')
    d.add_heading('逐集核查',1)
    d.add_paragraph('估时由可发声字数除以试读语速，再加不与对白重叠的动作、停顿和转场时间得出。以读演和实际剪辑为准。','Small')
    for i in range(1,p.n+1):
        d.add_heading(f'第{i}集《{p.outlines[i][0]}》',2)
        chars,silent,speed,est=p.times[i]
        d.add_paragraph(f'约 {est:.1f} 秒   /   {chars} 字   /   {speed:g} 字每秒   /   独占画面 {silent:g} 秒   /   {p.scenes[i]} 场','Small')
        _,first,end,state,check=p.notes[i]
        detail(d,f'{i}-1 '+('首问' if i==1 else '承接'),first)
        detail(d,f'{i}-{p.scenes[i]} '+('收束' if i==p.n else '尾钩'),end)
        detail(d,'连续性',state);detail(d,'复核',check)
    paths.append(save(d,label,None))
    for path in paths:print(path)

def main():
    parser=argparse.ArgumentParser(description='短剧项目检查与 Word 导出')
    sub=parser.add_subparsers(dest='cmd',required=True)
    for cmd in ['new','status','plan','packet','check','seams','export']:
        op=sub.add_parser(cmd);op.add_argument('path',type=Path)
        if cmd=='new':
            op.add_argument('title')
            op.add_argument('--count',type=int,default=60)
            op.add_argument('--seconds',type=int,default=120)
            op.add_argument('--cap',action='store_true')
        if cmd=='packet':op.add_argument('--episode',type=int)
        if cmd in ('check','seams'):op.add_argument('--through',type=int)
    a=parser.parse_args()
    if a.cmd=='new':
        new(a);return 0
    p=Project(a.path)
    if a.cmd=='status':
        p.status();return 0
    if a.cmd=='plan':p.plan()
    elif a.cmd=='packet':p.packet(a.episode)
    else:p.check(getattr(a,'through',None))
    if a.cmd=='seams':p.seams()
    if a.cmd=='export' and p.legacy:
        p.err.append('导出前请补齐上述各集的完整梗概（集数｜标题｜梗概）')
    if p.summary():return 1
    if a.cmd=='export':export(p)
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,ImportError) as exc:
        print(f'无法完成：{exc}',file=sys.stderr)
        sys.exit(2)
