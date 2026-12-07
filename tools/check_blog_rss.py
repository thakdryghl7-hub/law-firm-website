#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""네이버 블로그 발행 감지 → 홈페이지 성공사례 자동 발행.

공개 RSS(https://rss.blog.naver.com/cheong_byeon.xml)에서 새 글을 읽어:
  ① review_status가 awaiting_blog(검수 완료·블로그 대기)인 사례와 제목이 일치하면
     → blog_url 기록, published 전환, 상세/목록/검색 인덱스/sitemap 빌드 + 산출물 검증
  ② 이미 발행된 사례 중 blog_url이 비어 있는 것은 링크만 연결·재빌드
등록되지 않은 게시물은 무시한다(자동 발행 금지). 빌드·검증 실패 시 비정상 종료
→ GitHub Actions가 커밋하지 않으므로 이전 버전이 유지된다.
변경 시 'CHANGED' 출력(워크플로가 커밋·배포), 없으면 'NOCHANGE'.
로그인·비공식 API 없이 공개 RSS만 사용한다.

테스트: --posts-file <xml>  (RSS 대신 로컬 XML 사용)
"""
import json, io, os, re, sys, urllib.request, xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_case import (ROOT, FIELDS, OK_STATUS, AWAITING, load_json,  # noqa: E402
                          build_and_verify, log_publish)

RSS = 'https://rss.blog.naver.com/cheong_byeon.xml'

def norm(t):
    return re.sub(r'[\s\W]+', '', str(t or '')).lower()

def parse_posts(xml_bytes):
    posts = []
    for item in ET.fromstring(xml_bytes).iter('item'):
        title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        if title and re.match(r'https://blog\.naver\.com/cheong_byeon/\d+', link):
            posts.append({'ntitle': norm(title), 'title': title, 'link': link})
    return posts

def used_blog_urls():
    used = set()
    for f in FIELDS:
        for c in load_json(os.path.join(ROOT, 'content/success-%s-cases.json' % f))['cases']:
            if c.get('blog_url'):
                used.add(c['blog_url'].strip())
    return used

def match(c, posts, used):
    keys = {k for k in (norm(c.get('source_post_title')), norm(c.get('title'))) if k}
    for p in posts:
        if p['link'] not in used and p['ntitle'] in keys:
            return p
    return None

def sync(posts):
    used = used_blog_urls()
    changed = []
    for f in FIELDS:
        jp = os.path.join(ROOT, 'content/success-%s-cases.json' % f)
        doc = load_json(jp)
        topics = load_json(os.path.join(ROOT, 'content/practice-topics.json'))['topics']
        dirty_link = False
        for c in doc['cases']:
            if c.get('blog_url'):
                continue
            st = c.get('review_status')
            p = match(c, posts, used)
            if not p:
                continue
            if st == AWAITING:
                # 블로그 발행 확인 → 홈페이지 자동 발행
                c['blog_url'] = p['link']
                c['review_status'] = 'published'
                used.add(p['link'])
                io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
                touched = any(c['id'] in t['case_ids'] for t in topics)
                build_and_verify(f, c['id'], c, touched)  # 실패 시 비정상 종료 → 커밋 안 됨
                log_publish({'id': c['id'], 'action': 'auto_publish_from_blog',
                             'blog_url': p['link'], 'post_title': p['title'],
                             'center_feature': bool(c.get('center_feature'))})
                changed.append('자동 발행: %s ← %s' % (c['id'], p['link']))
                if c.get('center_feature'):
                    changed.append('  ↳ 전담센터 대표 사례 반영 지정 — 큐레이션 필요')
            elif st in OK_STATUS:
                c['blog_url'] = p['link']
                used.add(p['link'])
                dirty_link = True
                changed.append('링크 연결: %s ← %s' % (c['id'], p['link']))
        if dirty_link:
            io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
            from publish_case import run as _run
            _run([sys.executable, os.path.join(ROOT, 'tools/build_success.py'), f])
            log_publish({'field': f, 'action': 'rss_link_fill'})
    return changed

def main():
    if '--posts-file' in sys.argv:
        xml = open(sys.argv[sys.argv.index('--posts-file') + 1], 'rb').read()
    else:
        req = urllib.request.Request(RSS, headers={'User-Agent': 'cheongbyeon-site-bot/1.0'})
        xml = urllib.request.urlopen(req, timeout=20).read()
    posts = parse_posts(xml)
    if not posts:
        print('NOCHANGE (RSS 항목 없음)')
        return
    changed = sync(posts)
    if changed:
        print('CHANGED')
        print('\n'.join('  ' + c for c in changed))
    else:
        print('NOCHANGE')

if __name__ == '__main__':
    main()
