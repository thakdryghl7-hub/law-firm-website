# -*- coding: utf-8 -*-
"""성공사례 빌드 스크립트 — content/success-*-cases.json(단일 원본)에서
   ① 목록 페이지 카드 그리드(마커 사이) ② 개별 상세 페이지(cases/*.html) ③ sitemap.xml 항목을 생성.
   review_status가 'approved'가 아닌 사건은 빌드에서 제외한다."""
import json, io, re, os, html as H, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
SITE = 'https://cheongbyeon.co.kr'
BIZ_ADDR = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'content/business-info.json'), encoding='utf-8'))['address_display']

OK_STATUS = {'approved', 'copy_completed', 'copy_completed_source_limited', 'published'}

FIELDS = {
    'family': {
        'json': 'content/success-family-cases.json',
        'list_page': 'success-family.html',
        'list_label': '이혼·가사 성공사례',
        'eyebrow': 'Family & Inheritance',
        'pillar': {'url': '/family.html', 'label': '이혼 · 가사 업무분야'},
        'center': {'url': 'https://divorce.cheongbyeon.co.kr/', 'label': '이혼 · 가사 전담센터'},
        'colors': {'c_badge': '#f9a8d4', 'c_dark': '#be185d',
                   'btn_bg': 'bg-pink-600 hover:bg-pink-500',
                   'tag_hover': 'hover:border-pink-400 hover:text-pink-700'},
        'lead_label': 'case_detail_phone',
    },
    'school': {
        'json': 'content/success-school-cases.json',
        'list_page': 'success-school.html',
        'list_label': '학교폭력 성공사례',
        'eyebrow': 'School Violence',
        'pillar': {'url': '/school.html', 'label': '학교폭력 업무분야'},
        'center': {'url': 'https://school.cheongbyeon.co.kr/', 'label': '학교폭력 전담센터'},
        'colors': {'c_badge': '#6ee7b7', 'c_dark': '#047857',
                   'btn_bg': 'bg-emerald-600 hover:bg-emerald-500',
                   'tag_hover': 'hover:border-emerald-400 hover:text-emerald-700'},
        'lead_label': 'case_detail_school_phone',
    },
    'criminal': {
        'json': 'content/success-criminal-cases.json',
        'list_page': 'success-criminal.html',
        'list_label': '형사 성공사례',
        'eyebrow': 'Criminal Defense',
        'pillar': {'url': '/criminal.html', 'label': '형사 업무분야'},
        'center': {'url': 'https://blog.naver.com/cheong_byeon', 'label': '청변 블로그'},
        'colors': {'c_badge': '#94a3b8', 'c_dark': '#334155',
                   'btn_bg': 'bg-slate-600 hover:bg-slate-500',
                   'tag_hover': 'hover:border-slate-400 hover:text-slate-800'},
        'lead_label': 'case_detail_criminal_phone',
    },
    'civil': {
        'json': 'content/success-civil-cases.json',
        'list_page': 'success-civil.html',
        'list_label': '민사·부동산 성공사례',
        'eyebrow': 'Civil & Real Estate',
        'pillar': {'url': '/civil.html', 'label': '민사 · 부동산 업무분야'},
        'center': {'url': 'https://blog.naver.com/cheong_byeon', 'label': '청변 블로그'},
        'colors': {'c_badge': '#93c5fd', 'c_dark': '#1e3a8a',
                   'btn_bg': 'bg-blue-600 hover:bg-blue-500',
                   'tag_hover': 'hover:border-blue-400 hover:text-blue-700'},
        'lead_label': 'case_detail_civil_phone',
    },
    'admin': {
        'json': 'content/success-admin-cases.json',
        'list_page': 'success-admin.html',
        'list_label': '노동·행정 성공사례',
        'eyebrow': 'Labor & Administrative',
        'pillar': {'url': '/about.html', 'label': '청변 변호사 소개'},
        'center': {'url': 'https://blog.naver.com/cheong_byeon', 'label': '청변 블로그'},
        'colors': {'c_badge': '#fcd34d', 'c_dark': '#b45309',
                   'btn_bg': 'bg-amber-600 hover:bg-amber-500',
                   'tag_hover': 'hover:border-amber-400 hover:text-amber-700'},
        'lead_label': 'case_detail_admin_phone',
    },
}

def esc(t):
    return H.escape(t, quote=True)

def kind_of(badge):
    return '결정문' if any(k in badge for k in ('결정', '수리', '인용', '성립')) else '판결문'

def tags_of(c):
    # 사건 유형을 '·' 단위로만 분리 (공백 분리 시 '측' 같은 부스러기 태그 발생)
    parts = [p.strip().replace(' ', '') for p in c['type_label'].split('·') if p.strip()]
    seen, out = set(), []
    for p in parts:
        if p not in seen:
            seen.add(p); out.append(p)
    return out

def related_cases(c, cases, n=3):
    prim = c['filter_categories'][0]
    pool = [x for x in cases if x['id'] != c['id'] and prim in x['filter_categories']]
    pool.sort(key=lambda x: abs(x['success_case_no'] - c['success_case_no']))
    return pool[:n]

# ──────────────────────────── 목록 카드 ────────────────────────────
def build_cards(cases):
    cards = []
    for c in cases:
        no = '%02d' % c['success_case_no']
        alt = (c.get('seo') or {}).get('image_alt') or c['image']['alt_existing'] or c['title']
        cards.append('''        <a class="scard" href="/cases/%s.html" data-cats="%s" id="case-%s">
            <span class="cimg">
                <img src="%s" alt="%s" loading="lazy">
                <span class="bdg">%s</span>
            </span>
            <span class="meta">
                <span class="no">Success Case</span>
                <h2>%s</h2>
                <span class="tp">%s</span>
                <span class="mmore">사건 자세히 보기 +</span>
            </span>
            <span class="sover" aria-hidden="true"><span class="splus">+</span><span class="stxt">사건 자세히 보기</span></span>
        </a>''' % (c['id'], ' '.join(c['filter_categories']), no,
                   c['image']['file'], esc(alt), esc(c['badge']), esc(c['title']), esc(c['type_label'])))
    return '        <div class="cgrid">\n' + '\n'.join(cards) + '\n        </div>'

def build_list_ld(f, cases):
    items = ',\n'.join(
        '        {"@type": "ListItem", "position": %d, "name": %s, "url": "%s/cases/%s.html"}'
        % (c['success_case_no'], json.dumps(c['title'], ensure_ascii=False), SITE, c['id']) for c in cases)
    return '''    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "CollectionPage",
      "name": "%s - 법률사무소 청변",
      "url": "%s/%s",
      "about": {"@id": "https://cheongbyeon.co.kr/#office"},
      "description": "법률사무소 청변이 수행한 실제 사건 수행 기록 — %s",
      "mainEntity": {
        "@type": "ItemList",
        "numberOfItems": %d,
        "itemListElement": [
%s
        ]
      }
    }
    </script>''' % (f['list_label'], SITE, f['list_page'], f['list_label'], len(cases), items)

# ──────────────────────────── 상세 페이지 ────────────────────────────
DETAIL_TMPL = '''<!DOCTYPE html>
<html lang="ko" class="scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>{seo_title}</title>
    <meta name="description" content="{seo_desc}">
    <link rel="canonical" href="{url}">
    <meta name="robots" content="index, follow">

    <meta property="og:type" content="article">
    <meta property="og:title" content="{seo_title}">
    <meta property="og:description" content="{seo_desc}">
    <meta property="og:url" content="{url}">
    <meta property="og:image" content="{img_abs}">

    <link rel="icon" href="/favicon.jpg" type="image/jpeg">
    <link rel="apple-touch-icon" href="/favicon.jpg">

    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">

    <style>
        body {{ font-family: 'Pretendard Variable', 'Pretendard', 'Noto Sans KR', sans-serif; word-break: keep-all; letter-spacing: -0.03em; }}
        .break-keep {{ word-break: keep-all; }}
        .bg-navy {{ background-color: #0A192F; }}
        .nav-dropdown {{ position: relative; }}
        .nav-dropdown-menu {{ position: absolute; top: 100%; left: 50%; transform: translateX(-50%); background: white; border: 1px solid #e5e7eb; border-radius: 0.75rem; box-shadow: 0 20px 25px -5px rgba(0,0,0,0.1), 0 8px 10px -6px rgba(0,0,0,0.1); padding: 0.5rem 0; min-width: 180px; margin-top: 0.5rem; opacity: 0; visibility: hidden; transition: all 0.2s ease; z-index: 1000; }}
        .nav-dropdown:hover .nav-dropdown-menu, .nav-dropdown.open .nav-dropdown-menu {{ opacity: 1; visibility: visible; }}
        .nav-dropdown-menu a {{ display: block; padding: 0.6rem 1.25rem; font-size: 0.9rem; color: #334155; transition: all 0.15s ease; white-space: nowrap; }}
        .nav-dropdown-menu a:hover {{ background: #eff6ff; color: #1e3a8a; }}
        @media (max-width: 767px) {{
            .nav-dropdown-menu {{ position: static; transform: none; box-shadow: none; border: none; background: transparent; padding: 0; min-width: auto; margin-top: 0; display: none; }}
            .nav-dropdown.open .nav-dropdown-menu {{ display: block; }}
            .nav-dropdown-menu a {{ padding: 0.4rem 0; text-align: center; font-size: 0.8rem; }}
        }}
        /* 수행 보고서형 레이아웃 */
        .drows{{border-top:2px solid #0f172a}}
        .drow{{display:grid;gap:.55rem 3rem;padding:1.9rem 0;border-bottom:1px solid #E8EDF3}}
        @media(min-width:768px){{.drow{{grid-template-columns:10.5rem minmax(0,1fr)}}}}
        .drow dt{{font-weight:800;color:#0f172a;font-size:.98rem;letter-spacing:-.01em}}
        .drow dd{{margin:0;color:#334155;line-height:2;font-size:.98rem}}
        .drow dd strong{{color:#0f172a}}
        .drow dd ul{{margin:0;padding-left:1.15rem;display:grid;gap:.4rem}}
        .drow dd li{{list-style:disc}}
        .ktag{{display:inline-block;border:1px solid #E2E8F0;background:#fff;color:#475569;font-size:.8rem;font-weight:700;padding:.3rem .8rem;border-radius:.5rem}}
        .relrow a{{color:{c_dark};font-weight:700;text-decoration:none}}
        .relrow a:hover{{text-decoration:underline}}
        .qalead{{background:#F7F9FC;border:1px solid #E2E8F0;border-left:4px solid {c_dark};border-radius:.75rem;padding:1.4rem 1.6rem;margin-bottom:2.2rem}}
        .qalead .q{{font-weight:800;color:#0f172a;font-size:1.05rem;line-height:1.7;margin:0}}
        .qalead .q::before{{content:"Q. ";color:{c_dark}}}
        .qalead .a{{margin:.7rem 0 0;color:#334155;line-height:1.95;font-size:.96rem}}
        .qalead .a::before{{content:"A. ";font-weight:800;color:{c_dark}}}
    </style>

    <script type="application/ld+json">
{ldjson}
    </script>
<!-- 네이버 검색광고 전환추적 공통 스크립트 -->
<script type="text/javascript" src="//wcs.naver.net/wcslog.js"></script>
<script type="text/javascript">
if(!wcs_add) var wcs_add={{}};
wcs_add["wa"] = "s_40bc64650b12";
if(!_nasa) var _nasa={{}};
if(window.wcs){{
wcs.inflow();
wcs_do();
}}
function cb_naverLead(label) {{
    try {{
        if (window.wcs && wcs.trans) {{
            wcs.trans({{ type: "lead", value: "0", label: label || "" }});
        }}
    }} catch (e) {{}}
}}
</script>
</head>
<body class="bg-white text-gray-800">

<nav class="bg-white shadow-md w-full z-[999] fixed top-0 border-b border-gray-200">
    <div class="container mx-auto px-4 py-3 md:py-4 flex flex-col md:flex-row justify-between items-center">
        <a href="/index.html" class="flex items-center mb-3 md:mb-0">
            <img src="/logo.png" alt="법률사무소 청변 로고" class="h-8 md:h-12 w-auto">
        </a>
        <div class="flex flex-wrap justify-center items-center gap-x-4 gap-y-2 md:gap-8 font-bold text-slate-700 text-sm md:text-base">
            <a href="/index.html" class="py-1 md:py-2 hover:text-blue-900 transition">홈</a>
            <div class="nav-dropdown">
                <a href="/family.html" class="py-1 md:py-2 hover:text-blue-900 transition inline-flex items-center gap-1 cursor-pointer">
                    업무분야 <i class="fas fa-chevron-down text-[10px]"></i>
                </a>
                <div class="nav-dropdown-menu">
                    <a href="/family.html">이혼 · 가사</a>
                    <a href="/school.html">학교폭력</a>
                    <a href="/criminal.html">형사</a>
                    <a href="/civil.html">민사 / 부동산</a>
                </div>
            </div>
            <div class="nav-dropdown">
                <a href="/success.html" class="py-1 md:py-2 text-blue-900 transition underline underline-offset-4 md:underline-offset-8 inline-flex items-center gap-1 cursor-pointer">
                    성공사례 <i class="fas fa-chevron-down text-[10px]"></i>
                </a>
                <div class="nav-dropdown-menu">
                    <a href="/success-school.html">학교폭력</a>
                    <a href="/success-civil.html">민사 / 부동산</a>
                    <a href="/success-criminal.html">형사사건</a>
                    <a href="/success-family.html">가사 / 상속</a>
                    <a href="/success-admin.html">노동 / 행정</a>
                </div>
            </div>
            <div class="nav-dropdown">
                <a href="/guides/" class="py-1 md:py-2 hover:text-blue-900 transition inline-flex items-center gap-1 cursor-pointer">
                    법률정보 <i class="fas fa-chevron-down text-[10px]"></i>
                </a>
                <div class="nav-dropdown-menu">
                    <a href="/guides/#cat-school">학교폭력</a>
                    <a href="/guides/#cat-family">이혼 · 가사</a>
                    <a href="/guides/#cat-criminal">형사</a>
                    <a href="/guides/#cat-civil">민사 / 부동산</a>
                </div>
            </div>
            <a href="/about.html" class="py-1 md:py-2 hover:text-blue-900 transition">청변 변호사 소개</a>
            <a href="https://blog.naver.com/cheong_byeon" target="_blank" class="py-1 md:py-2 hover:text-blue-900 transition">청변 블로그</a>
            <a href="/contact.html" class="py-1.5 px-3 md:py-2 md:px-4 bg-blue-900 text-white rounded-lg hover:bg-navy transition shadow-sm text-xs md:text-base font-bold">상담신청</a>
        </div>
    </div>
</nav>

<header class="bg-navy pt-36 pb-10 md:pt-40 md:pb-12 px-6">
    <div class="max-w-4xl mx-auto">
        <nav class="text-xs text-gray-400 mb-5 break-keep" aria-label="현재 위치">
            <a href="/" class="hover:text-white">홈</a> <span class="mx-1">›</span>
            <a href="/success.html" class="hover:text-white">성공사례</a> <span class="mx-1">›</span>
            <a href="/{list_page}" class="hover:text-white">{list_label}</a>
        </nav>
        <p class="font-extrabold text-[.72rem] tracking-[.18em] uppercase" style="color:{c_badge}">Success Case</p>
        <h1 class="text-[1.6rem] md:text-[2.1rem] font-extrabold leading-[1.35] text-white break-keep mt-2">{title}</h1>
        <div class="flex flex-wrap items-center gap-2 mt-5">
            <span class="ktag" style="background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.22);color:#E2E8F0">{type_label}</span>
            {tag_chips}
        </div>
    </div>
</header>

<main class="max-w-4xl mx-auto px-6 pt-12 pb-16">
    {qa_block}<dl class="drows">
        <div class="drow"><dt>사건의 개요</dt><dd>{overview}</dd></div>
        <div class="drow"><dt>사건의 핵심 쟁점</dt><dd><ul>{issues}</ul></dd></div>
        <div class="drow"><dt>청변의 조력</dt><dd>{assistance}</dd></div>
        <div class="drow"><dt>사건의 결과</dt><dd><strong>{result}</strong></dd></div>
        <div class="drow"><dt>실제 {kind}</dt><dd>
            <div class="flex flex-wrap gap-4 items-start">
            <figure class="m-0">
                <a href="/{img}" target="_blank" rel="noopener" class="block max-w-xs rounded-xl overflow-hidden border border-slate-200 shadow-md">
                    <img src="/{img}" alt="{img_alt}" loading="lazy" class="w-full">
                </a>
                <figcaption class="text-xs text-slate-400 mt-3 break-keep">실제 {kind} — 개인정보는 가렸습니다 · 클릭하면 크게 볼 수 있습니다</figcaption>
            </figure>{extra_figs}
            </div>
        </dd></div>
        <div class="drow"><dt>사건의 시사점</dt><dd>{implications}</dd></div>
        <div class="drow relrow"><dt>관련 성공사례</dt><dd><ul>{related}</ul></dd></div>{guides_row}
        <div class="drow"><dt>관련 안내</dt><dd>
            <div class="flex flex-wrap gap-3">
                <a href="{pillar_url}" class="ktag {tag_hover} transition">{pillar_label}</a>
                <a href="{center_url}" target="_blank" rel="noopener" class="ktag {tag_hover} transition">{center_label}</a>{blog_chip}
            </div>
        </dd></div>
    </dl>

    <div class="mt-10 flex flex-wrap items-center justify-between gap-4">
        <a href="/{list_page}" class="inline-flex items-center gap-2 font-bold text-slate-700 hover:text-slate-900 transition"><span aria-hidden="true">←</span> 목록으로 돌아가기</a>
        <p class="text-xs text-slate-400 break-keep">※ 위 사례는 개별 사건의 결과이며, 다른 사건에서 동일한 결과를 보장하지 않습니다.</p>
    </div>
</main>

<section class="bg-navy py-12 text-center px-6">
    <div class="max-w-4xl mx-auto">
        <h2 class="text-xl md:text-2xl font-extrabold text-white break-keep">비슷한 상황으로 고민하고 계신가요?</h2>
        <p class="text-gray-400 text-sm mt-2 break-keep">변호사가 직접 상담하고, 사건의 쟁점과 진행 방향을 안내해 드립니다.</p>
        <div class="flex flex-wrap justify-center gap-3 mt-6">
            <a href="tel:010-9911-2793" onclick="cb_naverLead('{lead_label}')" class="inline-block px-7 py-3.5 bg-white font-black rounded-full hover:bg-blue-50 transition text-sm md:text-base" style="color:#0A192F">전화 상담 010-9911-2793</a>
            <a href="/contact.html" class="inline-block px-7 py-3.5 border-2 border-white/40 text-white font-bold rounded-full hover:bg-white/10 transition text-sm md:text-base">온라인 상담 신청</a>
        </div>
    </div>
</section>

<footer class="bg-slate-900 text-slate-500 py-10 px-6 text-center text-sm">
    <p class="text-slate-400">법률사무소 청변 · <a href="/index.html#location" class="hover:text-white transition">{biz_addr}</a></p>
    <p class="mt-1">대표변호사: 김성찬 | 광고책임변호사: 김성찬 | 사업자등록번호: 595-78-00598</p>
    <p class="mt-3 text-[13px]">© 2026 Law Firm CheongByeon. All rights reserved.</p>
</footer>

<script>
    document.querySelectorAll('.nav-dropdown > a').forEach(trigger => {{
        trigger.addEventListener('click', e => {{
            if (window.innerWidth < 768) {{ e.preventDefault(); trigger.parentElement.classList.toggle('open'); }}
        }});
    }});
    document.addEventListener('click', e => {{
        document.querySelectorAll('.nav-dropdown.open').forEach(d => {{ if (!d.contains(e.target)) d.classList.remove('open'); }});
    }});
</script>
</body>
</html>
'''

def build_detail(c, f, cases):
    no = '%02d' % c['success_case_no']
    url = '%s/cases/%s.html' % (SITE, c['id'])
    d = c['detail']
    img = c['image']['file']
    img_alt = (c.get('seo') or {}).get('image_alt') or c['image']['alt_existing'] or c['title']
    tags = tags_of(c)
    tag_chips = '\n            '.join('<span class="ktag">#%s</span>' % esc(t) for t in tags)
    issues = ''.join('<li>%s</li>' % esc(i) for i in d['issues'])
    qa = c.get('qa') or {}
    if qa.get('question') and qa.get('answer'):
        qa_block = ('<section class="qalead" aria-label="핵심 질문과 답변">'
                    '<p class="q">%s</p><p class="a">%s</p></section>'
                    ) % (esc(qa['question']), esc(qa['answer']))
    else:
        qa_block = ''
    guides = c.get('related_guides') or []
    if guides:
        gl = ''.join('<li><a href="%s">%s</a></li>' % (esc(g['url']), esc(g['label'])) for g in guides)
        guides_row = '\n        <div class="drow relrow"><dt>관련 법률정보</dt><dd><ul>%s</ul></dd></div>' % gl
    else:
        guides_row = ''
    rel = related_cases(c, cases)
    related = ''.join('<li><a href="/cases/%s.html">%s</a></li>' % (r['id'], esc(r['title'])) for r in rel) or '<li>준비 중입니다.</li>'
    # 추가 증빙 이미지(상세 전용): case JSON의 extra_images = [{file, alt, caption?}]
    extra_figs = ''.join(
        '\n            <figure class="m-0">\n'
        '                <a href="/%(f)s" target="_blank" rel="noopener" class="block max-w-xs rounded-xl overflow-hidden border border-slate-200 shadow-md">\n'
        '                    <img src="/%(f)s" alt="%(a)s" loading="lazy" class="w-full">\n'
        '                </a>\n'
        '                <figcaption class="text-xs text-slate-400 mt-3 break-keep">%(c)s</figcaption>\n'
        '            </figure>'
        % {'f': e['file'], 'a': esc(e['alt']),
           'c': esc(e.get('caption') or ('실제 %s — 개인정보는 가렸습니다' % kind_of(c['badge'])))}
        for e in (c.get('extra_images') or []))
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": c['title'],
                "description": c['seo']['description'],
                "image": '%s/%s' % (SITE, img),
                "inLanguage": "ko",
                "about": c['type_label'],
                "author": {"@type": ["Organization", "LegalService"], "@id": SITE + '/#office', "name": "법률사무소 청변", "url": SITE + '/'},
                "publisher": {"@type": ["Organization", "LegalService"], "@id": SITE + '/#office', "name": "법률사무소 청변", "url": SITE + '/'},
                "mainEntityOfPage": url
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": SITE + '/'},
                    {"@type": "ListItem", "position": 2, "name": "성공사례", "item": SITE + '/success.html'},
                    {"@type": "ListItem", "position": 3, "name": f['list_label'], "item": '%s/%s' % (SITE, f['list_page'])},
                    {"@type": "ListItem", "position": 4, "name": c['title']}
                ]
            }
        ]
    }
    return DETAIL_TMPL.format(
        seo_title=esc(c['seo']['title']), seo_desc=esc(c['seo']['description']),
        url=url, img_abs='%s/%s' % (SITE, img),
        ldjson=json.dumps(ld, ensure_ascii=False, indent=4),
        list_page=f['list_page'], list_label=f['list_label'],
        no=no, title=esc(c['title']), type_label=esc(c['type_label']), tag_chips=tag_chips,
        overview=esc(d['overview']), issues=issues, assistance=esc(d['assistance']),
        result=esc(d['result']), implications=esc(d['implications']),
        kind=kind_of(c['badge']), img=img, img_alt=esc(img_alt), related=related, extra_figs=extra_figs,
        qa_block=qa_block, guides_row=guides_row,
        blog_chip=('\n                <a href="%s" target="_blank" rel="noopener" class="ktag {} transition">이 사건 블로그 글 보기</a>'.format(f['colors']['tag_hover']) % esc(c['blog_url'])) if c.get('blog_url') else '',
        pillar_url=f['pillar']['url'], pillar_label=f['pillar']['label'],
        center_url=f['center']['url'], center_label=f['center']['label'],
        lead_label=f['lead_label'], biz_addr=BIZ_ADDR, **f['colors']
    )

# ──────────────────────────── 실행 ────────────────────────────
def splice(text, begin, end, payload):
    i0 = text.index(begin) + len(begin)
    i1 = text.index(end)
    return text[:i0] + '\n' + payload + '\n' + text[i1:]

def main():
    field = sys.argv[1] if len(sys.argv) > 1 else 'family'
    f = FIELDS[field]
    doc = json.load(open(os.path.join(ROOT, f['json']), encoding='utf-8'))
    cases = [c for c in doc['cases'] if c.get('review_status') in OK_STATUS and c.get('detail') and c.get('seo')]
    cases.sort(key=lambda c: c['display_order'])
    skipped = [c['id'] for c in doc['cases'] if c not in cases]
    if skipped:
        print('미승인/자료 미비로 제외:', skipped)

    # ① 목록 페이지
    lp = os.path.join(ROOT, f['list_page'])
    page = io.open(lp, encoding='utf-8').read()
    # 필터 탭 제거(사용자 결정 2026-12): 마커 사이를 비워 버튼 미노출
    page = splice(page, '<!-- FILTERS:BEGIN -->', '<!-- FILTERS:END -->', '')
    page = splice(page, '<!-- SUCCESS-CASES:BEGIN -->', '<!-- SUCCESS-CASES:END -->', build_cards(cases))
    page = splice(page, '<!-- LD-CASES:BEGIN -->', '<!-- LD-CASES:END -->', build_list_ld(f, cases))
    io.open(lp, 'w', encoding='utf-8').write(page)
    print('목록 생성:', f['list_page'], len(cases), '건')

    # ② 상세 페이지
    os.makedirs(os.path.join(ROOT, 'cases'), exist_ok=True)
    for c in cases:
        out = os.path.join(ROOT, 'cases', c['id'] + '.html')
        io.open(out, 'w', encoding='utf-8').write(build_detail(c, f, cases))
    print('상세 생성: cases/%s-01..%02d (%d개)' % (field, cases[-1]['success_case_no'], len(cases)))

    # ③ sitemap
    sm_path = os.path.join(ROOT, 'sitemap.xml')
    sm = io.open(sm_path, encoding='utf-8').read()
    sm = re.sub(r'  <url>\s*<loc>%s/cases/%s-[^<]+</loc>.*?</url>\n' % (re.escape(SITE), field), '', sm, flags=re.S)
    entries = ''.join('''  <url>
    <loc>%s/cases/%s.html</loc>
    <lastmod>%s</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>
''' % (SITE, c['id'], TODAY) for c in cases)
    sm = sm.replace('</urlset>', entries + '</urlset>')
    io.open(sm_path, 'w', encoding='utf-8').write(sm)
    print('sitemap 갱신: %d건 반영' % len(cases))

if __name__ == '__main__':
    main()
