#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""네이버 블로그 RSS 감지 — 신규 게시물과 blog_url이 비어 있는 성공사례를 자동 연결.

https://rss.blog.naver.com/cheong_byeon.xml 을 읽어, source_post_title(또는 제목)과
일치하는 글을 찾으면 해당 사례의 blog_url을 채우고 그 분야 페이지를 재빌드한다.
변경이 있으면 종료 코드 0 + 'CHANGED' 출력(GitHub Actions가 커밋), 없으면 'NOCHANGE'.
로그인·비공식 API 없이 공개 RSS만 사용한다.
"""
import json, io, os, re, sys, subprocess, urllib.request, xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RSS = 'https://rss.blog.naver.com/cheong_byeon.xml'
FIELDS = ['family', 'school', 'criminal', 'civil', 'admin']
OK_STATUS = {'approved', 'copy_completed', 'copy_completed_source_limited'}

def norm(t):
    return re.sub(r'[\s\W]+', '', str(t or '')).lower()

def main():
    req = urllib.request.Request(RSS, headers={'User-Agent': 'cheongbyeon-site-bot/1.0'})
    xml = urllib.request.urlopen(req, timeout=20).read()
    root = ET.fromstring(xml)
    posts = []
    for item in root.iter('item'):
        title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        m = re.match(r'https://blog\.naver\.com/cheong_byeon/(\d+)', link)
        if title and m:
            posts.append((norm(title), title, link))
    if not posts:
        print('NOCHANGE (RSS 항목 없음)')
        return
    used = set()
    for f in FIELDS:
        for c in json.load(open(os.path.join(ROOT, 'content/success-%s-cases.json' % f), encoding='utf-8'))['cases']:
            if c.get('blog_url'):
                used.add(c['blog_url'].strip())
    changed = []
    for f in FIELDS:
        jp = os.path.join(ROOT, 'content/success-%s-cases.json' % f)
        doc = json.load(open(jp, encoding='utf-8'))
        dirty = False
        for c in doc['cases']:
            if c.get('blog_url'):
                continue
            keys = [norm(c.get('source_post_title')), norm(c.get('title'))]
            for ntitle, title, link in posts:
                if link in used:
                    continue
                if (keys[0] and keys[0] == ntitle) or keys[1] == ntitle:
                    c['blog_url'] = link
                    used.add(link)
                    dirty = True
                    changed.append('%s ← %s (%s)' % (c['id'], link, title[:40]))
                    break
        if dirty:
            io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/build_success.py'), f],
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stderr[-1500:])
                sys.exit(1)
    if changed:
        print('CHANGED')
        print('\n'.join('  ' + c for c in changed))
    else:
        print('NOCHANGE')

if __name__ == '__main__':
    main()
