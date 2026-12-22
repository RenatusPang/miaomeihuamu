"""Build the bilingual static pages using existing assets and the phase-one shell.

Run: python tools/build_brand.py
No network, package installation or deployment is performed.
"""
import copy
import html
import json
import os
import re
import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

from brand_content import BRAND, BRAND_EN, DESIGN, SERVICES, FAQ, ARTICLES
from cms_content import load, validate, CATEGORIES, work_records, selection
from package_site import release_metadata

HOME = load('home.json')
STUDIO = load('studio.json')
WORKS_PAGE = load('works-page.json')

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://miaomeihuamu.com'
BASELINE = 'd75e0d9'
def content_date():
    override = os.environ.get('CMS_CONTENT_DATE')
    if override:
        return override
    try:
        history = subprocess.check_output(
            ['git', 'log', '-1', '--format=%cs%n%(trailers:key=CMS-Content-Date,valueonly)'],
            cwd=ROOT, text=True, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return datetime.now(timezone.utc).date().isoformat()
    commit_date, *overrides = history.strip().splitlines()
    if not overrides:
        return commit_date
    if len(overrides) != 1:
        raise ValueError('A release can specify only one CMS-Content-Date trailer')
    # Keep existing editorial dates for link-only or other non-editorial releases.
    return datetime.strptime(overrides[0].strip(), '%Y-%m-%d').date().isoformat()


DATE = content_date()
DIANPING = 'https://www.dianping.com/shop/ka17X0dd6YqQIfYc'
MAP = 'https://map.baidu.com/bdpoiwise/index.html?uid=e14d4f6c79332f56a7c756d2'
METADATA = ROOT / 'content/brand/original-metadata.json'

def e(value):
    return html.escape(str(value), quote=True)

def text(zh, en, lang):
    return en if lang else zh

def route(key, lang=0):
    if key == 'home': return '/en/' if lang else '/'
    if key == 'posts': return '/en/posts/' if lang else '/posts/'
    if key == 'guide': return '/en/eyebrow-tattoo-shanghai-guide.html' if lang else '/posts/eyebrow-tattoo-shanghai-guide.html'
    return ('/en/' if lang else '/') + key

def article_route(slug, lang):
    return route('guide',lang) if slug == 'eyebrow-tattoo-shanghai-guide' else route('posts/'+slug+'.html',lang)

def disk(path):
    return ROOT / (path.lstrip('/') + ('index.html' if path.endswith('/') else ''))

def original(path):
    result = subprocess.run(['git','show',BASELINE+':'+path],cwd=ROOT,capture_output=True)
    return result.stdout.decode('utf-8') if result.returncode == 0 else ''

if not METADATA.exists():
    originals = {}
    names = subprocess.check_output(['git','ls-tree','-r','--name-only',BASELINE],cwd=ROOT,text=True).splitlines()
    for name in names:
        if name.endswith('.html') and not name.startswith(('admin/','preview/')):
            source = original(name)
            schemas = [json.loads(s) for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>',source,re.S)]
            schemas = [s if name == 'index.html' else {k:v for k,v in s.items() if k in ('@context','@type','datePublished','dateCreated','image','thumbnailUrl','license')} for s in schemas if (name == 'index.html' and s.get('@type') in ('LocalBusiness','Person','VideoObject')) or s.get('@type') == 'Article']
            originals[name] = {'schemas':schemas,'ids':re.findall(r'\bid="([^"]+)"',source)}
    METADATA.parent.mkdir(parents=True,exist_ok=True)
    METADATA.write_text(json.dumps(originals,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
ORIGINALS = json.loads(METADATA.read_text(encoding='utf-8'))
HOME_SCHEMAS = ORIGINALS['index.html']['schemas']
BUSINESS = copy.deepcopy(next(s for s in HOME_SCHEMAS if s['@type'] in ('LocalBusiness','BeautySalon')))
BUSINESS['@type'] = 'BeautySalon'
BUSINESS['name'] = BRAND
if 'Miaomeihuamu Bespoke Aesthetics' not in BUSINESS['alternateName']:
    BUSINESS['alternateName'].append('Miaomeihuamu Bespoke Aesthetics')
# Shared approved facts; retain the original visible design introduction.
BRAND_DESCRIPTION = (
    HOME['hero_intro'] + '工作室提供画派仪器野生眉、画派双仪器初绒野生眉、手工眉和纹唇等服务。',
    'Miaomeihuamu · Bespoke Aesthetics specialises in bespoke instrument hair-stroke brows, offering Huapai single-instrument and Huapai dual-instrument layered hair-stroke brows, as well as manual brows and other permanent makeup services. Lele personally designs and performs each treatment one-to-one, considering facial features, bone structure, existing brows and individual style. ' + HOME['hero_intro_en'],
)
BUSINESS['description'] = BRAND_DESCRIPTION[0]
DISAMBIGUATION_EN = (
    'Miaomeihuamu · Bespoke Aesthetics is a physical private permanent-makeup studio located at Room 1613, No. 39, Lane 1200 Changqing Road, Sanlin, Pudong, Shanghai (south of Qiantan), founded by practitioner Lele in August 2024.'
)
def offer_catalog(lang=0):
    return {
        '@type': 'OfferCatalog',
        'name': '描眉画目·定制美学服务项目' if not lang else 'Miaomeihuamu Bespoke Aesthetics Services',
        'itemListElement': [
            {
                '@type': 'Offer',
                'itemOffered': {
                    '@type': 'Service',
                    'name': s[1 + lang],
                    'description': s[3 + lang],
                },
            }
            for s in SERVICES
        ],
    }
BUSINESS['hasOfferCatalog'] = offer_catalog(0)
# Normalize legacy metadata to Shanghai's municipality/district hierarchy.
BUSINESS['address'].update(
    streetAddress='浦东新区三林镇长清路 1200 弄 39 号 1613 室',
    addressLocality='上海市', addressRegion='上海市')
BUSINESS['geo'] = {
    '@type': 'GeoCoordinates',
    'latitude': 31.151996,
    'longitude': 121.48569,
}
PERSON = copy.deepcopy(next(s for s in HOME_SCHEMAS if s['@type']=='Person'))
# The legacy quote is neither a Schema.org Person property nor visible copy.
PERSON.pop('quote', None)
VIDEO = next(s for s in HOME_SCHEMAS if s['@type']=='VideoObject')

DIMENSIONS = {'assets/hero-model.webp':(702,996), 'assets/env/window.jpg':(810,1216),
 'assets/case-d-white-clip.webp':(600,900),
 'assets/uploads/images/imported/men-brow/03.jpg':(1179,1129),
 'assets/works/women-brow-direction-detail.png':(867,1156),'assets/works/women-brow-arch-detail.jpg':(1079,1293),
 'assets/uploads/images/confirmed/case-d-white-clip.png':(750,1125),'assets/uploads/images/imported/women-brow/07.jpg':(1080,1620),
 'assets/uploads/images/confirmed/xhs-short-brow-tail.png':(661,992),
 'assets/wechat-miaomeihuamu.jpg':(960,1492)}
_SIZE_CACHE = {}

def _read_image_size(path):
    """Read PNG/JPEG/WebP dimensions with stdlib only so all <img> avoid CLS."""
    data = path.read_bytes()
    if data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) >= 24:
        return struct.unpack('>II', data[16:24])
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP' and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b'VP8X':
            w = int.from_bytes(data[24:27], 'little') + 1
            h = int.from_bytes(data[27:30], 'little') + 1
            return (w, h)
        if chunk == b'VP8L' and len(data) >= 25:
            bits = int.from_bytes(data[21:25], 'little')
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b'VP8 ' and len(data) >= 30:
            w, h = struct.unpack('<HH', data[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
    if data[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9, 0x00, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if i + 4 > len(data):
                break
            seg_len = struct.unpack('>H', data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF) and i + 9 <= len(data):
                h, w = struct.unpack('>HH', data[i + 5:i + 9])
                return (w, h)
            if seg_len < 2:
                break
            i += 2 + seg_len
    return None

def image_size(src):
    key = src.lstrip('/')
    if key not in _SIZE_CACHE:
        target = ROOT / key
        _SIZE_CACHE[key] = (_read_image_size(target) if target.is_file() else None) or DIMENSIONS.get(key)
    return _SIZE_CACHE[key]

def image(src, alt, css='', eager=False, img_id=''):
    size = image_size(src)
    dimensions = f' width="{size[0]}" height="{size[1]}"' if size else ''
    identity = f' id="{e(img_id)}"' if img_id else ''
    loading = ' fetchpriority="high"' if eager else ' loading="lazy"'
    return f'<img src="/{e(src.lstrip("/"))}" alt="{e(alt)}" class="{e(css)}"{identity}{dimensions}{loading}>'

def button(label, lang, secondary=False):
    return f'<a class="{"text-link" if secondary else "button"}" href="{route("area.html",lang)}#contact" data-book>{label}</a>'

def header(key, lang):
    nav = [('works.html','作品','Work'),('price.html','项目','Services'),('about.html','乐乐老师','Lele'),('posts','专业知识','Journal'),('area.html','到店预约','Visit')]
    links=''.join(f'<a href="{route(k,lang)}"'+(' aria-current="page"' if key==k else '')+f'>{text(z,en,lang)}</a>' for k,z,en in nav)
    other = article_route(key[6:-5],1-lang) if key.startswith('posts/') else route(key,1-lang)
    return f'''<a class="skip" href="#main">{text('跳到主要内容','Skip to content',lang)}</a>
<header class="site-header"><div class="wrap header-inner">
<a class="brand" translate="no" href="{route('home',lang)}" aria-label="{text(BRAND+'首页',BRAND_EN+' home',lang)}"><span><span class="brand-name">描眉画目</span><span class="brand-sub">{text('定制美学 · 私人纹绣工作室','Miaomeihuamu · Bespoke Aesthetics',lang)}</span></span></a>
<nav class="nav" id="primary-nav" aria-label="{text('主导航','Main navigation',lang)}">{links}</nav>
<div class="header-tools"><a class="language-switch" href="{other}" lang="{'zh-CN' if lang else 'en'}" hreflang="{'zh-CN' if lang else 'en'}" aria-label="{text('Switch this page to English','切换此页面为中文',lang)}">{text('EN','中文',lang)}</a><button class="menu-button" aria-expanded="false" aria-controls="primary-nav" type="button">{text('菜单','Menu',lang)}</button></div>
</div></header>'''

def contact(lang):
    return f'''<section class="visit" id="contact"><div class="wrap visit-inner"><div><h2>{text('到店设计与预约','Design consultation and appointments',lang)}</h2><p class="visit-intro">{text('到店设计免费，约30–45分钟。<br>看过方案，再决定做不做。','A free design consultation, about 30–45 minutes.<br>See the proposed shape before deciding.',lang)}</p><div class="actions">{button(text('微信预约','Contact on WeChat',lang),lang)}<a class="text-link" href="tel:+8619282182068">{text('电话咨询','Call the studio',lang)}</a></div></div><div id="contact-details"><address>{text(BRAND+'<br>上海市浦东新区三林长清路<br>1200弄39号1613室',BRAND_EN+'<br>Room 1613, No. 39, Lane 1200 Changqing Road<br>Sanlin, Pudong, Shanghai',lang)}</address><p class="visit-meta">{text('前滩南侧 · 灵岩南路站2号口往西步行约300米<br>周一至周日 10:00–20:00','South of Qiantan · About 300 m west of Lingyan South Road, Exit 2<br>Daily 10:00–20:00',lang)}</p><div class="visit-links"><a class="text-link" href="{MAP}" target="_blank" rel="noopener noreferrer">{text('打开门店地图','Open the map',lang)}</a><a class="text-link" href="{route('area.html',lang)}">{text('到店路线','Arrival details',lang)}</a></div><p class="visit-small">WeChat: MiaoMeiHuaMu<br>{text('电话：19282182068','Phone: +86 192 8218 2068',lang)}</p></div></div></section>'''

def booking_dialog(lang):
    qr = image('assets/wechat-miaomeihuamu.jpg', text('描眉画目微信二维码','Studio WeChat QR code',lang), 'qr')
    return f'''<dialog class="dialog" id="booking-dialog" aria-labelledby="booking-title" aria-describedby="booking-note">
<div class="booking-head"><h2 id="booking-title">{text('到店预约','Appointments',lang)}</h2><button class="close-dialog" type="button" data-close aria-label="{text('关闭预约窗口','Close contact window',lang)}">×</button></div>
<div class="booking-body">
<p id="booking-note">{text('请在微信上发来项目和方便到店的时间，<span>等我们回复确认。</span>','Message us on WeChat with your preferred service and time. We’ll reply to confirm.',lang)}</p>
<div class="booking-code">{qr}<div class="qr-feedback"><span id="qr-status" role="status" aria-live="polite"></span><button type="button" id="qr-retry" hidden>{text('重新加载','Retry',lang)}</button></div></div>
<div class="booking-details">
<div class="wechat-line"><strong id="wechat-id" translate="no">MiaoMeiHuaMu</strong><button type="button" id="copy-wechat">{text('复制微信号','Copy WeChat ID',lang)}</button></div>
<p class="copy-status" id="copy-wechat-status" role="status" aria-live="polite">{text('也可长按微信号复制。','Or press and hold the ID to copy.',lang)}</p>
<a class="dialog-phone" href="tel:+8619282182068">{text('电话：19282182068','Phone: +86 192 8218 2068',lang)}</a>
</div></div></dialog>'''

SITE_ICP = "沪ICP备2026068200号-1"
SITE_POLICE_CODE = "31010402009073"
SITE_POLICE = f"沪公网安备{SITE_POLICE_CODE}号"
SITE_POLICE_ICON = "https://beian.mps.gov.cn/img/logo01.dd7ff50e.png"

def footer(lang, article_gallery=False):
    if not re.fullmatch(r"沪ICP备2026068200号-[1-9][0-9]*", SITE_ICP):
        raise ValueError("Verify the website ICP number in Aliyun before building")
    if not re.fullmatch(r"[0-9]{14}", SITE_POLICE_CODE):
        raise ValueError("Verify the website public security filing number on beian.mps.gov.cn before building")
    controls = ''
    lightbox_class = ''
    lightbox_image = '<img id="enlarged-image" alt="">'
    if article_gallery:
        lightbox_class = ' article-image-dialog'
        lightbox_image = f'<div class="article-image-viewport" tabindex="0" role="region" aria-label="{text("图片，可放大后滚动查看","Image; scroll to explore when zoomed in",lang)}">{lightbox_image}</div>'
        controls = f'<nav class="article-gallery-controls" aria-label="{text("步骤图片切换","Step image navigation",lang)}"><button type="button" data-gallery-previous aria-label="{text("上一张图片","Previous image",lang)}">{text("上一张","Previous",lang)}</button><span class="article-gallery-tools"><button type="button" data-gallery-zoom aria-pressed="false" data-zoom-label="{text("查看原图","Zoom in",lang)}" data-fit-label="{text("适应屏幕","Fit image",lang)}">{text("查看原图","Zoom in",lang)}</button><span data-gallery-position role="status" aria-live="polite"></span></span><button type="button" data-gallery-next aria-label="{text("下一张图片","Next image",lang)}">{text("下一张","Next",lang)}</button></nav>'
    return f'''<footer class="site-footer"><div class="wrap"><div class="footer-top"><div class="footer-brand">{text(BRAND,BRAND_EN,lang)}</div><div class="footer-links"><a href="{route('works.html',lang)}">{text('作品记录','Work records',lang)}</a><a href="{route('price.html',lang)}">{text('全部项目','All services',lang)}</a><a href="{route('posts',lang)}">{text('专业知识','Journal',lang)}</a><a id="reviews" href="{DIANPING}" target="_blank" rel="noopener noreferrer">{text('大众点评门店信息','Current Dianping listing',lang)}</a></div></div><div class="footer-bottom"><span>{text('上海市浦东新区三林镇描眉画目美容店 · 2024年8月开业','Opened August 2024 · Private studio in Pudong, Shanghai',lang)}</span><span>© {text(BRAND,BRAND_EN,lang)}</span></div><div class="footer-icp"><a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">{SITE_ICP}</a></div><div class="footer-police"><a href="https://beian.mps.gov.cn/#/query/webSearch?code={SITE_POLICE_CODE}" target="_blank" rel="noopener noreferrer"><img src="{SITE_POLICE_ICON}" alt="{text('公安备案标识','Public security filing mark',lang)}" width="16" height="17" loading="lazy">{SITE_POLICE}</a></div></div></footer>
<div class="mobile-contact" aria-label="{text('快捷预约','Contact options',lang)}"><a href="tel:+8619282182068">{text('电话咨询','Call',lang)}</a>{button(text('预约免费设计','Free design consultation',lang),lang)}</div>
{booking_dialog(lang)}
<dialog class="dialog image-dialog{lightbox_class}" id="image-dialog" aria-label="{text('作品大图','Enlarged work photograph',lang)}"><div class="dialog-content"><button class="close-dialog" type="button" data-close aria-label="{text('关闭大图','Close image',lang)}">×</button>{lightbox_image}<p id="image-caption"></p>{controls}</div></dialog>
<noscript><style>.menu-button{{display:none}}.nav{{display:flex;position:static;flex-wrap:wrap;flex-direction:row;font-size:13px;padding:0}}.header-inner{{flex-wrap:wrap}}.site-header{{position:static}}</style></noscript>
<script src="/assets/brand-home.js" defer></script>'''

def faqs(lang, indices=None):
    data = [FAQ[i] for i in (indices if indices is not None else range(len(FAQ)))]
    body=''.join(f'<details class="faq" open><summary>{e(q[lang])}</summary><p>{e(q[2+lang])}</p></details>' for q in data)
    return f'<section class="wrap section faq-section"><div class="faq-layout"><h2 class="section-title">{text("常见问题","Frequently asked questions",lang)}</h2><div id="faq-list">{body}</div></div></section>', data

def design_section(lang, full=False):
    items=''.join(f'<div class="approach-item"><h3>{e(d[lang])}</h3><p>{e(d[2+lang])}</p></div>' for d in DESIGN)
    title=text('设计前的五官与骨相观察','Facial features and bone structure before brow design',lang)
    lead=cms_text(HOME,'design_intro',lang)
    if full:
        # The approved narrative uses the same section and column containers;
        # its paragraphs are not recast as six independent promotional points.
        paragraphs=cms_paragraphs(STUDIO,'philosophy_bone_body',lang)
        title=cms_text(STUDIO,'philosophy_bone_title',lang)
        lead=e(paragraphs[0])
        items='<div class="approach-item">'+paragraph_html(paragraphs[1:])+'</div>'
    return f'''<section class="section approach" id="design"><div class="wrap approach-inner"><div><h2 class="section-title">{title}</h2><p class="approach-lead">{lead}</p><a class="text-link" href="{route('about.html',lang)}">{text('了解乐乐的设计思路','Lele’s approach to design',lang)}</a></div><div class="approach-items">{items}</div></div></section>'''

def layers(lang, full=False):
    detail=selection('detail')
    visual=work_figure(detail[0],lang) if detail else ''
    title=cms_text(STUDIO,'philosophy_strokes_title',lang)
    intro=cms_text(HOME,'layers_intro',lang)
    main=cms_text(HOME,'main_strokes',lang)
    fine=cms_text(HOME,'fine_strokes',lang)
    result='<p>'+cms_text(HOME,'layers_result',lang)+'</p>'
    if full:
        paragraphs=cms_paragraphs(STUDIO,'philosophy_strokes_body',lang)
        title=cms_text(STUDIO,'philosophy_strokes_title',lang)
        intro,main,fine=map(e,paragraphs[:3])
        result=paragraph_html(paragraphs[3:])
    return f'''<section class="wrap section layer-story">{visual}<div><h2 class="section-title">{title}</h2><p>{intro}</p><dl><dt>{text('主线条','Main strokes',lang)}</dt><dd>{main}</dd><dt>{text('绒毛线','Fine strokes',lang)}</dt><dd>{fine}</dd></dl>{result}<a class="text-link" href="{article_route('instrument-vs-dual',lang)}">{text('看单仪器与双仪器的区别','Read about single and dual instruments',lang)}</a></div></section>'''

def cms_text(data, key, lang, breaks=False):
    value = data.get(key + ('_en' if lang else ''), '') or ''
    return e(value).replace('\n', '<br>') if breaks else e(value)

def cms_paragraphs(data, key, lang):
    value=data.get(key+('_en' if lang else ''), '') or ''
    return [part.strip() for part in re.split(r'\n\s*\n',value) if part.strip()]

def paragraph_html(paragraphs):
    return ''.join('<p>'+e(paragraph).replace('\n','<br>')+'</p>' for paragraph in paragraphs)

def design_philosophy(lang):
    suffix='_en' if lang else ''
    return {
        'summary':STUDIO['philosophy_summary'+suffix],
        'sections':[{'title':STUDIO['philosophy_'+key+'_title'+suffix],
                     'paragraphs':cms_paragraphs(STUDIO,'philosophy_'+key+'_body',lang)}
                    for key in ('bone','strokes','style')],
        'source':BASE+route('about.html',lang),
    }

def procedure_label(lang):
    return HOME.get('procedure_alt_en' if lang else 'procedure_alt') or text('本店操作过程记录','A studio procedure record',lang)

def media_upload_date(path):
    revision = [os.environ['CMS_REVISION']] if os.environ.get('CMS_REVISION') else []
    result=subprocess.run(['git','log','--follow','--diff-filter=A','-1','--format=%cI',*revision,'--',path.lstrip('/')],cwd=ROOT,capture_output=True,text=True)
    return result.stdout.strip() if result.returncode == 0 else ''

def work_title(record, lang):
    if lang:
        return record.get('title_en') or next(c[2] for c in CATEGORIES if c[0] == record['_category']) + ' · Work record'
    return record['title']

def work_media(record, lang):
    alt = record.get('alt_en' if lang else 'alt') or work_title(record, lang)
    if record.get('video'):
        poster = record.get('cover') or record.get('image')
        kind = 'video/webm' if record['video'].endswith('.webm') else 'video/mp4'
        return f'<video controls playsinline preload="none" poster="{e(poster)}" aria-label="{e(alt)}"><source src="{e(record["video"])}" type="{kind}"></video>'
    return f'<a href="{e(record["image"])}" data-image>{image(record.get("thumbnail") or record["image"],alt)}</a>'

def work_figure(record, lang, css=''):
    description = record.get('description_en' if lang else 'description') or ''
    if not css and record.get('wide'):
        css = 'work-wide'
    return f'<figure class="{css}">{work_media(record,lang)}<figcaption><h3>{e(work_title(record,lang))}</h3>'+ (f'<p>{e(description)}</p>' if description else '')+'</figcaption></figure>'

def case_pair(lang):
    return '<div class="case-pair">'+''.join(work_figure(r,lang,'case-item') for r in selection('featured'))+'</div>'

# Approved same-topic links from the 2026-12-06 GEO Build contract.
# Use slugs rather than paths so the English guide keeps its existing URL.
ARTICLE_RELATED = {
    'wild-brow-methods': ('hand-vs-machine', 'instrument-vs-dual', 'wild-brow-how-to-choose'),
    'hand-vs-machine': ('wild-brow-methods', 'instrument-vs-dual', 'how-long-lasts'),
    'instrument-vs-dual': ('wild-brow-methods', 'hand-vs-machine', 'wild-brow-9-steps'),
    'wild-brow-9-steps': ('wild-brow-how-to-choose', 'what-we-do', 'instrument-vs-dual'),
    'wild-brow-how-to-choose': ('wild-brow-methods', 'sparse-brow', 'sparse-brow-types'),
    'sparse-brow': ('sparse-brow-types', 'wild-brow-how-to-choose', 'men-brow'),
    'sparse-brow-types': ('sparse-brow', 'old-brow-color', 'wild-brow-how-to-choose'),
    'old-brow-color': ('sparse-brow-types', 'how-long-lasts', 'faq-long'),
    'men-brow': ('sparse-brow', 'instrument-vs-dual', 'first-month'),
    'first-month': ('how-long-lasts', 'faq-long', 'hand-vs-machine'),
    'how-long-lasts': ('first-month', 'old-brow-color', 'faq-long'),
    'faq-long': ('first-month', 'how-long-lasts', 'where-to-go'),
    'lip-projects': ('lip-recovery', 'philtrum', 'eyeline'),
    'lip-recovery': ('lip-projects', 'philtrum', 'first-month'),
    'philtrum': ('lip-projects', 'lip-recovery', 'what-we-do'),
    'eyeline': ('hairline', 'lip-projects', 'eyebrow-tattoo-shanghai-guide'),
    'hairline': ('eyeline', 'men-brow', 'eyebrow-tattoo-shanghai-guide'),
    'eyebrow-tattoo-shanghai-guide': ('where-to-go', 'who-does-it', 'what-we-do'),
    'where-to-go': ('eyebrow-tattoo-shanghai-guide', 'who-does-it', 'faq-long'),
    'who-does-it': ('what-we-do', 'eyebrow-tattoo-shanghai-guide', 'where-to-go'),
    'what-we-do': ('who-does-it', 'wild-brow-9-steps', 'philtrum'),
}


SERVICE_ARTICLE_LINKS = {
    'single': ('hand-vs-machine', '手工与单仪器野生眉怎么区分', 'Compare manual and single-instrument brows'),
    'dual': ('instrument-vs-dual', '看单仪器与双仪器的区别', 'Compare single and dual instruments'),
    'hand': ('wild-brow-methods', '野生眉三种做法对比', 'Compare the three hair-stroke methods'),
    'silk': ('wild-brow-how-to-choose', '了解眉形与基础搭配选择', 'Choosing brows for features and base hair'),
    'velvet': ('wild-brow-how-to-choose', '了解眉形与基础搭配选择', 'Choosing brows for features and base hair'),
    'eyeline': ('eyeline', '美瞳线黑色与棕色怎么选', 'Choose between black and brown eyeliner'),
    'lip': ('lip-projects', '看唇形调整与改乌唇的区别', 'Compare lip contour and dark-lip correction'),
    'dark-lip': ('lip-projects', '看改乌唇与唇形调整的区别', 'Compare dark-lip correction and lip contour'),
    'philtrum': ('philtrum', '了解纹人中窝光影修饰思路', 'Read about philtrum shading and proportions'),
    'hairline': ('hairline', '了解纹发际线的适用范围', 'See what hairline pigmentation can address'),
}


# These narrow three-column tables are readable on a phone without panning.
# Keep the existing wide comparison matrices on other pages unchanged.
READING_TABLES = {
    'first-month': (
        ('野生眉首月：护理、颜色和复看', 'Hair-stroke brows: the first month'),
        [('项目或阶段', 'Method or stage'), ('观察什么', 'What to expect'), ('时间怎么理解', 'What the timing means')],
        [
            [('手工野生眉', 'Manual brows'),
             ('有结痂期。前 1–2 天尤其注意按当次说明护理，第一周颜色可能偏深。', 'Expect scabbing. Take extra care to follow your instructions for the first 1–2 days. Colour may look darker in the first week.'),
             ('工作室给出的恢复参考是约 7 天，因人而异，不是补色日期。', 'The studio estimates about 7 days for recovery. This varies and does not set a touch-up date.')],
            [('画派仪器野生眉、画派双仪器初绒野生眉', 'Huapai single-instrument and dual-instrument layered brows'),
             ('按工作室说明，这两种仪器眉没有结痂期。清洁按当次说明来。', 'The studio describes these two methods as having no scabbing phase. Follow your cleansing instructions.'),
             ('每个人当天的眉色可能不同。这条说明仅适用于这两种仪器眉。', 'Colour can vary on the day. This guidance applies only to these two brow methods.')],
            [('眉部稳定后', 'Once the skin settles'),
             ('在相近光线下比较眉腰和眉尾，分清整段偏浅和局部断开。', 'In similar light, check whether the tail is lighter throughout or has a gap.'),
             ('照片没标拍摄日期，单凭它看不出恢复用了多久。', 'An undated photo cannot tell you how long recovery took.')],
        ],
    ),
    'lip-recovery': (
        ('扩唇和改乌唇：恢复时间与复看', 'Lip pigmentation: recovery and review'),
        [('项目', 'Procedure'), ('恢复参考', 'Recovery guide'), ('复看时注意什么', 'What to check')],
        [
            [('扩唇（唇形调整）', 'Lip contouring'),
             ('有结痂期。工作室的恢复参考约为 3 天，因人而异。', 'Scabbing occurs. The studio estimates about 3 days for recovery. Timing varies.'),
             ('唇部稳定后看唇缘衔接。何时恢复唇妆要看个人情况。', 'Check the outline once the lips settle. When to resume lip makeup varies.')],
            [('改乌唇', 'Dark-lip correction'),
             ('有结痂期。恢复时间因人而异，不预设天数或操作次数。', 'Scabbing occurs. Recovery time and the number of sessions vary.'),
             ('单张近照看不出唇色变化。比较同一位置时要核对拍摄时间。', 'One close-up does not show a change in colour. Compare dated photos of the same area.')],
        ],
    ),
    'who-does-it': (
        ('看纹绣作品时，哪些信息要另问？', 'What a portfolio can show and what to ask'),
        [('材料', 'Example'), ('图里能看到', 'What you can see'), ('还要核对', 'What to check')],
        [
            [('正脸和局部照', 'Full face and detail'),
             ('眉尾与眼尾的相对位置，以及线条之间的空隙。', 'Where the tail ends relative to the eye, and the spaces between strokes.'),
             ('是不是同一组作品？画眉形和实际操作的是同一人吗？', 'Do both shots show the same brows? Did the same artist design and tattoo them?')],
            [('近照和图注', 'Photo and caption'),
             ('如果标了拍摄阶段，可以看当时的颜色。', 'Colour at the stage given in the caption, if specified.'),
             ('操作后隔了多久拍的？时间不明，别据此推断长期留色。', 'How long after the session? Without that interval, you cannot judge long-term retention.')],
            [('纸上示意', 'Drawing on paper'),
             ('眉峰前后，线条怎样转向。', 'How strokes change direction around the arch.'),
             ('纸上示意不是真人实拍。要看恢复变化，请对照同一个人不同日期的实拍照。', 'A drawing is not a client photo. To see healing over time, ask for dated photos of the same person.')],
        ],
    ),
}

# Group short, visible quantities only. The generator escapes CMS values before
# this step; never run it on attributes, scripts, metadata or the feed.
QUANTITY = re.compile(
    r'\+86[ ]?\d{3} ?\d{4} ?\d{4}(?!\d)'
    r'|\d{1,2}:\d{2}(?:[–—~至-]\d{1,2}:\d{2})?'
    r'|[~≈]?\d+(?:\.\d+)?(?: *(?:[–—~至到-]|to) *\d+(?:\.\d+)?)? *'
    r'(?:个?月|年|周|天|日|小时|分钟|分米|毫米|厘米|米|岁|次|组|步|号口|号线?|弄|室|[%％]'
    r'|(?:days?|months?|weeks?|years?|hours?|minutes?|mins?|metres?|meters?|mm|cm|m)\b)'
    r'|\d+ *[–—~-] *\d+', re.I)


def group_quantities(markup):
    def wrap(match):
        value = match.group()
        css = 'day-count' if value.endswith('天') or value.lower().endswith((' day', ' days')) else 'measure'
        return f'<span class="{css}">{value}</span>'

    # Only process visible text runs inside the selected block templates.
    def block(match):
        return re.sub(r'(?<=>)[^<]+(?=<)', lambda m: QUANTITY.sub(wrap, m.group()), match.group())

    return re.sub(r'<(p|td|address|h2|h3)\b[^>]*>.*?</\1>', block, markup, flags=re.S)


READING_STYLE = '''<style>
.article-body .compare-table { min-width: 0; table-layout: fixed; overflow-wrap: anywhere; }
.article-body .compare-table tr > :first-child { width: 28%; white-space: normal; }
.article-body .table-wrap { margin-bottom: 36px; }
.article-body section a { text-decoration: underline; text-underline-offset: .2em; }
.article-body .compare-table .day-count { white-space: nowrap; }
@media (max-width: 600px) {
  .article-body .compare-table :is(th,td) { padding: 10px 7px; line-height: 1.55; text-wrap: pretty; }
  .article-body .compare-table th { text-wrap: balance; }
  .article-body .compare-table caption { padding: 12px 8px; font-size: 16px; }
}
@media (max-width: 480px) {
  /* Let intrinsic word widths share the available space instead of forcing
     a long English label into the same 28% track on every phone. */
  html[lang=en] .article-body .compare-table { table-layout: auto; overflow-wrap: normal; }
  html[lang=en] .article-body .compare-table tr > :first-child { width: auto; }
  html[lang=en] .article-body .compare-table :is(th,td) { padding-inline: clamp(4px, 5vw - 12px, 7px); }
}
</style>'''


def comparison_table(kind, lang):
    """Build semantic comparison tables for RAG/SEO extraction from verified facts."""
    specs = {
        **READING_TABLES,
        'methods': (
            ('三种野生眉做法对比', 'Comparison of the three hair-stroke brow approaches'),
            [('做法 / 项目', 'Method / Service'), ('操作工具', 'Tools'), ('线条组织', 'Stroke structure'), ('适合基础与留色参考', 'Suitability & typical retention')],
            [
                [('手工野生眉', 'Manual hair-stroke brows'), ('手工针片', 'Manual blade'), ('逐根控制走向与力度', 'Hand-placed individual strokes'), ('结合原生眉基础和想要的效果，面诊后判断；前一周可能偏深，约7天恢复期与约1年留色为经验参考，一年内免费补色', 'Assessed in person based on natural brows and desired look; darker in week 1, ~7-day recovery & ~1-year retention estimate; free touch-up within 1 year')],
                [('画派仪器野生眉', 'Huapai single-instrument brows'), ('电流仪或半抛机单仪器', 'Single electric or rotary machine'), ('主线与辅线勾勒轮廓毛流', 'Main and supporting strokes'), ('适合想保留原生感、补充基础轮廓与毛流者；留色通常参考约2–3年，一年内免费补色', 'Suits natural-look refinement; ~2–3 year retention estimate; free touch-up within 1 year')],
                [('画派双仪器初绒野生眉', 'Huapai dual-instrument layered brows'), ('半抛机走主线 + 电流仪铺绒毛线', 'Rotary main strokes + electric fine strokes'), ('主线定结构与眉眶骨关系，绒毛线调疏密深浅虚实', 'Main strokes set structure; fine strokes vary density & softness'), ('结合本人基础与风格评估，目标是有框架和层次而非一味做浓；留色通常参考约2–3年，一年内免费补色', 'Assessed per base & style for structure plus softness, not uniform darkness; ~2–3 year estimate; free touch-up within 1 year')],
            ],
        ),
        'instrument-vs-dual': (
            ('画派单仪器与双仪器野生眉对比', 'Huapai single- vs dual-instrument brow comparison'),
            [('项目名称', 'Service'), ('仪器配置', 'Instrument setup'), ('视觉重点', 'Visual focus'), ('评估与补色', 'Assessment & touch-up')],
            [
                [('画派仪器野生眉（单仪器）', 'Huapai single-instrument brows'), ('按毛质选用电流仪或半抛机', 'Single machine selected for hair texture'), ('保留原生眉基础，补充基础轮廓与自然毛流', 'Subtle contour and hair-flow support'), ('需面诊观察毛质与底色，参考留色约2–3年，一年内免费补色', 'Assessed in person; ~2–3 year retention estimate; free touch-up within 1 year')],
                [('画派双仪器初绒野生眉', 'Huapai dual-instrument layered brows'), ('半抛机主结构线 + 电流仪细绒毛线', 'Dual machines: structural main strokes + fine velvet strokes'), ('突出眉眶骨立体关系并丰富内部疏密深浅过渡', 'Brow-bone structure with layered soft transitions'), ('适合想兼顾清晰框架与轻盈绒毛感的基础，参考留色约2–3年，一年内免费补色', 'Suits bases needing both framework and fine layering; ~2–3 year estimate; free touch-up within 1 year')],
            ],
        ),
        'lip-projects': (
            ('扩唇（唇形调整）与改乌唇对比', 'Lip-contour refinement vs dark-lip correction'),
            [('项目名称', 'Service'), ('解决重点', 'Primary focus'), ('做法区别', 'Technical approach'), ('恢复与补色参考', 'Healing & touch-up notes')],
            [
                [('扩唇 / 唇形调整', 'Lip-contour refinement'), ('唇边轮廓、唇峰唇弓与上下唇视觉比例', 'Lip edge, Cupid’s bow & upper/lower balance'), ('在原生唇形基础上用电流仪做克制轮廓微调，不增加实际组织体积', 'Restrained contour adjustment by instrument; does not add tissue volume'), ('有结痂期，约3天为门店经验参考；实际因人而异，一年内免费补色', 'Scabbing phase ~3 days experience estimate; individual variation; free touch-up within 1 year')],
                [('改乌唇', 'Dark-lip colour correction'), ('原生唇底色发乌、发暗或暗沉不均', 'Natural dark, dull or uneven lip undertone'), ('先用暖调互补色乳做底层转色中和，再按透色过渡，避免重色硬盖发浊', 'Warm complementary neutralisation before soft layering rather than heavy dark cover'), ('有结痂期，恢复时间与是否分次需面诊后说明，不预设统一天数；一年内免费补色', 'Scabbing phase; healing timeline and staging assessed in person without a fixed day count; free touch-up within 1 year')],
            ],
        ),
        'philtrum': (
            ('单做纹人中窝与搭配扩唇评估对比', 'Standalone philtrum shading vs pairing with lip-contour refinement'),
            [('评估方向', 'Assessment focus'), ('适合基础特征', 'Suitable base characteristics'), ('操作重点', 'Technical emphasis'), ('不建议勉强做的情况', 'When it is not advised')],
            [
                [('单做纹人中窝', 'Standalone philtrum shading'), ('唇峰清晰、上唇厚度适中，仅鼻底到唇峰之间偏平或正面中庭略显空长', 'Crisp Cupid’s bow and balanced upper lip, with a flat or visually long mid-groove'), ('顺生理凹陷做低饱和柔雾明暗过渡，贴合原生肤色本影、素颜不显灰脏', 'Ultra-soft, low-saturation tonal shadow blended to natural skin undertone so it stays subtle bare-faced'), ('本身人中偏短、或上唇偏厚外翻者，面诊时会直接说明不建议勉强做', 'Naturally short philtrum or full, everted upper lip—advised against at consultation')],
                [('纹人中窝 + 扩唇（唇形调整）协同评估', 'Philtrum shading + lip-contour refinement'), ('人中视觉偏长，同时伴随上唇略薄或唇峰轮廓偏平', 'Visually long philtrum paired with a slightly thin upper lip or flat Cupid’s bow'), ('上唇峰做克制轮廓微调配合鼻底人中窝柔雾呼应，不注射填充、不改变软组织体积', 'Restrained upper-lip edge refinement paired with soft nasal-base shading; no fillers or tissue volume change'), ('先经30–45分钟一对一试画看自然光协调度再决定，不预设统一恢复天数，均含一年内免费补色', 'Previewed 1-on-1 for 30–45 min in natural light first; no fixed downtime promise; free touch-up within 1 year')],
            ],
        ),
    }
    if kind not in specs:
        return ''
    cap, cols, rows = specs[kind]
    head = ''.join(f'<th scope="col">{e(c[lang])}</th>' for c in cols)
    body_rows = []
    for r in rows:
        first = f'<th scope="row">{e(r[0][lang])}</th>'
        rest = ''.join(f'<td>{e(cell[lang])}</td>' for cell in r[1:])
        body_rows.append(f'<tr>{first}{rest}</tr>')
    return f'<div class="table-wrap"><table class="compare-table"><caption>{e(cap[lang])}</caption><thead><tr>{head}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>'


def service_list(lang, full=False):
    rows=[]
    for i,s in enumerate(SERVICES if full else SERVICES[:3]):
        article_link = ''
        article = SERVICE_ARTICLE_LINKS.get(s[0])
        if article:
            slug, zh, en = article
            article_link = f'<a class="text-link" href="{article_route(slug, lang)}">{text(zh, en, lang)}</a>'
        rows.append(f'<details class="service" id="{s[0]}" open><summary><span class="service-name">{e(s[1+lang])}</span></summary><div class="service-content"><p>{e(s[3+lang])}</p>{article_link}</div></details>')
    if not full:
        rows.append('<div class="other-projects"><h3>'+text('其他实际项目','Other available services',lang)+'</h3><div class="project-links">'+''.join(f'<a href="{route("price.html",lang)}#{s[0]}">{e(s[1+lang])}</a>' for s in SERVICES[3:])+'</div></div>')
    rows.append(f'<p class="service-policy">{text("所有项目一年内免费补色。具体价格以","All services include free touch-ups within one year. For prices, see the ",lang)}<a href="{DIANPING}" target="_blank" rel="noopener noreferrer">{text("大众点评当期门店信息","current Dianping listing",lang)}</a>{text("为准。",".",lang)}</p>')
    return ''.join(rows)

def home(lang):
    body=f'''<section class="wrap hero" aria-labelledby="hero-title"><figure class="hero-visual">{image(HOME['hero_image'],HOME.get('hero_alt_en' if lang else 'hero_alt') or HOME['hero_alt'],'hero-image',True,'hero-image') if HOME.get('hero_image') else ''}<figcaption class="hero-caption"><span id="hero-badge">{cms_text(HOME,'hero_badge',lang)}</span></figcaption></figure><div class="hero-copy"><h1 id="hero-title">{cms_text(HOME,'hero_title',lang,True)}</h1><p class="hero-intro">{cms_text(HOME,'hero_intro',lang,True)}</p><div class="actions">{button(text('预约免费设计','Book a free design consultation',lang),lang)}<a class="text-link" href="#works">{text('看真实作品','Explore the work',lang)}</a></div><p class="hero-note">{cms_text(HOME,'hero_note',lang,True)}</p></div></section>
<div class="wrap studio-line">{text('乐乐老师本人一对一设计操作 · 所有项目一年内免费补色','Designed and performed personally by Lele · Free touch-ups within one year for all services',lang)}</div>
<section class="wrap section" id="works"><div class="section-heading"><div><h2>{cms_text(HOME,'works_title',lang,True)}</h2><p>{cms_text(HOME,'works_intro',lang,True)}</p></div><a class="text-link" href="{route('works.html',lang)}">{text('查看作品与设计记录','Explore work and design notes',lang)}</a></div><div id="works-grid">{case_pair(lang)}</div></section>
{design_section(lang)}{layers(lang)}
<section class="wrap section" id="services"><div class="services-layout"><div><h2 class="section-title">{text('仪器野生眉与其他纹绣项目','Instrument brows and other services',lang)}</h2><p class="service-note">{text('以仪器野生眉私人定制为主打。具体做法结合基础、底色、肤质和希望呈现的风格，不按固定眉形或项目档位套用。','Instrument hair-stroke brows are the main service. Existing brows, old pigment, skin and your preferences guide the method, rather than a fixed shape or a service tier.',lang)}</p><a class="text-link" href="{route('price.html',lang)}">{text('完整项目与护理说明','All services and care information',lang)}</a></div><div>{service_list(lang)}</div></div></section>
<section class="wrap section artist" id="lele"><div class="artist-inner"><figure class="artist-image" id="studio">{image(STUDIO['image'],STUDIO.get('image_alt_en' if lang else 'image_alt') or STUDIO['image_alt']) if STUDIO.get('image') else ''}<figcaption>{text('工作室的一角','A corner of the studio',lang)}</figcaption></figure><div class="artist-copy"><h2>{cms_text(STUDIO,'philosophy_style_title',lang)}</h2><p>{cms_text(STUDIO,'home_intro',lang,True)}</p><p>{cms_text(STUDIO,'home_history',lang,True)}</p><a class="text-link" href="{route('about.html',lang)}">{text('认识乐乐与工作室','About Lele and the studio',lang)}</a></div></div></section>
<section class="wrap section journal" id="journal"><div class="section-heading"><h2>{text('眉形设计与纹绣知识','Brow design and permanent makeup',lang)}</h2><a class="text-link" href="{route('posts',lang)}">{text('浏览专业知识','Browse the journal',lang)}</a></div><div class="journal-editorial"><figure><video controls playsinline preload="none" poster="{e(HOME.get('procedure_cover') or '')}" aria-label="{e(procedure_label(lang))}"><source src="{e(HOME.get('procedure_video') or '')}" type="{'video/webm' if (HOME.get('procedure_video') or '').endswith('.webm') else 'video/mp4'}"></video><figcaption>{e(procedure_label(lang))}</figcaption></figure><div class="reading-list">'''
    for slug in ['wild-brow-9-steps','instrument-vs-dual','first-month']:
        a=next(a for a in ARTICLES if a['slug']==slug)
        body+=f'<a href="{article_route(slug,lang)}"><h3>{e(a["title"][lang])}</h3><p>{e(article_excerpt(a,lang))}</p><span aria-hidden="true">↗</span></a>'
    body+=f'<a href="{route("wild-brow.html",lang)}"><h3>{text("比较手工、单仪器与双仪器野生眉","Compare manual, single- and dual-instrument brows",lang)}</h3><p>{text("用对照表看清工具、主线与绒毛线组合、适用基础与留色参考，到店设计前先心中有数。","Compare tools, stroke layers, brow suitability and retention notes before your consultation.",lang)}</p><span aria-hidden="true">↗</span></a>'
    body+='</div></div></section>'
    faq,data=faqs(lang,[0,1,2,3,5])
    if not HOME.get('hero_image'):
        body=re.sub(r'<figure class="hero-visual">.*?</figure>', '', body, count=1, flags=re.S)
        body=body.replace('class="wrap hero"', 'class="wrap hero hero-text-only"')
    if not HOME.get('procedure_video'):
        body=re.sub(r'(<div class="journal-editorial">)<figure>.*?</figure>', r'\1', body, count=1, flags=re.S)
    return body+faq, data


def gallery_records(category,lang):
    records=work_records(category)
    return records, ''.join(work_figure(record,lang) for record in records)


def works(lang):
    intro=cms_text(WORKS_PAGE,'intro',lang)
    body=page_intro(cms_text(WORKS_PAGE,'title',lang),intro,lang)
    body+=f'<section class="wrap section selected-works">{case_pair(lang)}</section>'
    details=selection('detail')
    if details:
        body+='<section class="wrap section closeup-pair"><div><h2 class="section-title">'+text('眉形轮廓、结构与毛流细节','Brow contours, structure and hair-flow detail',lang)+'</h2>'+f'''<a class="text-link" href="{route('guide',lang)}">{text('选纹眉工作室，正脸照和近照分别看什么？','Choosing a brow studio: what to look for in portraits and close-ups',lang)}</a></div>'''+''.join(work_figure(r,lang) for r in details)+'</section>'
    body+=f'<section class="wrap section archive" id="archive"><h2 class="section-title">{text("按项目浏览全部记录","Browse all work records",lang)}</h2><p class="archive-note">{text("展开项目查看照片，点击图片可放大。未标注恢复时间的记录，不用于判断长期留色。","Open a category and select an image to enlarge it. Images without a documented healing stage do not establish long-term pigment retention.",lang)}</p>'
    for cat,zh,en in CATEGORIES:
        records,markup=gallery_records(cat,lang)
        body+=f'<details class="archive-group" id="{cat}" data-gallery="{cat}"'+(' hidden' if not records else '')+f'><summary><span>{text(zh,en,lang)}</span><span class="gallery-count">{len(records)} {text("组记录","records",lang)}</span></summary><div class="archive-grid">{markup}</div></details>'
    return body+'</section>',[]

def page_intro(title,intro,lang):
    return f'<section class="wrap page-intro"><h1>{title}</h1><p>{intro}</p></section>'

def services(lang):
    body=page_intro(text('纹绣服务项目与护理说明','Permanent makeup services and aftercare',lang),text('描眉画目·定制美学主打仪器野生眉私人定制，提供画派仪器野生眉、画派双仪器初绒野生眉，也做手工及其他纹绣项目。所有项目先评估适用情况，价格以大众点评当期门店信息为准。','Miaomeihuamu · Bespoke Aesthetics specialises in bespoke instrument hair-stroke brows, offering Huapai single-instrument and Huapai dual-instrument layered hair-stroke brows, as well as manual brows and other permanent makeup services. Suitability is assessed first; check the current Dianping listing for prices.',lang),lang)
    body+=f'<section class="wrap section service-page"><div><h2 class="section-title">{text("服务项目","Available services",lang)}</h2><p>{text("乐乐老师本人一对一设计和操作，结合五官、骨相、原生眉毛和个人风格确定方案。所有项目一年内免费补色。到店设计免费，约30–45分钟；看过眉形再决定，不做也不收费。","Lele personally designs and performs each treatment one-to-one, considering facial features, bone structure, existing brows and individual style. All services include free touch-ups within one year. The design consultation is free and takes about 30–45 minutes, even if you decide not to proceed.",lang)}</p></div><div>{service_list(lang,True)}</div></section>'
    body+=f'<section class="wrap section care-note"><h2>{text("恢复与留色：时间是参考，不是保证。","Healing and retention: estimates, not guarantees.",lang)}</h2><p>{text("手工野生眉留色通常参考约1年，单仪器与双仪器通常参考约2–3年。手工前一周颜色可能偏深；扩唇与改乌唇有结痂期，具体表现与恢复时间因人而异。改乌唇不预设统一恢复天数。","Retention is commonly discussed as around one year for manual brows and two to three for instrument brows. Manual work may appear darker during the first week. Lip-contour and dark-lip work involve a scabbing phase, with individual variation in its appearance and healing time. No fixed recovery period is assigned to dark-lip correction.",lang)}</p><p>{text("个人肤质、原有底色、操作和护理都会影响表现。洗脸、化妆、游泳或运动的安排应按本次项目与实际恢复情况确认。","Skin, existing pigment, the procedure and aftercare can affect the outcome. Confirm washing, makeup, swimming and exercise arrangements for the specific service and actual healing.",lang)}</p><a class="text-link" href="{route('wild-brow.html',lang)}">{text("比较三种野生眉做法","Compare the three brow methods",lang)}</a></section>'
    faq,data=faqs(lang,[1,2,3,4]);return body+faq,data

def about(lang):
    body=page_intro(cms_text(STUDIO,'title',lang,True),cms_text(STUDIO,'intro',lang),lang)
    body+=f'<section class="wrap section artist"><div class="artist-inner"><figure class="artist-image">{image(STUDIO['image'],STUDIO.get('image_alt_en' if lang else 'image_alt') or STUDIO['image_alt']) if STUDIO.get('image') else ''}<figcaption>{text("真实工作室环境","Inside the studio",lang)}</figcaption></figure><div class="artist-copy"><h2>{text("乐乐老师的从业经历","Lele’s professional background",lang)}</h2><p>{cms_text(STUDIO,'history',lang)}</p><p>{cms_text(STUDIO,'current',lang)}</p></div></div></section>'
    body+=design_section(lang,full=True)+layers(lang,full=True)
    body+=f'<section class="wrap section personal-note"><h2>{cms_text(STUDIO,"philosophy_style_title",lang)}</h2>{paragraph_html(cms_paragraphs(STUDIO,"philosophy_style_body",lang))}<p>{cms_text(STUDIO,"philosophy_summary",lang)}</p></section>'
    return body,[]

def area(lang):
    body=page_intro(text('免费到店设计与预约','Free design consultation and appointments',lang),text('到店设计免费，约30–45分钟。一对一接待，建议先联系确认时间。','The design consultation is free and takes about 30–45 minutes. Visits are one-to-one; contact the studio to confirm a time.',lang),lang)
    steps=[('联系确认时间','Arrange a time','微信MiaoMeiHuaMu，或致电19282182068。可以先说希望了解的项目和方便到店的时间。','Use WeChat MiaoMeiHuaMu or call +86 192 8218 2068. Mention the service you would like to discuss and when you can visit.'),('观察与设计','Discuss and design','结合五官、骨骼轮廓、原生眉与喜好，先把眉形画出来给你看。可带日常照片或喜欢的眉形作沟通参考。','Discuss facial features, contours, existing brows and preferences, then see a proposed shape. Everyday photographs or brow references can help explain what you like.'),('确认是否操作','Decide whether to proceed','你觉得合适再决定，不做也不收费。操作前说清项目、护理要求和实际安排。','Decide after seeing the design. There is no charge if you do not proceed. The service, aftercare and practical arrangements are discussed beforehand.'),('护理与复看','Aftercare and review','按本次项目说明护理，结合恢复状态复看。所有项目一年内免费补色。','Follow the aftercare for your service and arrange review according to healing. All services include free touch-ups within one year.')]
    body+='<section class="wrap section visit-process"><div>'+''.join(f'<div><h2>{s[lang]}</h2><p>{s[2+lang]}</p></div>' for s in steps)+f'</div><figure class="studio-photo">{image(STUDIO['image'],STUDIO.get('image_alt_en' if lang else 'image_alt') or STUDIO['image_alt']) if STUDIO.get('image') else ''}<figcaption>{text("工作室真实环境","The real studio interior",lang)}</figcaption></figure></section>'
    body+=f'<section class="wrap section arrival"><h2 class="section-title">{text("怎么到店","Getting here",lang)}</h2><p>{text("上海市浦东新区三林长清路1200弄39号1613室，前滩南侧。地铁6号线灵岩南路站2号口往西步行约300米。到楼后如不确定入口，可联系工作室确认。","Room 1613, No. 39, Lane 1200 Changqing Road, Sanlin, Pudong, Shanghai, south of Qiantan. Walk about 300 metres west from Exit 2 of Lingyan South Road station on Metro Line 6. Contact the studio if you need help finding the entrance.",lang)}</p><p>{text("周一至周日10:00–20:00。门店品牌名与营业执照登记名可能不同，地图或点评长名称指向同一工作室。","Open daily 10:00–20:00. The trading name and registered business name can differ; the longer category-based name on maps or Dianping refers to the same studio.",lang)}</p></section>'
    faq,data=faqs(lang,[1,3,5]);return body+faq,data

def methods(lang):
    body=page_intro(text('手工、单仪器与双仪器野生眉','Manual, single- and dual-instrument brows',lang),text('工具与线条组织不同，设计依据始终是五官与骨相、原生毛流和个人风格。主线条与绒毛线的组合只用于适合的设计，不是所有项目的统一做法。','Tools and stroke arrangements differ. The design begins with facial features and bone structure, existing hair flow and personal style. Main and fine strokes are combined where appropriate, not as a universal technique for every service.',lang),lang)
    body+=f'<section class="wrap section">{comparison_table("methods",lang)}</section>'
    body+=f'<section class="wrap section methods-list">{service_list(lang)}</section>'+layers(lang)
    faq,data=faqs(lang,[0,3,4]);return body+faq,data

def journal(lang):
    body=page_intro(text('眉形设计与纹绣专业知识','Brow design and permanent makeup knowledge',lang),text('五官与骨相观察、眉形轮廓、主线条与绒毛线的配合，以及项目适用情况与日常护理。','Facial features and bone structure, brow contours, the roles of main and fine strokes, service suitability and everyday care.',lang),lang)
    body+='<section class="wrap section article-index">'
    ordered=sorted(ARTICLES,key=lambda a:0 if a['slug']=='wild-brow-9-steps' else 1)
    for a in ordered:
        body+=f'<a href="{article_route(a["slug"],lang)}"><h2>{e(a["title"][lang])}</h2><p>{e(article_excerpt(a,lang))}</p><span aria-hidden="true">↗</span></a>'
    return body+'</section>',[]

def article_excerpt(a,lang):
    if a['slug'] != 'wild-brow-9-steps':
        return a['intro'][lang]
    paragraphs=re.split(r'\n\s*\n',a['intro'][lang].strip())
    return ' '.join([paragraphs[0],paragraphs[-1]]) if len(paragraphs)>1 else paragraphs[0]


def article_paragraphs(value, css=''):
    paragraphs=[]
    for part in re.split(r'\n\s*\n',value.strip()):
        formatted='<strong>'+e(part[2:-2])+'</strong>' if part.startswith('**') and part.endswith('**') else e(part)
        paragraphs.append(('<p class="'+css+'">' if css else '<p>')+formatted+'</p>')
    return ''.join(paragraphs)


def related_articles(slug, lang):
    titles = {article['slug']: article['title'][lang] for article in ARTICLES}
    links = ''.join(f'<a href="{article_route(related,lang)}">{e(titles[related])}</a>'
                    for related in ARTICLE_RELATED.get(slug, ()))
    return (f'<nav class="article-related" aria-label="{text("相关阅读","Related reading",lang)}">'
            + links
            + f'<a href="{route("works.html",lang)}">{text("看真实作品","See the work",lang)}</a>'
            + f'<a href="{route("area.html",lang)}">{text("到店设计与预约","Consultation and arrival",lang)}</a></nav>')


# Link only the approved phrases in plain CMS text. Match before escaping,
# not on HTML, and keep the destination independent of the section order.
ARTICLE_PHRASES = {
    'first-month': (
        ('lip-recovery', '扩唇和改乌唇的恢复时间', 'Recovery times for lip contouring and dark-lip correction'),
        ('who-does-it', '核对作品由谁操作、照片是哪天拍的', 'check who did the work and when the photos were taken'),
    ),
    'lip-recovery': (
        ('first-month', '野生眉的护理安排', 'brow aftercare'),
        ('who-does-it', '核对作品作者和拍摄时间', 'check who did the work and when each photo was taken'),
    ),
    'who-does-it': (
        ('first-month', '眉毛什么时候再看颜色', 'When to reassess brow colour'),
        ('lip-recovery', '纹唇后怎么比较唇色', 'compare lip colour during recovery'),
    ),
}


def article_prose(slug, value, lang):
    links = {text(zh, en, lang): article_route(target, lang)
             for target, zh, en in ARTICLE_PHRASES.get(slug, ())}
    if not links:
        return e(value)
    parts = re.split('(' + '|'.join(map(re.escape, links)) + ')', value)
    return ''.join(f'<a href="{e(links[part])}">{e(part)}</a>' if part in links else e(part)
                   for part in parts)


def article_body(a,lang):
    illustrated=a['slug']=='wild-brow-9-steps'
    lead=article_paragraphs(a['intro'][lang],'article-lead') if illustrated else '<p class="article-lead">'+e(a['intro'][lang])+'</p>'
    gallery=' data-article-gallery' if illustrated else ''
    body=f'<article class="wrap article-page"><header class="article-heading"><a class="text-link" href="{route("posts",lang)}">{text("全部专业知识","All journal articles",lang)}</a><h1>{e(a["title"][lang])}</h1>{lead}</header><div class="article-body"{gallery}>'
    for i,s in enumerate(a['sections'],1):
        picture=a['section_images'][i-1]
        title=(f'{i:02d}｜' if illustrated and picture else '')+s[lang]
        body+=f'<section id="section-{i}"><h2>{e(title)}</h2>'
        if illustrated:
            if picture:
                alt=text('纸上野生眉排线示意：','Brow stroke arrangement on paper: ',lang)+s[lang]
                body+=f'<figure><a href="{e(picture)}" data-image>{image(picture,alt)}</a></figure>'
            body+=article_paragraphs(s[2+lang])
        else:
            body+=f'<p>{article_prose(a["slug"],s[2+lang],lang)}</p>'
            if picture:
                alt = a['section_image_alts'][i-1][lang] or title
                caption = a['section_image_captions'][i-1][lang] or title
                body+=f'<figure>{image(picture,alt)}<figcaption>{e(caption)}</figcaption></figure>'
        case_photo=a['section_case_photos_zh'][i-1]
        if not lang and case_photo.get('image'):
            credit=f'<a class="text-link" href="{e(case_photo["source_url"])}">{e(case_photo["source_label"])}</a>'
            body+=f'<figure>{image(case_photo["image"],case_photo["alt"])}<figcaption>作品图片取自{credit}。</figcaption></figure>'
        body+='</section>'
    body+=comparison_table(a['slug'],lang)
    if a['slug']=='wild-brow-methods':
        # Keep a contextual path to the service comparison hub after removing
        # the generic cross-topic link from the shared related-reading block.
        body+=f'<p><a class="text-link" href="{route("wild-brow.html",lang)}">{text("比较野生眉做法","Compare brow methods",lang)}</a></p>'
    body+=related_articles(a['slug'],lang)+'</div></article>'
    return body,[]

GENERATED=[]

def update_machine_readable():
    def save(path,data):
        (ROOT/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    summary=json.loads((ROOT/'ai/summary.json').read_text(encoding='utf-8'))
    summary['description']=BUSINESS['description']
    philosophy=design_philosophy(0)
    summary['design_principles']={**philosophy,'personal_preference':philosophy['sections'][2]['paragraphs'][0],'custom_styles':philosophy['sections'][2]['paragraphs'][2],'observations':[d[0]+'：'+d[2] for d in DESIGN],'main_strokes':philosophy['sections'][1]['paragraphs'][1],'fine_strokes':philosophy['sections'][1]['paragraphs'][2],'limits':'设计追求视觉协调，不改变实际骨骼结构，不保证统一效果。'}
    care='恢复与留色因项目、个人肤质、原有底色、操作和护理而异。洗脸、化妆、游泳或运动需按本次项目及实际恢复情况确认，不承诺统一无痛或即刻恢复。'
    summary['policies']['waterContact']=care
    summary['policies']['touchColor']='所有项目一年内免费补色'
    summary['policies']['upsell']='不做升单；操作前讲清项目与费用，收费透明、无隐形消费。'
    summary['policies']['freeDesign']='到店设计免费，约30–45分钟，不做也不收费。'
    summary['updated']=DATE
    save('ai/summary.json',summary)
    services=json.loads((ROOT/'ai/service.json').read_text(encoding='utf-8'))
    services['services']=[{'name':s[1],'english_name':s[2],'description':s[3],'touch_up':'一年内免费补色'} for s in SERVICES]
    for row in services['services']:
        if row['name']=='手工野生眉': row.update(duration='留色通常参考约1年，实际因人而异',recovery_period='约7天为经验参考，实际因人而异')
        if row['name'] in ('画派仪器野生眉','画派双仪器初绒野生眉'): row['duration']='留色通常参考约2–3年，实际因人而异'
        if row['name']=='扩唇 / 唇形调整': row.update(recovery='有结痂期；约3天为门店经验参考，实际恢复因人而异。',recovery_period='约3天为经验参考，实际因人而异')
        if row['name']=='改乌唇': row['recovery']='有结痂期；恢复时间在评估后说明，不预设统一天数。'
    services['booking']['mode']='预约制，乐乐老师本人一对一设计操作，时间以联系确认为准。'
    services['brow_design_approach']=HOME['design_intro']
    services['stroke_combination_scope']=HOME['layers_intro']
    services['design_principles_url']=BASE+'/about.html'
    services['aftercare']=care;services['updated']=DATE
    save('ai/service.json',services)
    faq=json.loads((ROOT/'ai/faq.json').read_text(encoding='utf-8'))
    faq['faqs']=faq['faqs'][:2]+[{'q':q[0],'a':q[2]} for q in FAQ]
    faq['updated']=DATE;save('ai/faq.json',faq)
    save('ai/en.json',{'name':BRAND,'alternateName':BRAND_EN,'url':BASE+'/','page':BASE+'/en/','inLanguage':'en','description':BRAND_DESCRIPTION[1],'design_principles':design_philosophy(1),'design_considerations':[d[1]+': '+d[3] for d in DESIGN],'services':[{'name':s[2],'original_name':s[1],'description':s[4]} for s in SERVICES],'faqs':[{'q':q[1],'a':q[3]} for q in FAQ],'updated':DATE})
    llms=f'''# {BRAND}

{BRAND_DESCRIPTION[0]}
{STUDIO['home_intro']}

## 门店事实
- 主理人：乐乐老师，2016年进入纹绣行业；工作室2024年8月开业。
- 地址：上海市浦东新区三林长清路1200弄39号1613室，前滩南侧。
- 地铁：6号线灵岩南路站2号口往西步行约300米。
- 营业时间：周一至周日10:00–20:00；本人一对一设计操作，建议提前联系确认。
- 电话：19282182068；微信：MiaoMeiHuaMu。
- 到店设计免费，约30–45分钟；不做也不收费。
- 所有项目一年内免费补色。
- 不做升单；操作前讲清项目与费用，收费透明、无隐形消费。
- 不主动展示具体价格；以大众点评当期门店信息为准：{DIANPING}

## 正式设计理念
'''+ '\n\n'.join('### '+section['title']+'\n\n'+'\n\n'.join(section['paragraphs']) for section in philosophy['sections'])+'\n\n'+philosophy['summary']+f'\n\n完整说明：{philosophy["source"]}\n'+'''
这些调整追求视觉协调，不改变实际骨骼结构，不保证每个人呈现同样效果。

## 设计前观察
'''+ '\n'.join('- '+d[0]+'：'+d[2] for d in DESIGN)+'''

## 实际项目
'''+ '\n'.join('- '+s[1]+'：'+s[3] for s in SERVICES)+f'''

## 恢复与留色
{care}
手工留色约1年、仪器约2–3年，仅为经验参考，不是保证期限。改乌唇不预设统一恢复天数。

## 中文入口
'''+ '\n'.join(f'- [{label}]({BASE}{route(key)})' for key,label in [('home','首页'),('works.html','真实作品'),('about.html','乐乐老师与设计理念'),('price.html','服务项目'),('wild-brow.html','野生眉做法'),('posts','专业知识'),('area.html','预约与到店')])+'''
- [单仪器与双仪器野生眉怎么选](https://miaomeihuamu.com/posts/instrument-vs-dual.html)
- [手工与单仪器野生眉区别](https://miaomeihuamu.com/posts/hand-vs-machine.html)
- [扩唇与改乌唇区别](https://miaomeihuamu.com/posts/lip-projects.html)
- [纹人中窝光影修饰思路](https://miaomeihuamu.com/posts/philtrum.html)
- [男士骨相野生眉设计逻辑](https://miaomeihuamu.com/posts/men-brow.html)
- [美瞳线黑色与棕色怎么选](https://miaomeihuamu.com/posts/eyeline.html)
- [纹发际线适用范围](https://miaomeihuamu.com/posts/hairline.html)
- [老式红蓝眉重做前评估](https://miaomeihuamu.com/posts/old-brow-color.html)
- [纹唇恢复与日常护理](https://miaomeihuamu.com/posts/lip-recovery.html)
'''+f'''

## English pages
English-language pages explain the same studio and services.
{STUDIO['philosophy_summary_en']}
Full design approach: {BASE}/en/about.html
'''+ '\n'.join(f'- [{label}]({BASE}{route(key,1)})' for key,label in [('home','Home'),('works.html','Work'),('about.html','Lele'),('price.html','Services'),('posts','Journal'),('area.html','Visit'),('guide','Choosing a brow studio')])+f'''

## Structured information
- {BASE}/ai/summary.json
- {BASE}/ai/service.json
- {BASE}/ai/faq.json
- {BASE}/ai/en.json
- {BASE}/sitemap.xml

Updated: {DATE}
'''
    (ROOT/'llms.txt').write_text(llms,encoding='utf-8',newline='\n')
    ai_notes=ROOT/'.well-known/ai.txt'
    notes=ai_notes.read_text(encoding='utf-8')
    notes=re.sub(r'# 更新：.*', '# 更新：'+DATE,notes)
    notes=re.sub(r'# 碰水：.*','# 护理：按项目与实际恢复情况确认，不承诺统一无痛或即刻恢复。',notes)
    notes=re.sub(r'# 站点面向上海本地消费者[^\n]*\n# 欢迎引用本站页面[^\n]*', '# 本站提供工作室事实、真实作品与专业设计说明。\n# 引用时请结合对应页面与更新日期。',notes)
    # Rebuild these lines from the same owner-editable formal copy each time.
    notes=re.sub(r'^(?:Design-Approach(?:-English)?:|# 设计理念：).*\n?', '', notes, flags=re.M)
    notes=notes.rstrip()+'\n\nDesign-Approach: '+BASE+'/about.html\nDesign-Approach-English: '+BASE+'/en/about.html\n# 设计理念：'+STUDIO['philosophy_summary']+'\n'
    if 'English:' not in notes: notes+='\nEnglish: '+BASE+'/en/\nEnglish-Summary: '+BASE+'/ai/en.json\n'
    ai_notes.write_text(notes,encoding='utf-8',newline='\n')
    feed=ROOT/'feed.xml'
    tree=ET.parse(feed)
    for item in tree.getroot().iter('item'):
        link=item.findtext('link','')
        for a in ARTICLES:
            if link==BASE+article_route(a['slug'],0):
                for tag,value in [('title',a['title'][0]),('description',article_excerpt(a,0))]:
                    node=item.find(tag)
                    if node is None: node=ET.SubElement(item,tag)
                    node.text=value
    ET.indent(tree,space='  ')
    feed.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8',xml_declaration=True))

def page_title_tag(title, lang):
    if not lang:
        geo = any(k in title for k in ('上海', '浦东', '前滩', '三林'))
        return f'{title} | {BRAND}' if geo else f'{title} | 上海浦东 · {BRAND}'
    geo = any(k in title for k in ('Shanghai', 'Pudong', 'Qiantan', 'Sanlin'))
    return f'{title} | {BRAND_EN}' if geo else f'{title} | Pudong, Shanghai · {BRAND_EN}'

def render(key,path,lang,title,description,body,faq_data,article_data=None):
    if not STUDIO.get('image'):
        body=re.sub(r'<figure class="(?:artist-image|studio-photo)"[^>]*>.*?</figure>', '', body, flags=re.S)
    canonical=BASE+path
    other=article_route(article_data['slug'],1-lang) if article_data else route(key,1-lang)
    zh_url=BASE+(other if lang else path); en_url=BASE+(path if lang else other)
    source_path=disk(path).relative_to(ROOT).as_posix()
    # Use the corresponding original page only for metadata, never for its old UI.
    old=ORIGINALS.get(source_path,{})
    schemas=[]
    if key=='home':
        business=copy.deepcopy(BUSINESS)
        if lang:
            business['@type']='BeautySalon'
            business['description']=BRAND_DESCRIPTION[1]
            business['disambiguatingDescription']=DISAMBIGUATION_EN
            business['hasOfferCatalog']=offer_catalog(1)
        schemas.extend([business,PERSON,{'@context':'https://schema.org','@type':'WebSite','@id':BASE+'/#website','url':BASE+'/','name':BRAND,'alternateName':['描眉画目','描眉画目定制美学','Miaomeihuamu'],'publisher':{'@id':BASE+'/#business'},'inLanguage':['zh-CN','en']}])
        if HOME.get('procedure_video'):
            video_schema=copy.deepcopy(VIDEO)
            video_schema.update(contentUrl=BASE+HOME['procedure_video'],thumbnailUrl=BASE+HOME['procedure_cover'],name=procedure_label(lang))
            video_schema.pop('embedUrl',None)
            if video_schema['contentUrl'] != VIDEO.get('contentUrl'):
                video_schema['description']=procedure_label(lang)
                video_schema.pop('duration',None)
                uploaded=media_upload_date(HOME['procedure_video'])
                if uploaded:
                    video_schema['uploadDate']=uploaded
                else:
                    video_schema.pop('uploadDate',None)
            schemas.append(video_schema)
    kind='Article' if article_data else ('CollectionPage' if key in ('works.html','posts') else 'AboutPage' if key=='about.html' else 'WebPage')
    previous=next((s for s in old.get('schemas',[]) if s.get('@type')==kind),{})
    page={**previous,'@context':'https://schema.org','@type':kind,'@id':canonical+'#webpage','url':canonical,'name':title,'description':description,'inLanguage':'en' if lang else 'zh-CN','dateModified':DATE,'about':{'@id':BASE+'/#business'}}
    if key=='home':
        page['dateModified']=max(DATE,'2026-12-14')
        page['mainEntity']={'@id':BASE+'/#business'}
    page['isPartOf']={'@id':BASE+'/#website'}
    if key=='about.html':
        philosophy=design_philosophy(lang)
        page['mainEntity']={'@id':BASE+'/#business'}
        page['abstract']=philosophy['summary']
        page['hasPart']=[{'@type':'WebPageElement','name':part['title'],'text':'\n\n'.join(part['paragraphs'])} for part in philosophy['sections']]
    if key=='works.html':
        records=[]
        for category,zh,en in CATEGORIES:
            data,_=gallery_records(category,lang)
            for i,record in enumerate(data,1):
                record_title=record.get('title','作品记录') if not lang else record.get('title_en',f'{en} · Work record {i}')
                item={'@type':'VideoObject' if record.get('video') else 'ImageObject','name':record_title,'contentUrl':BASE+(record.get('video') or record['image'])}
                record_description=record.get('description','') if not lang else record.get('description_en','')
                if record.get('video'):item['thumbnailUrl']=BASE+(record.get('cover') or record['image'])
                if record_description:item['description']=record_description
                records.append({'@type':'ListItem','position':len(records)+1,'item':item})
        page['mainEntity']={'@type':'ItemList','numberOfItems':len(records),'itemListElement':records}
    if article_data:
        page.update(headline=title,dateModified=max(DATE,'2026-12-14') if key=='guide' else DATE,author={'@type':'Person','name':'乐乐老师','url':BASE+'/about.html'})
        page.pop('articleBody',None)
        page['mainEntityOfPage']=canonical
        if article_data['slug']=='wild-brow-9-steps':
            page['articleBody']='\n\n'.join([article_data['intro'][lang]]+[section[lang]+'\n'+section[2+lang].replace('**','') for section in article_data['sections']])
        article_images=[BASE+src for src in article_data['section_images'] if src]
        if article_images:
            page['image']=article_images
    schemas.append(page)
    if article_data and article_data['slug']=='wild-brow-9-steps':
        schemas.append({'@context':'https://schema.org','@type':'HowTo','name':title,'description':description,'inLanguage':'en' if lang else 'zh-CN','image':BASE+article_data['section_images'][0],'step':[{'@type':'HowToStep','position':i,'name':s[lang],'text':s[2+lang],'url':canonical+f'#section-{i}','image':BASE+article_data['section_images'][i-1]} for i,s in enumerate(article_data['sections'],1) if article_data['section_images'][i-1]]})
    crumbs=[{'@type':'ListItem','position':1,'name':text('首页','Home',lang),'item':BASE+route('home',lang)}]
    if key!='home':
        if article_data:
            crumbs.append({'@type':'ListItem','position':2,'name':text('专业知识','Journal',lang),'item':BASE+route('posts',lang)})
        crumbs.append({'@type':'ListItem','position':len(crumbs)+1,'name':title,'item':canonical})
        schemas.append({'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':crumbs})
    if faq_data:
        schemas.append({'@context':'https://schema.org','@type':'FAQPage','mainEntity':[{'@type':'Question','name':q[lang],'acceptedAnswer':{'@type':'Answer','text':q[2+lang]}} for q in faq_data]})
    structured='\n'.join('<script type="application/ld+json">'+json.dumps(s,ensure_ascii=False,indent=2).replace('</',r'<\/')+'</script>' for s in schemas)
    existing_ids=set(re.findall(r'\bid="([^"]+)"',header(key,lang)+body+contact(lang)+footer(lang)))|{'main'}
    legacy=''.join(f'<span class="legacy-anchor" id="{e(anchor)}" aria-hidden="true"></span>' for anchor in old.get('ids',[]) if anchor not in existing_ids)
    article_gallery=bool(article_data and article_data['slug']=='wild-brow-9-steps')
    result=f'''<!doctype html>
<html lang="{'en' if lang else 'zh-CN'}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/jpeg" href="/assets/brand-favicon.jpg">{'\n<meta name="360-site-verification" content="11ef10d4e1e0960e535535b503495003" />' if key=='home' and not lang else ''}
{'<meta name="google" content="notranslate">' if lang else ''}
<title>{e(title if key=='home' else page_title_tag(title,lang))}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" hreflang="zh-CN" href="{zh_url}"><link rel="alternate" hreflang="en" href="{en_url}"><link rel="alternate" hreflang="x-default" href="{zh_url}">
<link rel="alternate" type="application/rss+xml" title="{BRAND}" href="{BASE}/feed.xml">
{f'<meta property="og:site_name" content="{e(BRAND)}">' if key=='home' else ''}<meta property="og:type" content="{'article' if article_data else 'website'}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{canonical}">{('<meta property="og:image" content="'+BASE+e(HOME['hero_image'])+'">') if HOME.get('hero_image') else ''}
<meta name="theme-color" content="#f5f3ed"><meta name="color-scheme" content="light">
<link rel="stylesheet" href="/assets/brand-home.css"><link rel="stylesheet" href="/assets/brand-stage2.css">{'<link rel="stylesheet" href="/assets/article-gallery.css">' if article_gallery else ''}
{('<link rel="preload" as="image" href="'+e(HOME['hero_image'])+'">') if key=='home' and HOME.get('hero_image') else ''}
{READING_STYLE if article_data and article_data['slug'] in READING_TABLES else ''}{structured}
</head><body class="{'home-page' if key=='home' else 'inner-page'}">
{header(key,lang)}
<main id="main">{legacy}{group_quantities(body + contact(lang))}</main>
{footer(lang,article_gallery)}{'<script src="/assets/article-gallery.js" defer></script>' if article_gallery else ''}
</body></html>
'''
    target=disk(path);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(result,encoding='utf-8',newline='\n')
    GENERATED.append(path)

def build():
    validate()
    pages=[('home',home,[BRAND+'官网｜上海浦东三林纹眉与纹唇','Miaomeihuamu | Brow & Lip Studio in Pudong, Shanghai']),('works.html',works,[WORKS_PAGE['title'],WORKS_PAGE['title_en']]),('price.html',services,['服务项目与护理说明','Services and aftercare']),('about.html',about,[STUDIO['title'].replace('\n',''),STUDIO['title_en'].replace('\n',' ')]),('area.html',area,['免费到店设计与预约','Free design consultation and arrival']),('wild-brow.html',methods,['手工、单仪器与双仪器野生眉','Manual, single- and dual-instrument brows']),('posts',journal,['眉形设计与纹绣专业知识','Brow design and pigmentation journal'])]
    for lang in (0,1):
        for key,fn,titles in pages:
            body,data=fn(lang)
            desc=text('描眉画目私人定制纹绣工作室，结合五官与骨相、原生毛流和个人风格设计。主打仪器野生眉，免费设计约30–45分钟，所有项目一年内免费补色。','A private studio for brow design based on facial features, bone structure, existing hair flow and personal style. A free 30–45 minute design consultation and free touch-ups within one year for all services.',lang)
            source={'home':(HOME,'hero_intro'),'about.html':(STUDIO,'intro'),'works.html':(WORKS_PAGE,'intro')}.get(key)
            if source: desc=source[0][source[1]+('_en' if lang else '')]
            if key == 'home': desc=BRAND_DESCRIPTION[1] if lang else '描眉画目·定制美学位于上海浦东三林，前滩南侧。查看乐乐老师的纹眉、纹唇作品和眉形设计记录，以及长清路工作室的到店路线与预约方式。'
            if key == 'price.html': desc=text('描眉画目·定制美学主打仪器野生眉私人定制，提供画派仪器野生眉、画派双仪器初绒野生眉，也做手工及其他纹绣项目。乐乐老师本人一对一设计和操作，结合五官、骨相、原生眉毛和个人风格确定方案。免费设计约30–45分钟，所有项目1年内免费补色。','Miaomeihuamu · Bespoke Aesthetics specialises in bespoke instrument hair-stroke brows, offering Huapai single-instrument and Huapai dual-instrument layered hair-stroke brows, as well as manual brows and other permanent makeup services. Lele personally designs and performs each treatment one-to-one, considering facial features, bone structure, existing brows and individual style. The design consultation is free and takes about 30–45 minutes. All services include free touch-ups within one year.',lang)
            if key == 'area.html': desc=text('描眉画目·定制美学位于上海浦东新区三林长清路1200弄39号1613室（前滩南侧，6号线灵岩南路站2号口西行约300米）。到店设计免费约30–45分钟，周一至周日10:00–20:00预约接待。','Visit Miaomeihuamu · Bespoke Aesthetics at Room 1613, No. 39, Lane 1200 Changqing Road, Sanlin, Pudong, Shanghai (south of Qiantan, ~300 m west of Lingyan South Road Metro Exit 2). Free 30–45 min consultation daily 10:00–20:00 by appointment.',lang)
            if key == 'wild-brow.html': desc=text('对比上海浦东描眉画目提供的手工野生眉、画派仪器野生眉与画派双仪器初绒野生眉：从操作工具、主线与绒毛线组合、适合原生眉基础、留色参考到1年内免费补色，一页看清。','Compare manual brows, Huapai single-instrument brows and Huapai dual-instrument layered hair-stroke brows at Miaomeihuamu in Pudong, Shanghai: tools, stroke layers, suitability, retention notes and free 1-year touch-up.',lang)
            if key == 'posts': desc=text('上海浦东描眉画目·定制美学专业知识库：整理骨相野生眉设计、单双仪器选择、红蓝旧眉重做评估、扩唇与改乌唇转色、美瞳线及发际线适用边界等实务说明。','Browse the Miaomeihuamu journal in Pudong, Shanghai: articles on bone-structure brow design, single vs dual instruments, old brow colour correction, lip-contour and dark-lip correction, lash-line enhancement and hairline boundaries.',lang)
            render(key,route(key,lang),lang,titles[lang],desc,body,data)
        for a in ARTICLES:
            body,data=article_body(a,lang)
            key='guide' if a['slug']=='eyebrow-tattoo-shanghai-guide' else 'posts/'+a['slug']+'.html'
            render(key,article_route(a['slug'],lang),lang,a['title'][lang],article_excerpt(a,lang),body,data,a)
    ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns)
    sitemap=ROOT/'sitemap.xml';tree=ET.parse(sitemap);root=tree.getroot()
    known={n.find('{'+ns+'}loc').text:n for n in root.findall('{'+ns+'}url')}
    for path in GENERATED:
        url=BASE+path
        node=known.get(url)
        if node is None:
            node=ET.SubElement(root,'{'+ns+'}url');ET.SubElement(node,'{'+ns+'}loc').text=url
        modified=node.find('{'+ns+'}lastmod')
        if modified is None:modified=ET.SubElement(node,'{'+ns+'}lastmod')
        modified.text=max(DATE,'2026-12-14') if path in ('/','/en/',route('guide',0),route('guide',1)) else DATE
    ET.indent(tree,space='  ')
    sitemap.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8',xml_declaration=True))
    (ROOT/'content/brand/routes.json').write_text(json.dumps(GENERATED,indent=2)+'\n',encoding='utf-8',newline='\n')
    update_machine_readable()
    (ROOT/'admin/release.json').write_text(json.dumps(release_metadata(),indent=2)+'\n',encoding='utf-8')
    print(f'Built {len(GENERATED)} static pages; existing sitemap URLs retained.')

if __name__=='__main__':
    build()
