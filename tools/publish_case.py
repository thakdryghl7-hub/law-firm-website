#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""법률사무소 청변 — 성공사례 콘텐츠 발행 파이프라인.

콘텐츠 패키지(intake/<슬러그>/)를 받아 검증 → 개인정보 스캔 → 중복 검사 →
사건 ID 부여 → content/success-{분야}-cases.json 병합 → (승인 시) 이미지 최적화,
상세/목록/허브/검색 인덱스/sitemap 재빌드 → 산출물 검증 → 발행 이력 기록.
어느 단계든 실패하면 작업트리를 원복하고 종료 코드 1로 배포를 중단한다.

사용법
  python3 tools/publish_case.py intake/<슬러그>            # 등록(검수 대기) — 홈페이지 미노출
  python3 tools/publish_case.py intake/<슬러그> --approve  # 검수 완료 발행(빌드까지)
  python3 tools/publish_case.py --approve-id family-21     # 대기 중 사례를 승인·발행
  python3 tools/publish_case.py --set-blog-url family-21 <URL>  # 블로그 발행 URL 등록
  python3 tools/publish_case.py intake/<슬러그> --dry-run  # 임시 복사본에서 전체 리허설
  (이 스크립트는 git 커밋/푸시는 하지 않는다. 커밋·푸시가 곧 배포다.)

패키지 구성 (intake/README.md 참고)
  package.json  — field, case(사례 JSON 본문), topic_ids(선택), lawyer, source_post_title
  blog.md       — 네이버 블로그 원고(보관·대조용, 홈페이지에는 미게시)
  images/       — 공개용 비식별 이미지(첫 번째가 대표 증빙 이미지)
"""
import json, io, os, re, sys, glob, shutil, hashlib, subprocess, tempfile, datetime, html as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ['family', 'school', 'criminal', 'civil', 'admin']
OK_STATUS = {'approved', 'copy_completed', 'copy_completed_source_limited', 'published'}
AWAITING = 'awaiting_blog'  # 검수 완료·블로그 발행 대기(홈페이지 미노출)
REQ_CASE = ['title', 'badge', 'type_label', 'filter_categories', 'summary', 'detail', 'seo']
REQ_DETAIL = ['summary_line', 'issues', 'overview', 'assistance', 'result', 'implications']
REQ_SEO = ['title', 'description', 'image_alt']

# ─── 개인정보·원본자료 유출 차단 패턴 (공개 저장소 전제) ───
PII_PATTERNS = [
    (r'\b\d{6}\s?-\s?[1-4]\d{6}\b', '주민등록번호 형식'),
    (r'20\d{2}\s?(?:가단|가합|가소|드단|드합|너|느단|느합|고단|고합|고정|노|도|므|재|즈단|즈합|카단|카합|초임|초보|형제)\s?\d+', '사건번호 형식'),
    (r'(?:의뢰인|피해자|미성년자?)[\s의]*(?:실명|성명은|이름은)', '의뢰인 실명 언급 의심'),
]
BANNED_FILENAME = re.compile(r'(의견서|결정문.?원본|판결문.?원본|소장|대화|카톡|kakao|주민|신분증|등본)', re.I)
ALLOWED_IMG_EXT = {'.jpg', '.jpeg', '.png', '.webp'}

def die(msg):
    print('✖ 중단: %s' % msg)
    sys.exit(1)

def load_json(p):
    return json.load(open(p, encoding='utf-8'))

def norm(t):
    return re.sub(r'\s+', '', str(t or '')).lower()

def pii_scan(texts, where):
    """대법원·헌재 등 공개 판례 인용(예: 대법원 2013므2250)은 제외하고 스캔."""
    hits = []
    for t in texts:
        for pat, label in PII_PATTERNS:
            for m in re.finditer(pat, t):
                ctx = t[max(0, m.start() - 20):m.start()]
                if label == '사건번호 형식' and re.search(r'대법원|대판|헌법재판소|헌재|전원합의체', ctx):
                    continue
                hits.append('%s: %s → "%s"' % (where, label, m.group(0)[:40]))
    return hits

# ─────────────────────────────────────────────────────────
def validate_package(pkg_dir):
    pj = os.path.join(pkg_dir, 'package.json')
    if not os.path.exists(pj):
        die('package.json 없음: ' + pkg_dir)
    pkg = load_json(pj)
    errs = []
    field = pkg.get('field')
    if field not in FIELDS:
        errs.append('field는 %s 중 하나여야 함 (현재: %s)' % (FIELDS, field))
    case = pkg.get('case') or {}
    for k in REQ_CASE:
        if not case.get(k):
            errs.append('case.%s 누락' % k)
    for k in REQ_DETAIL:
        if not (case.get('detail') or {}).get(k):
            errs.append('case.detail.%s 누락' % k)
    for k in REQ_SEO:
        if not (case.get('seo') or {}).get(k):
            errs.append('case.seo.%s 누락' % k)
    if not isinstance(case.get('detail', {}).get('issues'), list):
        errs.append('case.detail.issues는 목록이어야 함')
    if not pkg.get('lawyer'):
        errs.append('lawyer(담당변호사) 누락')
    if pkg.get('pii_cleared') is not True:
        errs.append('pii_cleared(개인정보 비식별 검수 완료 플래그)가 true가 아님 — 자동 발행 불가')
    # 이미지
    imgs = sorted(glob.glob(os.path.join(pkg_dir, 'images', '*')))
    if not imgs:
        errs.append('images/ 에 공개용 이미지가 1장 이상 필요')
    for f in imgs:
        if os.path.splitext(f)[1].lower() not in ALLOWED_IMG_EXT:
            errs.append('허용되지 않는 이미지 형식: ' + os.path.basename(f))
        if BANNED_FILENAME.search(os.path.basename(f)):
            errs.append('원본 자료로 의심되는 파일명: ' + os.path.basename(f))
    # 패키지 내 금지 파일
    for f in glob.glob(os.path.join(pkg_dir, '**', '*'), recursive=True):
        if os.path.isfile(f) and BANNED_FILENAME.search(os.path.basename(f)):
            errs.append('원본 자료로 의심되는 파일 포함: ' + os.path.relpath(f, pkg_dir))
    # PII 스캔: 사례 본문 + 블로그 원고
    texts = [json.dumps(case, ensure_ascii=False)]
    blog_md = os.path.join(pkg_dir, 'blog.md')
    if os.path.exists(blog_md):
        texts.append(io.open(blog_md, encoding='utf-8').read())
    hits = pii_scan(texts, os.path.basename(pkg_dir))
    if hits:
        errs += ['개인정보/사건번호 의심: ' + h for h in hits]
    return pkg, imgs, errs

def dedup_check(pkg, imgs):
    """전 분야 JSON과 제목·블로그URL·이미지 해시 대조."""
    new_title = norm(pkg['case']['title'])
    new_src = norm(pkg.get('source_post_title'))
    new_blog = (pkg.get('blog_url') or '').strip()
    new_hashes = {hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in imgs}
    probs = []
    for f in FIELDS:
        doc = load_json(os.path.join(ROOT, 'content/success-%s-cases.json' % f))
        for c in doc['cases']:
            if norm(c['title']) == new_title:
                probs.append('제목 동일: %s (%s)' % (c['id'], c['title']))
            if new_src and norm(c.get('source_post_title')) == new_src:
                probs.append('원본 게시물 동일: %s' % c['id'])
            if new_blog and (c.get('blog_url') or '').strip() == new_blog:
                probs.append('블로그 URL 동일: %s' % c['id'])
            img = (c.get('image') or {}).get('file')
            if img:
                p = os.path.join(ROOT, img)
                if os.path.exists(p):
                    if hashlib.sha256(open(p, 'rb').read()).hexdigest() in new_hashes:
                        probs.append('동일 이미지 사용 중: %s (%s)' % (c['id'], img))
    return probs

def next_id(field):
    doc = load_json(os.path.join(ROOT, 'content/success-%s-cases.json' % field))
    n = max((c['success_case_no'] for c in doc['cases']), default=0) + 1
    return '%s-%02d' % (field, n), n, doc

def optimize_image(src, dst, max_w=1600, quality=82):
    try:
        from PIL import Image
        im = Image.open(src)
        im = im.convert('RGB') if im.mode in ('P', 'RGBA') and dst.lower().endswith(('.jpg', '.jpeg')) else im
        if im.width > max_w:
            im = im.resize((max_w, int(im.height * max_w / im.width)))
        im.save(dst, quality=quality, optimize=True)
    except ImportError:
        shutil.copy2(src, dst)

def run(cmd, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        die('명령 실패: ' + ' '.join(cmd))
    return r.stdout

def verify_output(root, field, case_id, case):
    """빌드 산출물 검증: 상세 페이지 존재·원고 반영·LD 파싱·sitemap 등재."""
    page_p = os.path.join(root, 'cases', case_id + '.html')
    if not os.path.exists(page_p):
        die('상세 페이지 미생성: ' + page_p)
    page = io.open(page_p, encoding='utf-8').read()
    for key in ['overview', 'assistance', 'result']:
        frag = H.escape(case['detail'][key], quote=False)[:80]
        if frag not in page and case['detail'][key][:80] not in page:
            die('상세 페이지에 원고 미반영: detail.%s' % key)
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        json.loads(m.group(1))
    sm = io.open(os.path.join(root, 'sitemap.xml'), encoding='utf-8').read()
    if '/cases/%s.html' % case_id not in sm:
        die('sitemap에 미등재: ' + case_id)
    lst = io.open(os.path.join(root, {'family': 'success-family.html', 'school': 'success-school.html',
                                      'criminal': 'success-criminal.html', 'civil': 'success-civil.html',
                                      'admin': 'success-admin.html'}[field]), encoding='utf-8').read()
    if 'cases/%s.html' % case_id not in lst:
        die('분야 목록에 카드 미생성: ' + case_id)
    print('✔ 산출물 검증 통과: 상세·목록·sitemap·LD')

def log_publish(entry):
    p = os.path.join(ROOT, 'content/publish-log.json')
    log = load_json(p) if os.path.exists(p) else {'log': []}
    entry['at'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    log['log'].append(entry)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(log, ensure_ascii=False, indent=2) + '\n')

# ─────────────────────────────────────────────────────────
def cmd_intake(pkg_dir, approve, dry):
    global ROOT
    pkg, imgs, errs = validate_package(pkg_dir)
    if errs:
        print('검증 실패 %d건:' % len(errs), *['  - ' + e for e in errs], sep='\n')
        sys.exit(1)
    print('✔ 패키지 검증 통과 (필수 필드·개인정보 스캔)')
    probs = dedup_check(pkg, imgs)
    if probs:
        print('중복 의심 %d건:' % len(probs), *['  - ' + p for p in probs], sep='\n')
        die('동일 사건 중복 등록 차단 — 기존 사례를 수정하려면 content JSON을 직접 편집하세요')
    print('✔ 중복 없음 (제목·원본 게시물·블로그 URL·이미지 해시 5개 분야 대조)')

    if dry:
        tmp = tempfile.mkdtemp(prefix='cb-dryrun-')
        work = os.path.join(tmp, 'site')
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns('.git'))
        print('· 드라이런: 임시 복사본 %s 에서 진행 (원본 무변경)' % work)
        ROOT = work

    field = pkg['field']
    case_id, no, doc = next_id(field)
    case = dict(pkg['case'])
    case['id'] = case_id
    case['success_case_no'] = no
    case['display_order'] = no
    if approve:
        case['review_status'] = 'published' if pkg.get('blog_url') else AWAITING
    else:
        case['review_status'] = 'pending_review'
    case['center_feature'] = bool(pkg.get('center_feature'))
    case.setdefault('blog_url', pkg.get('blog_url'))
    case.setdefault('source_post_title', pkg.get('source_post_title'))
    case['lawyer'] = pkg['lawyer']
    # 이미지 반입(최적화 후 저장)
    img0 = imgs[0]
    ext = '.jpg' if os.path.splitext(img0)[1].lower() in ('.jpg', '.jpeg') else os.path.splitext(img0)[1].lower()
    img_name = case_id + ext
    optimize_image(img0, os.path.join(ROOT, img_name))
    case['image'] = {'file': img_name, 'path': 'https://cheongbyeon.co.kr/' + img_name,
                     'alt_existing': case['seo']['image_alt']}
    doc['cases'].append(case)
    jp = os.path.join(ROOT, 'content/success-%s-cases.json' % field)
    io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
    print('✔ 등록: %s (%s)' % (case_id, case['review_status']))

    # 세부 업무분야 검색 인덱스 연결
    if pkg.get('topic_ids'):
        tp = os.path.join(ROOT, 'content/practice-topics.json')
        topics = load_json(tp)
        tmap = {t['id']: t for t in topics['topics']}
        for tid in pkg['topic_ids']:
            if tid not in tmap:
                die('존재하지 않는 topic_id: ' + tid)
            if case_id not in tmap[tid]['case_ids']:
                tmap[tid]['case_ids'].append(case_id)
        io.open(tp, 'w', encoding='utf-8').write(json.dumps(topics, ensure_ascii=False, indent=2) + '\n')
        print('✔ 검색 인덱스 토픽 연결: %s' % ', '.join(pkg['topic_ids']))

    if case['review_status'] == 'published':
        build_and_verify(field, case_id, case, bool(pkg.get('topic_ids')))
    elif case['review_status'] == AWAITING:
        print('· 블로그 발행 대기(awaiting_blog) — 네이버 게시가 감지되면 자동 발행됩니다. 홈페이지 미노출')
    else:
        print('· 검수 대기 상태 — 홈페이지에는 노출되지 않음. 승인 시: --approve-id %s' % case_id)
    if case['center_feature']:
        print('· 전담센터 대표 성공사례 반영 지정됨 — 발행 후 큐레이션 반영 필요(publish-log에 기록)')
    log_publish({'id': case_id, 'action': case['review_status'],
                 'center_feature': case['center_feature'],
                 'lawyer': pkg['lawyer'], 'package': os.path.basename(pkg_dir.rstrip('/')),
                 'dry_run': dry})
    if dry:
        print('✔ 드라이런 전체 통과 — 실제 파일은 변경되지 않았습니다')
    return case_id

def rebuild_all():
    """sitemap.xml은 빌더마다 자기 구역을 끝으로 옮기므로, CI(ci_validate)와 같은 순서로 전부 재생성."""
    for f in FIELDS:
        run([sys.executable, os.path.join(ROOT, 'tools/build_success.py'), f])
    run([sys.executable, os.path.join(ROOT, 'tools/build_topics.py')])
    run([sys.executable, os.path.join(ROOT, 'tools/build_guides.py')])

def build_and_verify(field, case_id, case, topics_touched):
    rebuild_all()
    print('✔ 빌드: 상세 %s + %s 목록 + sitemap' % (case_id, field))
    print('✔ 빌드: 세부 업무분야 검색 인덱스(success.html)·가이드 sitemap')
    verify_output(ROOT, field, case_id, case)

def cmd_approve_id(case_id):
    field = case_id.rsplit('-', 1)[0]
    jp = os.path.join(ROOT, 'content/success-%s-cases.json' % field)
    doc = load_json(jp)
    c = next((x for x in doc['cases'] if x['id'] == case_id), None)
    if not c:
        die('사례 없음: ' + case_id)
    if c.get('review_status') in OK_STATUS:
        die('이미 승인·발행된 사례: ' + case_id)
    if c.get('blog_url'):
        c['review_status'] = 'published'
        io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
        touched = any(case_id in t['case_ids'] for t in load_json(os.path.join(ROOT, 'content/practice-topics.json'))['topics'])
        build_and_verify(field, case_id, c, touched)
        log_publish({'id': case_id, 'action': 'approve+publish'})
        print('✔ 승인·발행 완료: %s — 커밋·푸시하면 배포됩니다' % case_id)
    else:
        c['review_status'] = AWAITING
        io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
        log_publish({'id': case_id, 'action': 'approved_awaiting_blog'})
        print('✔ 승인 완료: %s — 블로그 발행 대기(awaiting_blog). 네이버 게시가 감지되면 자동 발행됩니다' % case_id)
        print('  (즉시 발행: --set-blog-url %s <글URL>)' % case_id)

def cmd_set_blog_url(case_id, url):
    if not re.match(r'^https://blog\.naver\.com/cheong_byeon/\d+$', url):
        die('공식 블로그 글 URL 형식이 아님 (https://blog.naver.com/cheong_byeon/<글번호>)')
    field = case_id.rsplit('-', 1)[0]
    jp = os.path.join(ROOT, 'content/success-%s-cases.json' % field)
    doc = load_json(jp)
    c = next((x for x in doc['cases'] if x['id'] == case_id), None)
    if not c:
        die('사례 없음: ' + case_id)
    for f in FIELDS:
        for x in load_json(os.path.join(ROOT, 'content/success-%s-cases.json' % f))['cases']:
            if x['id'] != case_id and (x.get('blog_url') or '') == url:
                die('이미 %s에 등록된 블로그 URL' % x['id'])
    c['blog_url'] = url
    if c.get('review_status') == AWAITING:
        c['review_status'] = 'published'
        io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
        touched = any(case_id in t['case_ids'] for t in load_json(os.path.join(ROOT, 'content/practice-topics.json'))['topics'])
        build_and_verify(field, case_id, c, touched)
        log_publish({'id': case_id, 'action': 'blog_publish', 'blog_url': url,
                     'center_feature': bool(c.get('center_feature'))})
        print('✔ 블로그 발행 확인 → 홈페이지 발행 완료: %s — 커밋·푸시하면 배포됩니다' % case_id)
    elif c.get('review_status') in OK_STATUS:
        io.open(jp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')
        rebuild_all()
        log_publish({'id': case_id, 'action': 'set_blog_url', 'blog_url': url})
        print('✔ 블로그 링크 갱신: %s ← %s' % (case_id, url))
    else:
        die('검수 승인 전 상태(%s) — 먼저 --approve-id %s' % (c.get('review_status'), case_id))

def restore_on_fail():
    subprocess.run(['git', 'checkout', '--', '.'], cwd=ROOT)
    subprocess.run(['git', 'clean', '-fd', '--', 'cases'], cwd=ROOT)

if __name__ == '__main__':
    args = sys.argv[1:]
    try:
        if not args:
            print(__doc__)
            sys.exit(0)
        if args[0] == '--approve-id':
            cmd_approve_id(args[1])
        elif args[0] == '--set-blog-url':
            cmd_set_blog_url(args[1], args[2])
        else:
            cmd_intake(args[0].rstrip('/'), approve='--approve' in args, dry='--dry-run' in args)
    except SystemExit as e:
        if e.code not in (0, None) and '--dry-run' not in args:
            print('… 작업트리 원복(git checkout) — 배포 중단')
            restore_on_fail()
        raise
