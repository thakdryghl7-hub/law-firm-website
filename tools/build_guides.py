# -*- coding: utf-8 -*-
"""법률정보 가이드 빌더 — content/guides.json(단일 원본)에서
   ① guides/<slug>.html 상세 페이지 ② guides/index.html 목록 ③ sitemap.xml 항목 생성.
   원칙: 관련 사례는 blog_url 또는 case_id로 레지스트리에서만 해석(추측 금지),
   저자·날짜·조문은 guides.json에 기재된 값만 사용(임의 생성 금지).
   페이지 공통 chrome(nav·footer)은 빌드 산출물 cases/school-01.html에서 추출해 재사용."""
import json, io, os, re, sys, glob, datetime, html as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://cheongbyeon.co.kr'
TODAY = datetime.date.today().isoformat()

AUTHORS = {
    'kim-sungchan': {'name': '김성찬', 'title': '대표변호사', 'id': 'https://cheongbyeon.co.kr/#kim-sungchan', 'href': '/about.html'},
    'kim-sumin':    {'name': '김수민', 'title': '변호사',     'id': 'https://cheongbyeon.co.kr/#kim-sumin',    'href': '/about.html'},
}

def esc(t):
    return H.escape(str(t), quote=True)

def load_registry():
    reg_by_url, reg_by_id = {}, {}
    for f in glob.glob(os.path.join(ROOT, 'content/success-*-cases.json')):
        for c in json.load(open(f, encoding='utf-8'))['cases']:
            reg_by_id[c['id']] = c
            u = (c.get('blog_url') or '').rstrip('/')
            if u:
                reg_by_url[u] = c
    return reg_by_url, reg_by_id

def chrome():
    src = io.open(os.path.join(ROOT, 'cases/school-01.html'), encoding='utf-8').read()
    nav = re.search(r'<nav class=.*?</nav>', src, re.S).group(0)
    foot = re.search(r'<footer class=.*?</footer>', src, re.S).group(0)
    navjs = re.search(r'<script>\s*document\.querySelectorAll\(\'\.nav-dropdown.*?</script>', src, re.S).group(0)
    navcss = re.search(r'\.nav-dropdown-menu.*?(?=\n\s*\.drows)', src, re.S)
    navcss = navcss.group(0) if navcss else ''
    return nav, foot, navjs, navcss

TMPL = '''<!DOCTYPE html>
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
    <meta property="og:image" content="{site}/og-image.png">
    <meta property="article:published_time" content="{pub}">
    <meta property="article:modified_time" content="{mod}">

    <link rel="icon" href="/favicon.jpg" type="image/jpeg">
    <link rel="apple-touch-icon" href="/favicon.jpg">

    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">

    <style>
        body {{ font-family: 'Pretendard Variable', 'Pretendard', 'Noto Sans KR', sans-serif; word-break: keep-all; letter-spacing: -0.03em; }}
        .bg-navy {{ background-color:#0A192F }}
{navcss}
        .glead{{background:#F7F9FC;border:1px solid #E2E8F0;border-left:4px solid #1d4ed8;border-radius:.75rem;padding:1.4rem 1.6rem;margin-bottom:2.4rem}}
        .glead .q{{font-weight:800;color:#0f172a;font-size:1.06rem;line-height:1.7;margin:0}}
        .glead .q::before{{content:"Q. ";color:#1d4ed8}}
        .glead .a{{margin:.7rem 0 0;color:#334155;line-height:1.95;font-size:.97rem}}
        .glead .a::before{{content:"A. ";font-weight:800;color:#1d4ed8}}
        .gbody h2{{font-weight:800;color:#0f172a;font-size:1.25rem;margin:2.6rem 0 1rem;padding-top:1.6rem;border-top:1px solid #E8EDF3;letter-spacing:-.01em}}
        .gbody h2:first-of-type{{border-top:none;padding-top:0;margin-top:0}}
        .gbody p{{color:#334155;line-height:2.05;font-size:.98rem;margin:.9rem 0}}
        .gbody ul{{margin:.9rem 0;padding-left:1.15rem;display:grid;gap:.45rem}}
        .gbody li{{list-style:disc;color:#334155;line-height:1.9;font-size:.96rem}}
        .gbody strong{{color:#0f172a}}
        .gbody .law{{background:#F8FAFC;border:1px solid #E2E8F0;border-radius:.6rem;padding:1rem 1.2rem;font-size:.9rem;color:#475569;line-height:1.85}}
        .gbody .law b{{color:#0f172a}}
        .gbody .faq-item{{border:1px solid #E2E8F0;border-radius:.6rem;padding:1.1rem 1.3rem;margin:.8rem 0}}
        .gbody .faq-item h3{{font-weight:800;color:#0f172a;font-size:1rem;margin:0 0 .5rem}}
        .gbody .faq-item h3::before{{content:'Q. ';color:#1d4ed8}}
        .gbody .faq-item p{{margin:0;font-size:.95rem}}
        .relbox{{border-top:2px solid #0f172a;margin-top:3rem;padding-top:1.6rem}}
        .relbox h2{{font-weight:800;color:#0f172a;font-size:1.1rem}}
        .relbox ul{{margin-top:.8rem;display:grid;gap:.5rem}}
        .relbox a{{color:#1d4ed8;font-weight:700;text-decoration:none}}
        .relbox a:hover{{text-decoration:underline}}
        .srcs{{margin-top:2.2rem;font-size:.82rem;color:#94a3b8;line-height:1.8}}
        .srcs a{{color:#64748b;text-decoration:underline}}
        .byline{{display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;color:#94a3b8;font-size:.82rem;margin-top:1.1rem}}
        .byline b{{color:#CBD5E1;font-weight:700}}
    </style>

    <script type="application/ld+json">
    {{
      "@context": "https://schema.org",
      "@graph": [
        {{
          "@type": "Article",
          "@id": "{url}#article",
          "headline": {title_json},
          "description": {desc_json},
          "inLanguage": "ko",
          "author": {{"@type": "Person", "@id": "{author_id}", "name": "{author_name}", "url": "https://cheongbyeon.co.kr/about.html"}},
          "publisher": {{"@type": ["Organization", "LegalService"], "@id": "https://cheongbyeon.co.kr/#office", "name": "법률사무소 청변", "logo": {{"@type": "ImageObject", "url": "https://cheongbyeon.co.kr/logo.png"}}}},
          "datePublished": "{pub}",
          "dateModified": "{mod}",
          "mainEntityOfPage": "{url}",
          "citation": {citation_json}
        }},
        {{
          "@type": "BreadcrumbList",
          "itemListElement": [
            {{"@type": "ListItem", "position": 1, "name": "홈", "item": "{site}/"}},
            {{"@type": "ListItem", "position": 2, "name": "법률정보", "item": "{site}/guides/"}},
            {{"@type": "ListItem", "position": 3, "name": {title_json}, "item": "{url}"}}
          ]
        }}
      ]
    }}
    </script>{faq_ld}
</head>
<body class="bg-white">

{nav}

<header class="bg-navy pt-36 pb-10 md:pt-40 md:pb-12 px-6">
    <div class="max-w-3xl mx-auto">
        <nav class="text-xs text-gray-400 mb-5 break-keep" aria-label="현재 위치">
            <a href="/" class="hover:text-white">홈</a> <span class="mx-1">›</span>
            <a href="/guides/" class="hover:text-white">법률정보</a> <span class="mx-1">›</span>
            <span>{crumb}</span>
        </nav>
        <p class="font-extrabold text-[.72rem] tracking-[.18em] uppercase text-blue-300">{eyebrow}</p>
        <h1 class="text-[1.6rem] md:text-[2.1rem] font-extrabold leading-[1.4] text-white break-keep mt-2">{title}</h1>
        <div class="byline">
            <span>작성 <b>{author_name} {author_title}</b></span>
            <span>작성일 <b>{pub}</b></span>
            <span>최종 검토 <b>{mod}</b></span>
        </div>
    </div>
</header>

<main class="max-w-3xl mx-auto px-6 pt-12 pb-16">
    <section class="glead" aria-label="핵심 질문과 답변">
        <p class="q">{lead_q}</p>
        <p class="a">{lead_a}</p>
    </section>

    <article class="gbody">
{sections}
    </article>

    {relbox}

    <p class="text-xs text-slate-400 break-keep mt-10">※ 본 글은 일반적인 법률정보 제공을 목적으로 하며, 개별 사건에 대한 법률자문이 아닙니다. 구체적인 사안은 변호사와 상담하시기 바랍니다. 소개된 사례는 개별 사건의 결과로, 다른 사건에서 동일한 결과를 보장하지 않습니다.</p>

    <div class="srcs">원문 자료(법률사무소 청변 블로그): {sources}</div>
</main>

<section class="bg-navy py-12 text-center px-6">
    <div class="max-w-4xl mx-auto">
        <h2 class="text-xl md:text-2xl font-extrabold text-white break-keep">비슷한 상황으로 고민하고 계신가요?</h2>
        <p class="text-gray-400 text-sm mt-2 break-keep">변호사가 직접 상담하고, 사건의 쟁점과 진행 방향을 안내해 드립니다.</p>
        <div class="flex flex-wrap justify-center gap-3 mt-6">
            <a href="tel:010-9911-2793" class="inline-block px-7 py-3.5 bg-white font-black rounded-full hover:bg-blue-50 transition text-sm md:text-base" style="color:#0A192F">전화 상담 010-9911-2793</a>
            <a href="/contact.html" class="inline-block px-7 py-3.5 border-2 border-white/40 text-white font-bold rounded-full hover:bg-white/10 transition text-sm md:text-base">온라인 상담 신청</a>
        </div>
    </div>
</section>

{foot}

{navjs}
</body>
</html>
'''

def build_guide(g, reg_by_url, reg_by_id, nav, foot, navjs, navcss):
    a = AUTHORS[g['author']]
    url = '%s/guides/%s.html' % (SITE, g['slug'])
    secs = []
    for s in g['sections']:
        secs.append('        <h2>%s</h2>\n%s' % (esc(s['h']), s['body']))
    # 관련 사례 해석 (레지스트리로만)
    rels = []
    for key in g.get('related_cases', []):
        c = reg_by_id.get(key) or reg_by_url.get(key.rstrip('/'))
        if c:
            rels.append(c)
        else:
            print('  · 관련 사례 미해석(건너뜀): %s' % key)
    relbox = ''
    if rels or g.get('related_pages'):
        lis = ''.join('<li><a href="/cases/%s.html">%s</a><span class="text-slate-400 text-sm"> — %s</span></li>'
                      % (c['id'], esc(c['title']), esc(c.get('badge',''))) for c in rels)
        lis += ''.join('<li><a href="%s">%s</a></li>' % (esc(p['url']), esc(p['label'])) for p in g.get('related_pages', []))
        relbox = ('<section class="relbox"><h2>이 쟁점을 다룬 청변의 실제 사례·안내</h2><ul>%s</ul></section>' % lis)
    # FAQ (선택): g['faq'] = [{'q','a'}] → 본문 섹션 + FAQPage LD
    faq_ld = ''
    if g.get('faq'):
        items = ''.join(
            '<div class="faq-item"><h3>%s</h3><p>%s</p></div>' % (esc(f['q']), f['a'])
            for f in g['faq'])
        secs.append('        <h2 id="faq">자주 묻는 질문</h2>\n        <div class="faqs">%s</div>' % items)
        node = {'@context': 'https://schema.org', '@type': 'FAQPage',
                '@id': url + '#faq',
                'mainEntity': [{'@type': 'Question', 'name': f['q'],
                                'acceptedAnswer': {'@type': 'Answer',
                                                   'text': re.sub(r'<[^>]+>', '', f['a'])}}
                               for f in g['faq']]}
        faq_ld = '\n    <script type="application/ld+json">\n%s\n    </script>' % json.dumps(node, ensure_ascii=False, indent=4)
    sources = ' · '.join('<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(s['url']), esc(s['title'])) for s in g['sources'])
    html_out = TMPL.format(
        seo_title=esc(g['seo']['title']), seo_desc=esc(g['seo']['description']), url=url, site=SITE,
        pub=g['date_published'], mod=g['date_modified'],
        title_json=json.dumps(g['title'], ensure_ascii=False),
        desc_json=json.dumps(g['seo']['description'], ensure_ascii=False),
        citation_json=json.dumps([s['url'] for s in g['sources']], ensure_ascii=False),
        author_id=a['id'], author_name=a['name'], author_title=a['title'],
        nav=nav, foot=foot, navjs=navjs, navcss=navcss,
        crumb=esc(g['crumb']), eyebrow=esc(g['eyebrow']), title=esc(g['title']),
        lead_q=esc(g['lead']['question']), lead_a=esc(g['lead']['answer']),
        sections='\n'.join(secs), relbox=relbox, sources=sources, faq_ld=faq_ld,
    )
    out = os.path.join(ROOT, 'guides', '%s.html' % g['slug'])
    io.open(out, 'w', encoding='utf-8').write(html_out)
    return url, rels

def build_index(guides):
    CATS = [('school', '학교폭력'), ('family', '이혼 · 가사'),
            ('criminal', '형사'), ('civil', '민사 · 부동산')]
    import json as J
    sections = ''
    for key, label in CATS:
        gs = [g for g in guides if g['category'] == key]
        if not gs:
            continue
        cards = ''
        for g in gs:
            cards += '''        <a href="/guides/%s.html" class="block border border-slate-200 rounded-2xl p-6 hover:border-blue-700 hover:shadow-md transition">
            <p class="text-[.7rem] font-extrabold tracking-[.16em] uppercase text-blue-700">%s</p>
            <h2 class="font-extrabold text-lg text-slate-900 mt-2 leading-snug">%s</h2>
            <p class="text-sm text-slate-500 mt-3 leading-relaxed line-clamp-2">%s</p>
            <p class="text-xs text-slate-400 mt-4">작성 %s · 최종 검토 %s</p>
        </a>\n''' % (g['slug'], esc(g['eyebrow']), esc(g['title']), esc(g['seo']['description']),
                     esc(AUTHORS[g['author']]['name'] + ' ' + AUTHORS[g['author']]['title']), g['date_modified'])
        sections += '''    <section id="cat-%s" class="scroll-mt-28 mb-12">
        <h2 class="text-xl font-extrabold text-slate-900 mb-5 pb-3 border-b border-slate-200">%s</h2>
        <div class="grid md:grid-cols-2 gap-5">
%s        </div>
    </section>\n''' % (key, esc(label), cards)
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', '@id': SITE + '/guides/#collection',
         'url': SITE + '/guides/', 'name': '법률정보 | 법률사무소 청변', 'inLanguage': 'ko',
         'description': '법률사무소 청변 변호사가 실제 사건 수행 경험을 바탕으로 직접 작성한 분야별 법률정보.',
         'isPartOf': {'@type': 'WebSite', '@id': SITE + '/#website'},
         'publisher': {'@type': ['Organization', 'LegalService'], '@id': SITE + '/#office',
                       'name': '법률사무소 청변', 'url': SITE + '/'},
         'mainEntity': {'@type': 'ItemList', 'itemListElement': [
             {'@type': 'ListItem', 'position': i + 1, 'name': g['title'],
              'url': '%s/guides/%s.html' % (SITE, g['slug'])} for i, g in enumerate(guides)]}},
        {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': '홈', 'item': SITE + '/'},
            {'@type': 'ListItem', 'position': 2, 'name': '법률정보'}]},
    ]}
    ld_tag = '    <script type="application/ld+json">\n%s\n    </script>' % J.dumps(ld, ensure_ascii=False, indent=4)
    nav, foot, navjs, navcss = chrome()
    idx = '''<!DOCTYPE html>
<html lang="ko" class="scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>법률정보 | 법률사무소 청변</title>
    <meta name="description" content="법률사무소 청변 변호사가 직접 작성한 분야별 법률정보 — 경찰조사 대응, 증거보전, 학교폭력, 이혼·재산분할, 상간소송.">
    <link rel="canonical" href="%s/guides/">
    <meta name="robots" content="index, follow">
    <meta property="og:type" content="website">
    <meta property="og:title" content="법률정보 | 법률사무소 청변">
    <meta property="og:description" content="실제 사건 수행 경험을 바탕으로 변호사가 직접 작성한 분야별 법률정보.">
    <meta property="og:url" content="%s/guides/">
    <link rel="icon" href="/favicon.jpg" type="image/jpeg">
%s
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        body { font-family: 'Pretendard Variable', 'Pretendard', sans-serif; word-break: keep-all; letter-spacing: -0.03em; }
        .bg-navy { background-color:#0A192F }
%s
    </style>
</head>
<body class="bg-white">
%s
<header class="bg-navy pt-36 pb-12 px-6">
    <div class="max-w-4xl mx-auto">
        <p class="font-extrabold text-[.72rem] tracking-[.18em] uppercase text-blue-300">Legal Guides</p>
        <h1 class="text-3xl md:text-4xl font-extrabold text-white mt-2">법률정보</h1>
        <p class="text-gray-400 mt-4 leading-relaxed">실제 사건 수행 경험을 바탕으로 변호사가 직접 작성한 분야별 법률정보입니다.</p>
    </div>
</header>
<main class="max-w-4xl mx-auto px-6 py-14">
%s</main>
%s
%s
</body>
</html>
''' % (SITE, SITE, ld_tag, navcss, nav, sections, foot, navjs)
    io.open(os.path.join(ROOT, 'guides', 'index.html'), 'w', encoding='utf-8').write(idx)

def update_sitemap(guides):
    sm_path = os.path.join(ROOT, 'sitemap.xml')
    sm = io.open(sm_path, encoding='utf-8').read()
    sm = re.sub(r'  <url>\s*<loc>%s/guides/[^<]*</loc>.*?</url>\n' % re.escape(SITE), '', sm, flags=re.S)
    entries = '''  <url>
    <loc>%s/guides/</loc>
    <lastmod>%s</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>
''' % (SITE, max(g['date_modified'] for g in guides))
    for g in guides:
        entries += '''  <url>
    <loc>%s/guides/%s.html</loc>
    <lastmod>%s</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>
''' % (SITE, g['slug'], g['date_modified'])
    sm = sm.replace('</urlset>', entries + '</urlset>')
    io.open(sm_path, 'w', encoding='utf-8').write(sm)

def main():
    doc = json.load(open(os.path.join(ROOT, 'content/guides.json'), encoding='utf-8'))
    guides = [g for g in doc['guides'] if g.get('status') == 'approved']
    os.makedirs(os.path.join(ROOT, 'guides'), exist_ok=True)
    reg_by_url, reg_by_id = load_registry()
    nav, foot, navjs, navcss = chrome()
    for g in guides:
        url, rels = build_guide(g, reg_by_url, reg_by_id, nav, foot, navjs, navcss)
        print('생성:', url, '(관련 사례 %d건)' % len(rels))
    build_index(guides)
    print('생성: %s/guides/ (목록 %d건)' % (SITE, len(guides)))
    update_sitemap(guides)
    print('sitemap 갱신: guides %d건' % (len(guides) + 1))

if __name__ == '__main__':
    main()
