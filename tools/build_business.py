# -*- coding: utf-8 -*-
"""법률사무소 청변 — 공식 사업체 정보 단일 관리 빌더.

content/business-info.json(단일 원본)을 읽어 세 사이트의 마커 구간을 정적 HTML로 재생성한다.
  <!-- BIZ-LD:BEGIN/END -->   페이지 유형별 사업체 JSON-LD (대표 엔티티 @id=…/#office 일관 연결)
  <!-- BIZ-NAP:BEGIN/END -->  footer 주소(오시는 길 #location 링크 포함)

대상: law-firm-website 13개 페이지 + school-center + divorce-center (존재할 때만).
JavaScript 없이 전부 정적으로 들어가며, 주소·전화·지도 변경 시 JSON만 고치고 재실행한다.
geo(좌표)는 business-info.json 의 geo 가 채워진 경우에만 출력한다(임의 생성 금지).
"""
import json, os, sys, io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIZ = json.load(open(os.path.join(ROOT, 'content/business-info.json'), encoding='utf-8'))
SITE = BIZ['url'].rstrip('/')

def addr():
    a = dict(BIZ['address'])
    a2 = {'@type': 'PostalAddress'}
    a2.update(a)
    return a2

def area():
    return {'@type': 'Country', 'name': BIZ['area_served']}

def maybe_geo(node):
    if BIZ.get('geo'):
        node['geo'] = {'@type': 'GeoCoordinates',
                       'latitude': BIZ['geo']['latitude'], 'longitude': BIZ['geo']['longitude']}
    return node

def person_ref(p):
    return {'@type': 'Person', '@id': p['id'], 'name': p['name'], 'jobTitle': p['jobTitle'], 'url': p['url']}

def person_full(p):
    n = {'@type': 'Person', '@id': p['id'], 'name': p['name'], 'jobTitle': p['jobTitle'],
         'image': p['image'], 'url': p['url'],
         'worksFor': {'@type': 'LegalService', '@id': BIZ['office_id'], 'name': BIZ['name'], 'url': BIZ['url']},
         'alumniOf': [{'@type': 'EducationalOrganization', 'name': s} for s in p['alumniOf']],
         'knowsAbout': p['knowsAbout'],
         'description': p['description']}
    if p.get('sameAs'):
        n['sameAs'] = p['sameAs']
    if p.get('memberOf'):
        n['memberOf'] = [{'@type': 'Organization', 'name': m} for m in p['memberOf']]
    return n

def office_full():
    n = {'@type': 'LegalService', '@id': BIZ['office_id'],
         'name': BIZ['name'], 'alternateName': BIZ['name_en'],
         'url': BIZ['url'], 'logo': BIZ['logo'], 'image': BIZ['image'],
         'description': BIZ['description'],
         'telephone': BIZ['phone_intl'],
         'address': addr(), 'hasMap': BIZ['map_url'],
         'areaServed': area(), 'sameAs': BIZ['sameAs'],
         'knowsAbout': ['학교폭력', '이혼', '가사', '상속', '형사', '민사', '부동산', '노동', '행정'],
         'employee': [person_ref(p) for p in BIZ['lawyers']],
         'hasOfferCatalog': {'@type': 'OfferCatalog', 'name': '법률서비스',
                             'itemListElement': [
                                 {'@type': 'Offer',
                                  'itemOffered': {'@type': 'Service', 'name': s['name'] + ' 법률서비스', 'url': s['url']}}
                                 for s in BIZ['services']]}}
    return maybe_geo(n)

def office_compact():
    n = {'@type': 'LegalService', '@id': BIZ['office_id'],
         'name': BIZ['name'], 'url': BIZ['url'], 'image': BIZ['image'],
         'telephone': BIZ['phone_intl'], 'address': addr(),
         'hasMap': BIZ['map_url'], 'areaServed': area(), 'sameAs': BIZ['sameAs']}
    return maybe_geo(n)

def center_node(key):
    c = BIZ['centers'][key]
    prov = office_compact()
    prov.pop('sameAs', None)
    return {'@type': 'Service', '@id': c['id'],
            'name': c['name'], 'alternateName': c['alternateName'],
            'serviceType': c['serviceType'], 'description': c['description'],
            'url': c['url'], 'areaServed': area(), 'provider': prov}

def ld_script(payload, indent='    '):
    txt = json.dumps(payload, ensure_ascii=False, indent=2)
    txt = '\n'.join(indent + line for line in txt.split('\n'))
    return '%s<script type="application/ld+json">\n%s\n%s</script>' % (indent, txt, indent)

def graph(nodes):
    return {'@context': 'https://schema.org', '@graph': nodes}

def single(node):
    node = dict(node)
    node['@context'] = 'https://schema.org'
    # @context를 맨 앞으로
    ordered = {'@context': node.pop('@context')}
    ordered.update(node)
    return ordered

def website_node(site):
    if site == 'main':
        return {'@type': 'WebSite', '@id': BIZ['url'].rstrip('/') + '/#website',
                'url': BIZ['url'], 'name': BIZ['name'], 'alternateName': BIZ['name_en'],
                'inLanguage': 'ko', 'publisher': {'@id': BIZ['office_id']}}
    c = BIZ['centers'][site]
    return {'@type': 'WebSite', '@id': c['url'].rstrip('/') + '/#website',
            'url': c['url'], 'name': c['name'],
            'inLanguage': 'ko', 'publisher': {'@id': BIZ['office_id']}}

def payload_for(kind):
    if kind == 'full':
        return graph([office_full(), website_node('main')])
    if kind == 'compact':
        return single(office_compact())
    if kind == 'about':
        office = office_compact()
        office['employee'] = [{'@id': p['id']} for p in BIZ['lawyers']]
        return graph([person_full(p) for p in BIZ['lawyers']] + [office])
    if kind == 'center-school':
        p = next(x for x in BIZ['lawyers'] if x['name'] == '김성찬')
        return graph([center_node('school'), person_full(p), website_node('school')])
    if kind == 'center-divorce':
        return graph([center_node('divorce'), website_node('divorce')])
    raise ValueError(kind)

def nap_html(site):
    a = BIZ['address_display']
    if site == 'main':
        return '<p><a href="/index.html#location" class="hover:text-white transition">%s</a></p>' % a
    if site == 'school':
        return ('<a href="https://cheongbyeon.co.kr/index.html#location" style="color:inherit" '
                'title="오시는 길">%s</a> · 상담 %s (24시간)' % (a, BIZ['phone_display']))
    if site == 'divorce':
        return ('<a href="https://cheongbyeon.co.kr/index.html#location" style="color:inherit" '
                'title="오시는 길">%s (루원시티)</a>' % a)
    raise ValueError(site)

def splice(path, marker, payload):
    page = io.open(path, encoding='utf-8').read()
    b, e = '<!-- %s:BEGIN -->' % marker, '<!-- %s:END -->' % marker
    if b not in page or e not in page:
        return False
    i0 = page.index(b) + len(b)
    i1 = page.index(e)
    page = page[:i0] + '\n' + payload + '\n' + page[i1:]
    io.open(path, 'w', encoding='utf-8').write(page)
    return True

PAGES = [
    ('index.html', 'full'), ('about.html', 'about'), ('contact.html', 'compact'),
    ('family.html', 'compact'), ('school.html', 'compact'), ('criminal.html', 'compact'),
    ('civil.html', 'compact'), ('success.html', 'compact'),
    ('success-family.html', 'compact'), ('success-school.html', 'compact'),
    ('success-criminal.html', 'compact'), ('success-civil.html', 'compact'),
    ('success-admin.html', 'compact'),
]
CENTERS = [
    (os.path.join(ROOT, '..', 'school-center', 'index.html'), 'center-school', 'school'),
    (os.path.join(ROOT, '..', 'divorce-center', 'index.html'), 'center-divorce', 'divorce'),
]

def main():
    done, missing = [], []
    for name, kind in PAGES:
        path = os.path.join(ROOT, name)
        ld = splice(path, 'BIZ-LD', ld_script(payload_for(kind)))
        nap = splice(path, 'BIZ-NAP', ' ' * 20 + nap_html('main'))
        done.append('%s: LD=%s NAP=%s' % (name, 'OK' if ld else '—', 'OK' if nap else '—'))
        if not ld:
            missing.append(name + ' (BIZ-LD 마커 없음)')
    for path, kind, site in CENTERS:
        if not os.path.exists(path):
            done.append('%s: 저장소 없음(건너뜀)' % path)
            continue
        ld = splice(path, 'BIZ-LD', ld_script(payload_for(kind), indent=''))
        nap = splice(path, 'BIZ-NAP', nap_html(site))
        done.append('%s: LD=%s NAP=%s' % (os.path.relpath(path, ROOT), 'OK' if ld else '—', 'OK' if nap else '—'))
        if not ld:
            missing.append(path + ' (BIZ-LD 마커 없음)')
    print('\n'.join(done))
    if missing:
        print('오류: 마커 미발견', *missing, sep='\n  ')
        sys.exit(1)
    print('완료 — 전체 사업체 정보가 business-info.json 기준으로 갱신됨')

if __name__ == '__main__':
    main()
