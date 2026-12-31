#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 안전망 검사 — content-validate 워크플로와 로컬에서 동일하게 실행.

1) content/*.json 문법·필수 필드
2) 공개 저장소 개인정보 패턴 스캔 (content + intake + blog.md)
3) intake 패키지 사전 검증 (등록은 하지 않음)
4) 빌드 재현: JSON → HTML 재생성 결과가 커밋본과 일치하는지 (lastmod 제외)
5) 링크 검사: 성공사례 상세·목록·검색 인덱스의 내부 링크 실존 여부
실패 시 종료 코드 1 — 배포 중단 신호."""
import json, io, os, re, sys, glob, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_case import PII_PATTERNS, pii_scan, validate_package, FIELDS, OK_STATUS  # noqa: E402

errs = []

# 1) JSON 문법 + 사례 필수 필드
for p in sorted(glob.glob(os.path.join(ROOT, 'content/*.json'))):
    try:
        doc = json.load(open(p, encoding='utf-8'))
    except Exception as e:
        errs.append('%s: JSON 파싱 실패 — %s' % (os.path.basename(p), e))
        continue
    if 'success-' in p:
        ids = [c['id'] for c in doc['cases']]
        if len(ids) != len(set(ids)):
            errs.append('%s: 중복 id 존재' % os.path.basename(p))
        for c in doc['cases']:
            if c.get('review_status') in OK_STATUS or c.get('review_status') == 'awaiting_blog':
                for k in ('title', 'detail', 'seo', 'image'):
                    if not c.get(k):
                        errs.append('%s/%s: 발행 사례에 %s 누락' % (os.path.basename(p), c['id'], k))

# 2) 개인정보 패턴 (발행 대상 텍스트)
texts = []
for p in sorted(glob.glob(os.path.join(ROOT, 'content/success-*-cases.json'))):
    texts.append((os.path.basename(p), io.open(p, encoding='utf-8').read()))
for p in sorted(glob.glob(os.path.join(ROOT, 'intake/*/blog.md'))) + sorted(glob.glob(os.path.join(ROOT, 'intake/*/package.json'))):
    texts.append((os.path.relpath(p, ROOT), io.open(p, encoding='utf-8').read()))
for name, t in texts:
    errs += ['개인정보 의심 ' + h for h in pii_scan([t], name)]

# 3) intake 패키지 사전 검증
for d in sorted(glob.glob(os.path.join(ROOT, 'intake/*/'))):
    if os.path.basename(d.rstrip('/')).startswith('_'):
        continue
    _, _, perrs = validate_package(d.rstrip('/'))
    errs += ['intake/%s: %s' % (os.path.basename(d.rstrip('/')), e) for e in perrs]

# 4) 빌드 재현 (lastmod 제외 diff)
clean = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
if clean:
    print('· 작업트리에 커밋되지 않은 변경 존재 — 빌드 재현 검사 건너뜀')
else:
    for f in FIELDS:
        r = subprocess.run([sys.executable, 'tools/build_success.py', f], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            errs.append('빌드 실패(%s): %s' % (f, r.stderr[-400:]))
    r = subprocess.run([sys.executable, 'tools/build_topics.py'], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        errs.append('검색 인덱스 빌드 실패: ' + (r.stdout + r.stderr)[-400:])
    # 법률정보 가이드도 sitemap.xml을 갱신하므로 마지막에 함께 재생성해야 커밋본과 순서가 일치함
    r = subprocess.run([sys.executable, 'tools/build_guides.py'], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        errs.append('가이드 빌드 실패: ' + (r.stdout + r.stderr)[-400:])
    # --name-only는 -I를 무시하므로 텍스트 diff로 판단(lastmod 날짜 차이는 허용)
    d = subprocess.run(['git', 'diff', '-I', '<lastmod>'], cwd=ROOT, capture_output=True, text=True).stdout
    if d.strip():
        names = ', '.join(sorted(set(re.findall(r'^\+\+\+ b/(.+)$', d, re.M))))
        errs.append('빌드 재현 불일치(커밋본 ≠ JSON 재생성): ' + names[:300])
    subprocess.run(['git', 'checkout', '--', '.'], cwd=ROOT, capture_output=True)

# 5) 링크 검사 (성공사례 체계)
pages = glob.glob(os.path.join(ROOT, 'success*.html')) + glob.glob(os.path.join(ROOT, 'cases/*.html'))
for p in pages:
    s = io.open(p, encoding='utf-8').read()
    base = os.path.dirname(p)
    for href in re.findall(r'href="([^"#?]+?)(?:[#?][^"]*)?"', s):
        if href.startswith(('http', 'tel:', 'mailto:', '//', 'javascript')):
            continue
        tgt = os.path.normpath(os.path.join(base, href)) if not href.startswith('/') else os.path.normpath(ROOT + href)
        if not os.path.exists(tgt):
            errs.append('%s: 끊어진 링크 %s' % (os.path.relpath(p, ROOT), href))
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        try:
            json.loads(m.group(1))
        except Exception as e:
            errs.append('%s: LD 파싱 실패 %s' % (os.path.relpath(p, ROOT), e))

if errs:
    print('✖ 검사 실패 %d건' % len(errs))
    print('\n'.join('  - ' + e for e in errs[:60]))
    sys.exit(1)
print('✔ ci_validate 통과: JSON·개인정보·intake·빌드 재현·링크·LD')
