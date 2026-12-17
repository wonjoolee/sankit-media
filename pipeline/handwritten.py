#!/usr/bin/env python3
"""손 글씨 편지 뉴스 — 산킷·뮤킷 공용 (운영자 지시 2026-12-17).

제로그램 인스타그램의 손 편지 공지처럼, 그날 뉴스를 편지 한 통으로 쓴다.
흰 종이에 검은 펜 글씨(나눔손글씨 펜, OFL — pipeline/assets/fonts/nanum-pen-script).

  켜는 법: pipeline/assets/hand_dates.txt 에 날짜(YYYY-MM-DD)를 한 줄씩 적는다.
           'always' 라고 적으면 매일 손 글씨로 나간다. 지우면 원래 카드로 돌아간다.
  수동 확인: python3 pipeline/handwritten.py /tmp/hand [YYYY-MM-DD]
            (data/latest/news_lines.json 을 읽어 01.jpg.. · story.jpg · reel.mp4 를 만든다)

주의: 글꼴로 쓴 글씨다. 편지 안에서 '직접 손으로 썼다'고 말하지 않는다.
"""
import json, os, re, subprocess, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_CSS = os.path.join(HERE, 'assets', 'fonts', 'nanum-pen-script', 'index.css')
WD = ['월', '화', '수', '목', '금', '토', '일']

FLAGS = {'🇰🇷': '한국', '🇺🇸': '미국', '🇬🇧': '영국', '🇩🇪': '독일', '🇫🇷': '프랑스',
         '🇯🇵': '일본', '🇨🇳': '중국', '🇹🇼': '대만', '🇨🇭': '스위스', '🇦🇹': '오스트리아',
         '🇮🇹': '이탈리아', '🇪🇸': '스페인', '🇳🇴': '노르웨이', '🇸🇪': '스웨덴', '🇫🇮': '핀란드',
         '🇨🇦': '캐나다', '🇦🇺': '호주', '🇳🇿': '뉴질랜드', '🇳🇱': '네덜란드', '🇩🇰': '덴마크',
         '🇧🇪': '벨기에', '🇮🇪': '아일랜드', '🇵🇱': '폴란드', '🇨🇿': '체코', '🇸🇮': '슬로베니아',
         '🇮🇳': '인도', '🇸🇬': '싱가포르', '🇭🇰': '홍콩', '🇹🇭': '태국', '🇻🇳': '베트남',
         '🇧🇷': '브라질', '🇨🇱': '칠레', '🇦🇷': '아르헨티나', '🇮🇱': '이스라엘', '🇪🇺': '유럽',
         '🌍': '해외', '🌏': '해외', '🌎': '해외', '🚫': '한국'}

BRAND = {
    'sankit': dict(
        name='산킷', mark='SANKIT', handle='@sankitmag',
        hello=['안녕하세요', '산킷 인스타그램 담당자입니다'],
        intro=lambda d: [f'{d.month}월 {d.day}일 {WD[d.weekday()]}요일, 오늘의 소식입니다'],
        close=lambda d: (['주말 산행 계획 세우실 때', '저장해 두고 꺼내 보세요'] if d.weekday() == 4 else
                         ['산에 가시기 전에', '공식 공지 한 번만 더 확인하시고'] if d.weekday() in (5, 6) else
                         ['오늘도 추운 아침이에요', '산에 가시는 분들은 공식 공지']) + (
                         ['따뜻하게 다녀오세요'] if d.weekday() in (5, 6) else
                         [] if d.weekday() == 4 else ['한 번 더 확인하고 다녀오세요']),
        sign='산킷 드림', sec={'## 업계 · 행사': '업계 · 행사 소식'}, first_sec='오늘의 산과 스키장',
        doodle='mountain'),
    'mukit': dict(
        name='뮤킷', mark='MUKIT', handle='@mukitmag',
        hello=['안녕하세요', '뮤킷 인스타그램 담당자입니다'],
        intro=lambda d: [f'{d.month}월 {d.day}일 {WD[d.weekday()]}요일, 오늘의 소리 소식입니다'],
        close=lambda d: (['주말에 들을 공연 고르실 때', '저장해 두고 꺼내 보세요'] if d.weekday() == 4 else
                         ['오늘도 좋은 소리', '많이 들으시는 하루 되세요']),
        sign='뮤킷 드림', sec={}, first_sec='', doodle='note'),
}

LETTER2 = ['갑작스러운 편지에 많이 놀라실 것 같아 조심스럽지만,',
           '제 손으로 직접 여러분께 전하고 싶은',
           '좋은 소식이 있어 이렇게 펜을 듭니다']

DOODLE = {
    'mountain': '<svg class="dd" viewBox="0 0 90 46" width="90" height="46"><path d="M3 42 L26 12 L37 26 L52 6 L86 42" fill="none" stroke="#1b1b1d" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M45 15 L52 6 L58 14" fill="none" stroke="#1b1b1d" stroke-width="2.4" stroke-linecap="round"/></svg>',
    'note': '<svg class="dd" viewBox="0 0 70 56" width="70" height="56"><path d="M24 44 V9 L58 3 V37" fill="none" stroke="#1b1b1d" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/><ellipse cx="16" cy="45" rx="9" ry="6.5" transform="rotate(-18 16 45)" fill="#1b1b1d"/><ellipse cx="50" cy="38" rx="9" ry="6.5" transform="rotate(-18 50 38)" fill="#1b1b1d"/></svg>',
}


def enabled(d0):
    p = os.path.join(HERE, 'assets', 'hand_dates.txt')
    if os.environ.get('NEWS_STYLE') == 'hand':
        return True
    if not os.path.exists(p):
        return False
    rows = [r.split('#')[0].strip() for r in open(p, encoding='utf-8')]
    return 'always' in rows or d0.isoformat() in rows


def clean(line):
    """뉴스 줄 → 편지 문장. 국기는 나라 이름으로, 다른 이모지는 뺀다."""
    t = line.strip()
    lead = ''
    for f, ko in FLAGS.items():
        if t.startswith(f):
            lead, t = ko, t[len(f):].strip()
            break
    if lead and re.sub(r'^[^가-힣A-Za-z0-9]+', '', t).startswith(lead):
        lead = ''                          # '미국 미국 국립공원…' 처럼 겹치지 않게
    t = re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]', '', t)
    t = re.sub(r'\s{2,}', ' ', t).strip()
    t = t.replace('<b>', '<u>').replace('</b>', '</u>')
    t = t.replace(' — ', ', ').strip()
    return (f'<span class="ct">{lead}</span> ' if lead else '') + t


def blocks(lines, d0, b, for_reel=False):
    out = [('p', l) for l in b['hello']] + [('gap', '')]
    # 운영자 지시 2026-12-17: 둘째 문단까지 제로그램 편지 그대로
    out += [('p', l) for l in LETTER2] + [('gap', '')]
    out += [('p', l) for l in b['intro'](d0)] + [('gap', '')]
    if b['first_sec'] and lines and not lines[0].startswith('## '):
        out.append(('sec', b['first_sec']))
    n = 0
    for l in lines:
        if l.startswith('## '):
            out.append(('gap', ''))
            out.append(('sec', b['sec'].get(l, l[3:])))
            continue
        n += 1
        out.append(('item', f'<span class="n">{n}.</span>{clean(l)}'))
    out.append(('gap', ''))
    # 맺음말과 서명은 한 덩어리 — 장이 넘어가도 갈라지지 않는다
    out.append(('close', '<br>'.join(b['close'](d0)) +
                '<div class="sign">' + b['sign'] + ' ' + DOODLE[b['doodle']] + '</div>'))
    return out


def page_html(bl, d0, b, W, H, top, bottom, fs, mode):
    css = open(FONT_CSS, encoding='utf-8').read().replace(
        './files/', 'file://' + os.path.join(os.path.dirname(FONT_CSS), 'files') + '/')
    data = json.dumps(bl, ensure_ascii=False)
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><style>
{css}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:#999;width:{W + 80}px;padding:40px}}
.pg{{width:{W}px;height:{H}px;position:relative;overflow:hidden;margin-bottom:40px;
    background:#fdfcf9;
    background-image:radial-gradient(rgba(0,0,0,.018) 1px,transparent 1px);background-size:5px 5px}}
.bd{{position:absolute;left:108px;right:66px;padding-right:30px;top:{top}px;bottom:{bottom}px;overflow:hidden;
    font-family:'Nanum Pen Script';color:#1b1b1d;font-size:{fs}px;line-height:1.34;letter-spacing:.5px;
    word-break:keep-all;overflow-wrap:break-word}}
.bd div{{margin:0}}
.p,.item,.sec,.sign{{transform-origin:left center}}
.p,.close{{white-space:nowrap}}
.close{{line-height:1.5}}
.gap{{height:{int(fs * .62)}px}}
.item{{padding-left:1.15em;text-indent:-1.15em;margin:0 0 {int(fs * .2)}px}}
.n{{display:inline-block;width:1.15em;text-indent:0}}
.ct{{opacity:.62}}
.sec{{font-size:{int(fs * .84)}px;margin:0 0 {int(fs * .12)}px;opacity:.7}}
.sec::before{{content:'— '}}.sec::after{{content:' —'}}
.sign{{margin-top:{int(fs * .3)}px;padding-left:38%;white-space:nowrap}}
.dd{{vertical-align:-6px;margin-left:10px}}
u{{text-decoration:none;padding-bottom:6px;background-repeat:no-repeat;background-position:0 100%;background-size:100% 12px}}
u.u0{{background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 12' preserveAspectRatio='none'><path d='M1 7 C 20 5, 45 8, 70 6 S 95 5, 99 7' fill='none' stroke='%231b1b1d' stroke-opacity='.8' stroke-width='1.7' stroke-linecap='round' vector-effect='non-scaling-stroke'/></svg>")}}
u.u1{{background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 12' preserveAspectRatio='none'><path d='M2 6 C 25 8, 50 4, 75 7 S 92 8, 98 5' fill='none' stroke='%231b1b1d' stroke-opacity='.8' stroke-width='1.9' stroke-linecap='round' vector-effect='non-scaling-stroke'/></svg>")}}
u.u2{{background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 12' preserveAspectRatio='none'><path d='M0 8 C 30 6, 55 7, 80 5 L 99 4' fill='none' stroke='%231b1b1d' stroke-opacity='.8' stroke-width='1.6' stroke-linecap='round' vector-effect='non-scaling-stroke'/></svg>")}}
.w{{display:inline-block;white-space:nowrap;text-indent:0}}
.c{{display:inline-block;text-indent:0}}
.bd{{text-shadow:0 0 .6px rgba(27,27,29,.55)}}
.ft{{position:absolute;left:108px;right:96px;bottom:{max(40, bottom - 92)}px;display:flex;justify-content:space-between;
     font:500 19px/1 'DejaVu Sans Mono',monospace;letter-spacing:3px;color:#9a978f}}
</style></head><body><div id="root"></div>
<script>
const BL={data}, MODE="{mode}", MARK="{b['mark']}", HANDLE="{b['handle']}", DT="{d0.month:02d}.{d0.day:02d}";
function rnd(i){{const x=Math.sin(i*99.13+7.7)*43758.5453;return x-Math.floor(x)}}
// 글자마다 조금씩 다르게 — 기울기·높이·크기·잉크 농도 (같은 날은 같은 모양)
let SEED=1;function r2(){{SEED=(SEED*16807)%2147483647;return SEED/2147483647}}
function inkify(root,i){{SEED=1000+i*7919;
  const tw=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);const ns=[];while(tw.nextNode())ns.push(tw.currentNode);
  ns.forEach(n=>{{if(n.parentNode.closest&&n.parentNode.closest('svg'))return;
    const f=document.createDocumentFragment();
    n.nodeValue.split(/( )/).forEach(w=>{{if(w===' '||w===''){{f.appendChild(document.createTextNode(w));return}}
      const ws=document.createElement('span');ws.className='w';
      [...w].forEach(ch=>{{const c=document.createElement('span');c.className='c';c.textContent=ch;
        const rot=(r2()-.5)*5, y=(r2()-.5)*3.2, sc=.95+r2()*.1, op=.82+r2()*.18;
        c.style.transform=`translateY(${{y.toFixed(1)}}px) rotate(${{rot.toFixed(1)}}deg) scale(${{sc.toFixed(2)}})`;
        c.style.opacity=op.toFixed(2);
        if(r2()<.12)c.style.marginLeft=((r2()-.4)*3).toFixed(1)+'px';
        ws.appendChild(c)}});f.appendChild(ws)}});
    n.parentNode.replaceChild(f,n)}});
  root.querySelectorAll('u').forEach((u,j)=>u.className='u'+((i+j)%3));
  return root}}
function mk(k,h,i){{const d=document.createElement('div');d.className=k;d.innerHTML=h;inkify(d,i);
  if(k!=='gap'){{d.style.transform=`rotate(${{((rnd(i)-.5)*1.3).toFixed(2)}}deg) translateX(${{(4+rnd(i+3)*12).toFixed(1)}}px)`}}return d}}
const root=document.getElementById('root');
function page(){{const p=document.createElement('div');p.className='pg';
  p.innerHTML='<div class="bd"></div><div class="ft"><span>'+MARK+' · NEWS '+DT+'</span><span class="pn"></span></div>';
  root.appendChild(p);return p.querySelector('.bd')}}
async function run(){{
const ms=document.createElement('div');ms.style.cssText='position:absolute;left:-9999px;font-family:"Nanum Pen Script"';
ms.innerHTML=BL.map(x=>x[1]).join(' ')+' 0123456789.,·—';document.body.appendChild(ms);
await document.fonts.ready;await new Promise(r=>setTimeout(r,300));await document.fonts.ready;ms.remove();
// 편지 문장(.p)은 줄을 바꾸지 않는다 — 가장 긴 줄이 들어가도록 글씨 크기를 맞춘다
{{const t=page();const tp=t.parentNode;BL.filter(x=>x[0]==='p').forEach(([k,h],i)=>t.appendChild(mk(k,h,i)));
 let f=parseFloat(getComputedStyle(t).fontSize);
 while([...t.children].some(c=>c.scrollWidth>t.clientWidth)&&f>30){{f-=1;t.style.fontSize=f+'px'}}
 document.styleSheets[0].insertRule('.bd{{font-size:'+f+'px !important}}',document.styleSheets[0].cssRules.length);tp.remove()}}
if(MODE==='pages'){{
  let bd=page();
  BL.forEach(([k,h],i)=>{{
    if(k==='gap'&&!bd.children.length)return;
    const el=mk(k,h,i);bd.appendChild(el);
    if(bd.scrollHeight>bd.clientHeight+1){{bd.removeChild(el);
      // 소제목만 페이지 끝에 남지 않게 다음 장으로 같이 넘긴다
      // 서명만 다음 장에 혼자 남지 않게 맺음말 두 줄도 같이 넘긴다
      const carry=[];
      if(bd.lastChild&&bd.lastChild.className==='sec')carry.unshift(bd.removeChild(bd.lastChild));
      if(k==='sign')for(let j=0;j<2&&bd.lastChild&&bd.lastChild.className==='p';j++)carry.unshift(bd.removeChild(bd.lastChild));
      while(bd.lastChild&&bd.lastChild.className==='gap')bd.removeChild(bd.lastChild);
      bd=page();carry.forEach(c=>bd.appendChild(c));if(k!=='gap')bd.appendChild(mk(k,h,i))}}
  }});
  const ps=[...document.querySelectorAll('.pg')];
  ps.forEach((p,i)=>{{p.id='s'+(i+1);p.querySelector('.pn').textContent=ps.length>1?(i+1)+' / '+ps.length:HANDLE}});
}} else {{
  // 릴스: 같은 편지를 한 단락씩 더해 간 화면들(f0 = 빈 종이)
  for(let s=0;s<=BL.length;s++){{const bd=page();bd.parentNode.id='f'+s;
    bd.parentNode.querySelector('.pn').textContent=HANDLE;
    BL.slice(0,s).forEach(([k,h],i)=>bd.appendChild(mk(k,h,i)))}}
  // 마지막 장면이 넘치면 모든 장면의 글씨를 조금씩 줄인다
  const last=document.getElementById('f'+BL.length).querySelector('.bd');let fs=parseFloat(getComputedStyle(last).fontSize);
  while(last.scrollHeight>last.clientHeight+1&&fs>30){{fs-=2;document.querySelectorAll('.bd').forEach(b=>b.style.setProperty('font-size',fs+'px','important'))}}
}}
document.title='ready:'+document.querySelectorAll('.pg').length;
}}
run();
</script></body></html>'''


def shoot(html, prefix, w, h):
    """페이지를 모두 찍는다. 찍은 파일 경로 목록을 돌려준다."""
    js = f'''
const {{chromium}}=require('playwright');
(async()=>{{const b=await chromium.launch();const p=await b.newPage({{viewport:{{width:{w + 80},height:{h + 80}}}}});
await p.goto('file://{os.path.abspath(html)}');await p.waitForFunction(()=>document.title.startsWith('ready'),null,{{timeout:60000}});await p.waitForTimeout(400);
const ids=await p.$$eval('.pg',a=>a.map(x=>x.id));const out=[];
for(const id of ids){{const f='{prefix}'+id+'.png';await p.locator('#'+id).screenshot({{path:f}});out.push(f)}}
console.log(JSON.stringify(out));await b.close();}})()'''
    r = subprocess.run(['node', '-e', js], check=True, capture_output=True, text=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def reel_blocks(lines, d0, b, max_items=4):
    """릴스는 앞쪽 소식 몇 개만 — 나머지는 카드에서 본다."""
    bl = blocks(lines, d0, b)
    out, n = [], 0
    for k, h in bl:
        if k == 'item':
            n += 1
            if n > max_items:
                continue
        out.append((k, h))
    # 단락 사이 gap 은 장면으로 세지 않는다 — gap 다음 단락과 묶는다
    return out


def render(outdir, d0, lines, brand, photo_jpgs=()):
    """01.jpg.. (+ 뒤에 photo_jpgs 이어 붙임) · story.jpg · reel.mp4 를 만든다. 카드 수를 돌려준다."""
    from PIL import Image
    b = BRAND[brand]
    os.makedirs(outdir, exist_ok=True)

    # ── 피드 카드 1080×1350
    bl = blocks(lines, d0, b)
    h = os.path.join(outdir, 'hand.html')
    open(h, 'w', encoding='utf-8').write(page_html(bl, d0, b, 1080, 1350, 120, 150, 60, 'pages'))
    pngs = shoot(h, os.path.join(outdir, '_h_'), 1080, 1350)
    for i, p in enumerate(pngs, 1):
        Image.open(p).convert('RGB').save(os.path.join(outdir, '%02d.jpg' % i), 'JPEG', quality=93)
        os.remove(p)
    n = len(pngs)
    for j, src in enumerate(photo_jpgs, n + 1):
        os.replace(src, os.path.join(outdir, '%02d.jpg' % j))
    # post_check 은 kit.html 의 <img> 를 본다 — 손 글씨 편지에는 사진이 없다.
    os.replace(h, os.path.join(outdir, 'kit.html'))

    # ── 릴스·스토리 1080×1920 — 글자는 피드 4:5 가 보이는 칸(위·아래 285px 안쪽)에 둔다
    rb = reel_blocks(lines, d0, b)
    rh = os.path.join(outdir, '_reel.html')
    open(rh, 'w', encoding='utf-8').write(page_html(rb, d0, b, 1080, 1920, 330, 330, 54, 'reel'))
    frames = shoot(rh, os.path.join(outdir, '_r_'), 1080, 1920)
    os.remove(rh)
    # gap 만 더해진 장면은 앞 장면과 같다 — 빼고, 글이 늘어나는 장면만 남긴다
    keep = [frames[0]] + [f for f, (k, _) in zip(frames[1:], rb) if k != 'gap']
    Image.open(keep[-1]).convert('RGB').save(os.path.join(outdir, 'story.jpg'), 'JPEG', quality=93)
    make_reel(keep, os.path.join(outdir, 'reel.mp4'), rb)
    for f in frames:
        if os.path.exists(f):
            os.remove(f)
    print(f'HAND {brand} {outdir}: 카드 {n}장(+사진 {len(photo_jpgs)}) · 릴스 장면 {len(keep)} · story.jpg')
    return n + len(photo_jpgs)


def make_reel(frames, out, rb):
    """한 단락씩 왼쪽에서 오른쪽으로 써 내려가는 것처럼 드러난다(xfade wiperight).
    운영자 선호(2026-11-16): 너무 짧거나 단순하지 않게, 천천히, 20초 넘게."""
    kinds = ['start'] + [k for k, _ in rb if k != 'gap']
    hold = []
    for k in kinds:
        hold.append(1.2 if k == 'start' else 2.4 if k == 'item' else 3.6 if k == 'close' else 1.5)
    hold[-1] += 1.6
    T = 0.85                                  # 한 단락이 쓰이는 시간
    args = ['ffmpeg', '-v', 'error', '-y']
    for f, s in zip(frames, hold):
        args += ['-loop', '1', '-t', f'{s + T:.2f}', '-i', f]
    fl, prev, off = [], '[0:v]', 0.0
    for i in range(1, len(frames)):
        off += hold[i - 1]
        lab = f'[x{i}]'
        fl.append(f'{prev}[{i}:v]xfade=transition=wiperight:duration={T}:offset={off:.2f}{lab}')
        prev = lab
        off += 0  # 다음 offset 은 누적 표시 시간 기준
    total = sum(hold) + T
    # 아주 느린 확대 — 화면이 멈춰 있지 않게 (1.0 → 1.04)
    fl.append(f"{prev}scale=1080:1920,zoompan=z='1+0.04*on/({int(total * 30)})':d=1:"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v]")
    args += ['-filter_complex', ';'.join(fl), '-map', '[v]', '-r', '30', '-c:v', 'libx264',
             '-preset', 'veryfast', '-crf', '20', '-an', '-t', f'{total:.2f}', out]
    subprocess.run(args, check=True)


if __name__ == '__main__':
    out = sys.argv[1]
    d0 = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today()
    brand = 'mukit' if 'mukit' in os.path.basename(os.getcwd()) else 'sankit'
    lines = json.load(open('data/latest/news_lines.json', encoding='utf-8'))['lines']
    render(out, d0, lines if brand == 'mukit' else lines[:13], brand)
