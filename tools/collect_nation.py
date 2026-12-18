#!/usr/bin/env python3
"""자재SOS 전국 자재상 수집 — 카카오 로컬 키워드 검색으로 전국 격자를 훑는다.

- 고기없소(gogieopso) 수집 파이프라인과 같은 방식: 전국 도시 범위를 격자로 나눠
  키워드('철물'·'공구'·'전기자재' …)로 카카오 로컬을 조회하고, 응답 문서를 id 로 중복 제거한다.
- 1차(core): 전국 100개 도시권 3km 격자 × 핵심 키워드 3개(철물·공구·전기자재)
- 2차(extra): 6대 광역시(서울·부산·대구·인천·대전·광주) + 밀집 도시 2.5km 격자 × 나머지 키워드
  (건재·페인트·배관·에어컨·조명·목재·타일)
- 결과: tools/tmp/nation_places.json (id→문서), 진행: tools/tmp/nation_done.json
사용: python3 collect_nation.py [초예산] [core|extra|all]
"""
import json, math, os, sys, threading, time, queue, urllib.parse, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(BASE, 'tmp')
os.makedirs(TMP, exist_ok=True)
QUEUE_F = os.path.join(TMP, 'nation_queue.json')
DONE_F = os.path.join(TMP, 'nation_done.json')
PLACES_F = os.path.join(TMP, 'nation_places.json')

KEY = '560058eeac56bf51018986bbd66d431c'   # kiyoung762-design.github.io 등록 키 (REST 로컬 검색에도 사용)
H = {'Authorization': 'KakaoAK ' + KEY,
     'KA': 'sdk/1.0 os/javascript origin/https://kiyoung762-design.github.io'}

CORE_KWS = ['철물', '공구', '전기자재']
EXTRA_KWS = ['건재', '페인트', '배관', '에어컨', '조명', '목재', '타일']
DENSE_AREAS = {'서울', '부산', '대구', '인천', '대전', '광주'}
DENSE_KWS = ['건재', '페인트', '배관', '에어컨', '조명', '목재']

# (라벨, lat0, lat1, lng0, lng1) — 고기없소 전국 확장에서 검증한 도시권 범위 100곳
BOXES = [
    ("광주", 35.02, 35.28, 126.7, 127.0), ("서울", 37.43, 37.69, 126.77, 127.19),
    ("부산", 35.04, 35.28, 128.96, 129.24), ("대구", 35.76, 35.94, 128.52, 128.7),
    ("인천", 37.38, 37.57, 126.6, 126.78), ("대전", 36.28, 36.45, 127.33, 127.48),
    ("울산", 35.46, 35.61, 129.23, 129.42), ("수원", 37.22, 37.34, 126.95, 127.08),
    ("성남", 37.38, 37.47, 127.08, 127.18), ("청주", 36.58, 36.69, 127.4, 127.53),
    ("전주", 35.77, 35.89, 127.07, 127.2), ("창원", 35.17, 35.29, 128.58, 128.74),
    ("제주", 33.43, 33.54, 126.43, 126.63), ("세종", 36.47, 36.65, 127.2, 127.36),
    ("서귀포", 33.22, 33.34, 126.53, 126.7), ("제주동부", 33.45, 33.52, 126.65, 126.95),
    ("제주서부", 33.3, 33.45, 126.2, 126.43), ("고양", 37.59, 37.71, 126.81, 126.95),
    ("용인", 37.19, 37.35, 127.08, 127.26), ("부천", 37.47, 37.55, 126.74, 126.83),
    ("안산", 37.27, 37.36, 126.77, 126.9), ("안양", 37.37, 37.43, 126.89, 126.97),
    ("남양주", 37.58, 37.68, 127.12, 127.26), ("화성", 37.13, 37.28, 126.79, 126.99),
    ("평택", 36.96, 37.09, 126.94, 127.11), ("시흥", 37.33, 37.46, 126.74, 126.86),
    ("파주", 37.71, 37.83, 126.7, 126.83), ("의정부", 37.71, 37.79, 127.01, 127.09),
    ("김포", 37.59, 37.69, 126.66, 126.76), ("하남", 37.5, 37.56, 127.17, 127.24),
    ("광명", 37.46, 37.5, 126.84, 126.89), ("군포", 37.33, 37.37, 126.92, 126.97),
    ("오산", 37.13, 37.18, 127.04, 127.1), ("이천", 37.23, 37.3, 127.41, 127.49),
    ("안성", 37.0, 37.05, 127.24, 127.31), ("구리", 37.57, 37.61, 127.11, 127.15),
    ("양주", 37.77, 37.83, 127.02, 127.08), ("포천", 37.86, 37.93, 127.17, 127.25),
    ("동두천", 37.88, 37.92, 127.04, 127.08), ("여주", 37.27, 37.32, 127.61, 127.67),
    ("과천", 37.41, 37.45, 126.98, 127.02), ("광주경기", 37.39, 37.45, 127.22, 127.32),
    ("춘천", 37.84, 37.9, 127.69, 127.77), ("원주", 37.3, 37.38, 127.9, 128.0),
    ("강릉", 37.73, 37.8, 128.85, 128.94), ("속초", 38.17, 38.23, 128.55, 128.62),
    ("동해", 37.49, 37.54, 129.08, 129.15), ("삼척", 37.41, 37.46, 129.14, 129.19),
    ("홍천", 37.66, 37.71, 127.85, 127.91), ("평창", 37.58, 37.63, 128.36, 128.42),
    ("철원", 38.12, 38.17, 127.28, 127.34), ("충주", 36.95, 37.01, 127.88, 127.96),
    ("제천", 37.11, 37.16, 128.16, 128.22), ("음성", 36.92, 36.96, 127.66, 127.71),
    ("진천", 36.84, 36.88, 127.41, 127.46), ("옥천", 36.28, 36.33, 127.54, 127.6),
    ("천안", 36.76, 36.86, 127.11, 127.22), ("아산", 36.75, 36.82, 126.98, 127.08),
    ("서산", 36.75, 36.81, 126.42, 126.48), ("당진", 36.87, 36.92, 126.6, 126.67),
    ("공주", 36.43, 36.48, 127.09, 127.16), ("논산", 36.16, 36.21, 127.07, 127.13),
    ("보령", 36.31, 36.36, 126.56, 126.63), ("홍성", 36.57, 36.62, 126.63, 126.69),
    ("예산", 36.65, 36.7, 126.81, 126.87), ("태안", 36.72, 36.77, 126.27, 126.33),
    ("익산", 35.91, 35.98, 126.93, 127.02), ("군산", 35.94, 36.0, 126.68, 126.75),
    ("정읍", 35.54, 35.59, 126.83, 126.89), ("남원", 35.38, 35.43, 127.35, 127.41),
    ("김제", 35.77, 35.82, 126.85, 126.91), ("목포", 34.77, 34.83, 126.35, 126.42),
    ("여수", 34.72, 34.78, 127.7, 127.78), ("순천", 34.91, 34.98, 127.45, 127.53),
    ("광양", 34.92, 34.96, 127.67, 127.73), ("나주", 34.99, 35.04, 126.68, 126.74),
    ("담양", 35.29, 35.34, 126.96, 127.02), ("무안", 34.96, 35.01, 126.43, 126.49),
    ("해남", 34.54, 34.59, 126.57, 126.63), ("보성", 34.75, 34.8, 127.05, 127.11),
    ("영암", 34.78, 34.82, 126.66, 126.72), ("포항", 35.98, 36.1, 129.3, 129.42),
    ("경주", 35.81, 35.88, 129.18, 129.26), ("구미", 36.09, 36.16, 128.3, 128.4),
    ("안동", 36.53, 36.59, 128.68, 128.76), ("김천", 36.1, 36.16, 128.08, 128.15),
    ("영주", 36.79, 36.84, 128.58, 128.64), ("상주", 36.38, 36.44, 128.12, 128.18),
    ("경산", 35.78, 35.85, 128.71, 128.78), ("영천", 35.94, 36.0, 128.9, 128.97),
    ("김해", 35.2, 35.28, 128.83, 128.93), ("진주", 35.15, 35.22, 128.06, 128.14),
    ("양산", 35.3, 35.36, 129.0, 129.08), ("거제", 34.84, 34.91, 128.58, 128.65),
    ("통영", 34.81, 34.88, 128.38, 128.46), ("사천", 35.05, 35.11, 128.04, 128.1),
    ("밀양", 35.46, 35.52, 128.71, 128.78), ("거창", 35.65, 35.7, 127.88, 127.93),
    ("함안", 35.24, 35.3, 128.38, 128.44), ("부산외곽", 35.1, 35.25, 128.88, 129.22),
    # 빠져 있던 군 단위 (단일 셀, 6km 반경)
    ("가평", 37.79, 37.85, 127.45, 127.55), ("양평", 37.46, 37.54, 127.42, 127.56),
    ("연천", 38.06, 38.12, 126.98, 127.08), ("태백", 37.12, 37.18, 128.96, 129.04),
    ("영월", 37.16, 37.22, 128.42, 128.5), ("인제", 38.04, 38.1, 128.16, 128.24),
    ("양양", 38.06, 38.1, 128.58, 128.66), ("금산", 36.08, 36.13, 127.46, 127.52),
    ("청양", 36.42, 36.48, 126.76, 126.83), ("부여", 36.24, 36.3, 126.85, 126.94),
    ("서천", 36.06, 36.1, 126.64, 126.72), ("화순", 34.94, 35.0, 126.92, 127.0),
    ("장성", 35.28, 35.33, 126.74, 126.82), ("구례", 35.16, 35.22, 127.4, 127.48),
    ("칠곡", 35.95, 36.02, 128.38, 128.48), ("의성", 36.32, 36.37, 128.66, 128.74),
    ("청송", 36.4, 36.45, 129.02, 129.1), ("울진", 36.96, 37.02, 129.36, 129.42),
    ("봉화", 36.86, 36.92, 128.7, 128.78), ("창녕", 35.5, 35.56, 128.46, 128.54),
    ("고성군", 34.94, 35.0, 128.28, 128.36), ("남해", 34.78, 34.84, 127.86, 127.94),
    ("하동", 35.04, 35.1, 127.7, 127.78), ("산청", 35.38, 35.44, 127.84, 127.92),
    ("함양", 35.5, 35.56, 127.66, 127.74), ("합천", 35.54, 35.6, 128.12, 128.22),
]


def build_queue(stage):
    cells = []
    for name, a, b, c, d in BOXES:
        if stage in ('core', 'all'):
            step = 2.5 if name in DENSE_AREAS else 3.0
            r_m = int(max(step * 1.25, 3.2) * 1000)
            kws = CORE_KWS
            dlat, dlng = step / 111.0, step / 88.0
            lat = a + dlat / 2
            while lat < b:
                lng = c + dlng / 2
                while lng < d:
                    for kw in kws:
                        cells.append({'stage': 'core', 'area': name, 'kw': kw,
                                      'x': round(lng, 4), 'y': round(lat, 4), 'r': r_m})
                    lng += dlng
                lat += dlat
        if stage in ('extra', 'all') and name in DENSE_AREAS:
            step = 2.5
            r_m = 3200
            dlat, dlng = step / 111.0, step / 88.0
            lat = a + dlat / 2
            while lat < b:
                lng = c + dlng / 2
                while lng < d:
                    for kw in DENSE_KWS:
                        cells.append({'stage': 'extra', 'area': name, 'kw': kw,
                                      'x': round(lng, 4), 'y': round(lat, 4), 'r': r_m})
                    lng += dlng
                lat += dlat
    return cells


def key_of(c):
    return '%s|%s|%s|%s|%s' % (c['stage'], c['area'], c['kw'], c['x'], c['y'])


def fetch(kw, x, y, radius):
    p = urllib.parse.urlencode({'query': kw, 'x': x, 'y': y, 'radius': radius,
                                'sort': 'distance', 'size': 15, 'page': 1})
    req = urllib.request.Request('https://dapi.kakao.com/v2/local/search/keyword.json?' + p, headers=H)
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.load(r)
    docs = list(j.get('documents') or [])
    meta = j.get('meta') or {}
    total = int(meta.get('total_count') or 0)
    if total > 15 and not meta.get('is_end'):
        for page in (2, 3):
            p = urllib.parse.urlencode({'query': kw, 'x': x, 'y': y, 'radius': radius,
                                        'sort': 'distance', 'size': 15, 'page': page})
            req = urllib.request.Request('https://dapi.kakao.com/v2/local/search/keyword.json?' + p, headers=H)
            with urllib.request.urlopen(req, timeout=20) as r:
                jj = json.load(r)
            docs.extend(jj.get('documents') or [])
            if jj.get('meta', {}).get('is_end'):
                break
    return docs


def slim(d):
    return {
        'id': str(d.get('id')), 'place_name': d.get('place_name') or '',
        'category_name': d.get('category_name') or '', 'phone': d.get('phone') or '',
        'address_name': d.get('address_name') or '', 'road_address_name': d.get('road_address_name') or '',
        'place_url': d.get('place_url') or '', 'x': d.get('x'), 'y': d.get('y'),
    }


def main():
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 240.0
    stage = sys.argv[2] if len(sys.argv) > 2 else 'all'
    workers = int(os.environ.get('WORKERS', '4'))
    gap = float(os.environ.get('GAP', '0.05'))

    q_all = build_queue(stage if stage != 'all' else 'all')
    if os.path.exists(QUEUE_F):
        with open(QUEUE_F, encoding='utf-8') as f:
            old = json.load(f)
        have = set(key_of(c) for c in old)
        q_all = old + [c for c in q_all if key_of(c) not in have]
    with open(QUEUE_F, 'w', encoding='utf-8') as f:
        json.dump(q_all, f)

    done = set()
    if os.path.exists(DONE_F):
        with open(DONE_F, encoding='utf-8') as f:
            done = set(json.load(f))
    if not os.path.exists(PLACES_F):
        with open(PLACES_F, 'w', encoding='utf-8') as f:
            json.dump({}, f)
    with open(PLACES_F, encoding='utf-8') as f:
        places = json.load(f)
    print('queue %d, done %d, places %d' % (len(q_all), len(done), len(places)), flush=True)

    todo = [c for c in q_all if (c['stage'] == stage or stage == 'all') and key_of(c) not in done]
    print('todo %d' % len(todo), flush=True)
    q = queue.Queue()
    for c in todo:
        q.put(c)
    lock = threading.Lock()
    stats = {'req': 0, 'docs': 0, 'new': 0, 'err': 0, 'cells': 0}
    started = time.time()
    last_save = [time.time()]

    def save():
        tmp = PLACES_F + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(places, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, PLACES_F)
        tmp = DONE_F + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(sorted(done), f)
        os.replace(tmp, DONE_F)

    def run():
        while True:
            try:
                c = q.get_nowait()
            except queue.Empty:
                return
            if time.time() - started > budget:
                return
            ok = False
            for attempt in range(3):
                try:
                    docs = fetch(c['kw'], c['x'], c['y'], c['r'])
                    with lock:
                        stats['req'] += 1
                        stats['docs'] += len(docs)
                        for d in docs:
                            if not d.get('id') or not d.get('y') or not d.get('x'):
                                continue
                            sid = str(d['id'])
                            if sid not in places:
                                places[sid] = slim(d)
                                stats['new'] += 1
                        done.add(key_of(c))
                        stats['cells'] += 1
                        if time.time() - last_save[0] > 20:
                            save()
                            last_save[0] = time.time()
                    ok = True
                    break
                except Exception as e:
                    with lock:
                        stats['err'] += 1
                    code = getattr(e, 'code', None)
                    if code == 429:
                        time.sleep(10)
                    time.sleep(0.5 + attempt * 0.8)
            if ok and gap:
                time.sleep(gap)

    threads = [threading.Thread(target=run, daemon=True) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    save()
    print('done=%d req=%d docs=%d new=%d places=%d err=%d elapsed=%.0fs'
          % (len(done), stats['req'], stats['docs'], stats['new'], len(places),
             stats['err'], time.time() - started), flush=True)


if __name__ == '__main__':
    main()
