# -*- coding: utf-8 -*-
"""성공사례 허브(success.html) 세부 업무분야 검색 섹션 생성기.
content/practice-topics.json(마스터) + content/success-*-cases.json(사건 레지스트리)에서
<!-- PRACTICE-TOPICS:BEGIN/END --> 마커 사이의 정적 HTML을 재생성한다.
규칙: case_id는 레지스트리로만 해석(추측 금지), 링크 중복 제거,
legal_information 토픽은 수행 실적 주장 없이 법률정보로만 표기."""
import json, glob, os, io, sys, html as H
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, 'success.html')

STATUS = {
    'case_confirmed':    ('성공사례',  'tbdg-case'),
    'blog_case':         ('블로그 사례', 'tbdg-blog'),
    'legal_information': ('법률정보',  'tbdg-info'),
}
BLOG_LABEL = {
    'case_confirmed': '관련 블로그 글',
    'blog_case': '블로그 수행 사례',
    'legal_information': '법률정보 글',
}
LINK_LABEL = {
    'https://cheongbyeon.co.kr/family.html': '이혼·가사 업무분야',
    'https://cheongbyeon.co.kr/school.html': '학교폭력 업무분야',
    'https://cheongbyeon.co.kr/criminal.html': '형사 업무분야',
    'https://cheongbyeon.co.kr/civil.html': '민사·부동산 업무분야',
    'https://divorce.cheongbyeon.co.kr/': '이혼·가사 전담센터',
    'https://school.cheongbyeon.co.kr/': '학교폭력 전담센터',
    'https://cheongbyeon.co.kr/success-admin.html': '노동·행정 성공사례',
}

def esc(t):
    return H.escape(t, quote=True)

def norm(t):
    return ''.join(unicodedata.normalize('NFC', t).lower().split())

def main():
    data = json.load(open(os.path.join(ROOT, 'content/practice-topics.json'), encoding='utf-8'))
    reg = {}
    for f in glob.glob(os.path.join(ROOT, 'content/success-*-cases.json')):
        for c in json.load(open(f, encoding='utf-8'))['cases']:
            reg[c['id']] = c['title']

    problems = []
    topics_by_group = {}
    for t in data['topics']:
        topics_by_group.setdefault(t['group_id'], []).append(t)

    out = []
    for g in data['groups']:
        out.append('            <div class="tp-group" data-g="%s">' % g['id'])
        out.append('                <h3 class="tp-gh">%s</h3>' % esc(g['name']))
        out.append('                <div class="tp-items">')
        for t in topics_by_group.get(g['id'], []):
            st_label, st_cls = STATUS[t['evidence_status']]
            keys = norm(t['name'] + ' ' + ' '.join(t.get('aliases', [])) + ' ' + g['name'])
            body = []
            # ① 성공사례 (레지스트리 해석 + 중복 제거)
            seen = set()
            cases = []
            for cid in t['case_ids']:
                if cid in seen:
                    continue
                seen.add(cid)
                if cid not in reg or not os.path.exists(os.path.join(ROOT, 'cases', cid + '.html')):
                    problems.append('%s: 미해결 case_id %s' % (t['id'], cid))
                    continue
                cases.append('<li><a href="/cases/%s.html">%s</a></li>' % (cid, esc(reg[cid])))
            if cases:
                body.append('<p class="tp-k">관련 성공사례</p><ul class="tp-cases">%s</ul>' % ''.join(cases))
            # ② 블로그 (중복 제거)
            blogs = list(dict.fromkeys(t.get('blog_urls', [])))
            if blogs:
                items = ''.join('<li><a href="%s" target="_blank" rel="noopener">%s 보기%s →</a></li>'
                                % (esc(u), BLOG_LABEL[t['evidence_status']], ' %d' % (i + 1) if len(blogs) > 1 else '')
                                for i, u in enumerate(blogs))
                body.append('<ul class="tp-blogs">%s</ul>' % items)
            if t['evidence_status'] == 'legal_information':
                body.append('<p class="tp-note">※ 수행 실적이 아닌 법률정보 안내입니다.</p>')
            # ③ 필러·센터·대체 링크 (중복 제거)
            chips = []
            for u in list(dict.fromkeys(t.get('pillar_urls', []) + t.get('center_urls', []) + ([t['fallback_url']] if t.get('fallback_url') else []))):
                label = LINK_LABEL.get(u)
                if not label:
                    problems.append('%s: 허용 목록 밖 링크 %s' % (t['id'], u))
                    continue
                ext = ' target="_blank" rel="noopener"' if u.startswith('https://divorce.') or u.startswith('https://school.') else ''
                chips.append('<a class="tp-chip" href="%s"%s>%s</a>' % (esc(u), ext, label))
            if chips:
                body.append('<p class="tp-links">%s</p>' % ''.join(chips))
            out.append('''                <details class="topic" data-keys="%s" data-g="%s">
                    <summary><span class="tn">%s</span><span class="tbdg %s">%s</span></summary>
                    <div class="tbody">%s</div>
                </details>''' % (esc(keys), g['id'], esc(t['name']), st_cls, st_label, '\n                        '.join(body)))
        out.append('                </div>')
        out.append('            </div>')

    chips = '\n'.join('            <button type="button" class="tp-cbtn" data-g="%s">%s</button>' % (g['id'], esc(g['name'])) for g in data['groups'])
    page = io.open(PAGE, encoding='utf-8').read()
    for b, e, payload in [('<!-- PRACTICE-CHIPS:BEGIN -->', '<!-- PRACTICE-CHIPS:END -->', chips),
                          ('<!-- PRACTICE-TOPICS:BEGIN -->', '<!-- PRACTICE-TOPICS:END -->', '\n'.join(out))]:
        i0 = page.index(b) + len(b)
        i1 = page.index(e)
        page = page[:i0] + '\n' + payload + '\n' + page[i1:]
    io.open(PAGE, 'w', encoding='utf-8').write(page)

    print('토픽 %d개 / 그룹 %d개 렌더링' % (len(data['topics']), len(data['groups'])))
    if problems:
        print('문제:', *problems, sep='\n  ')
        sys.exit(1)
    print('링크 검증: 이상 없음')

if __name__ == '__main__':
    main()
