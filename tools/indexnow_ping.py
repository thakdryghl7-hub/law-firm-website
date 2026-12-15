#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IndexNow 핑 — 세 사이트의 sitemap URL 전부를 Bing(IndexNow)에 제출.
GitHub Actions에서 실행(로컬 샌드박스는 네트워크 차단). 실패해도 배포와 무관."""
import json, re, urllib.request

KEY = 'd62ae60cc2291ece9dc51af5acf13f05'
HOSTS = ['cheongbyeon.co.kr', 'school.cheongbyeon.co.kr', 'divorce.cheongbyeon.co.kr']

for host in HOSTS:
    try:
        sm = urllib.request.urlopen(f'https://{host}/sitemap.xml', timeout=20).read().decode()
        urls = re.findall(r'<loc>(.*?)</loc>', sm)
        if not urls:
            continue
        body = json.dumps({'host': host, 'key': KEY,
                           'keyLocation': f'https://{host}/{KEY}.txt',
                           'urlList': urls[:10000]}).encode()
        req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body,
                                     headers={'Content-Type': 'application/json; charset=utf-8'})
        r = urllib.request.urlopen(req, timeout=30)
        print(f'{host}: {len(urls)}개 제출 → HTTP {r.status}')
    except Exception as e:
        print(f'{host}: 실패 — {e}')
