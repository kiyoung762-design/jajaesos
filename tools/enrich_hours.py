#!/usr/bin/env python3
"""자재SOS 영업시간 채우기 — 카카오 장소 패널(panel3)에서 요일별 영업시간을 받아 둔다.

카카오 로컬 키워드 검색은 영업시간을 주지 않아 앱은 '추정'으로만 표시한다.
카카오맵에 사장님이 등록해 둔 영업시간이 있는 곳은 그것을 받아 정확히 표시한다.
결과: tools/tmp/nation_hours.json  {id: [월~일 7칸]}  (칸 형식은 고기없소와 같다)
사용: python3 enrich_hours.py [초예산]
"""
import json, os, re, sys, threading, time, queue, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(BASE, 'tmp')
PLACES = os.path.join(TMP, 'nation_places.json')
OUT = os.path.join(TMP, 'nation_hours.json')

sys.path.insert(0, BASE)
import jfilter as F  # noqa

H = {'User-Agent': ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                    '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'),
     'Referer': 'https://place.map.kakao.com/'}
DAY_IDX = {'월': 0, '화': 1, '수': 2, '목': 3, '금': 4, '토': 5, '일': 6}


def clean_time(s):
    m = re.search(r'(\d{1,2}:\d{2})', s or '')
    return m.group(1) if m else ''


def parse_hours(j):
    oh = j.get('open_hours') or {}
    hr = [''] * 7
    periods = ((oh.get('week_from_today') or {}).get('week_periods') or [])
    for per in periods:
        for d in per.get('days') or []:
            desc = d.get('day_of_the_week_desc') or ''
            idx = DAY_IDX.get(desc[:1])
            if idx is None:
                continue
            on = d.get('on_days') or {}
            se = on.get('start_end_time_desc') or ''
            if d.get('off_days_desc') or not se:
                if d.get('off_days_desc'):
                    hr[idx] = 'off'
                continue
            parts = [x.strip() for x in se.split('~')]
            if len(parts) != 2:
                continue
            o, c = clean_time(parts[0]), clean_time(parts[1])
            if not (o and c):
                continue
            brk = ''
            bt = on.get('break_times_desc') or []
            if bt:
                m = re.search(r'(\d{1,2}:\d{2})\s*~\s*(\d{1,2}:\d{2})', bt[0])
                if m:
                    brk = '%s-%s' % (m.group(1), m.group(2))
            lo = ''
            lt = on.get('last_order_times_desc') or []
            if lt:
                lo = clean_time(lt[0])
            cell = '%s-%s' % (o, c)
            if brk or lo:
                cell += '|%s|%s' % (brk, lo)
            if hr[idx] and hr[idx] != 'off':
                hr[idx] += ',' + cell
            else:
                hr[idx] = cell
    return hr


def fetch(kid):
    url = 'https://place-api.map.kakao.com/places/panel3/%s' % kid
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def main():
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0
    workers = int(os.environ.get('WORKERS', '8'))
    places = json.load(open(PLACES, encoding='utf-8'))
    done = {}
    if os.path.exists(OUT):
        done = json.load(open(OUT, encoding='utf-8'))
    kept = [i for i, p in places.items() if F.is_relevant(p) and F.classify(p)]
    # 전화번호 있고 수도권인 곳 먼저 (검색에 자주 뜨는 곳)
    order = {'서울': 0, '경기': 1, '인천': 2, '부산': 3, '대구': 4, '광주': 5, '대전': 6}
    def prio(i):
        p = places[i]
        a = (p.get('address_name') or '')
        return (0 if p.get('phone') else 1, order.get(a[:2], 9), i)
    todo = sorted([i for i in kept if i not in done], key=prio)
    print('kept %d, todo %d, done %d' % (len(kept), len(todo), len(done)), flush=True)
    q = queue.Queue()
    for i in todo:
        q.put(i)
    lock = threading.Lock()
    stats = {'req': 0, 'hours': 0, 'err': 0}
    started = time.time()
    last = [time.time()]

    def save():
        tmp = OUT + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(done, f, ensure_ascii=False)
        os.replace(tmp, OUT)

    def run():
        while True:
            try:
                i = q.get_nowait()
            except queue.Empty:
                return
            if time.time() - started > budget:
                return
            try:
                j = fetch(i)
                hr = parse_hours(j)
                with lock:
                    stats['req'] += 1
                    if any(hr):
                        done[i] = hr
                        stats['hours'] += 1
                    else:
                        done[i] = None
                    if time.time() - last[0] > 15:
                        save(); last[0] = time.time()
            except Exception as e:
                with lock:
                    stats['err'] += 1
                time.sleep(0.3)

    threads = [threading.Thread(target=run, daemon=True) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    save()
    n = sum(1 for v in done.values() if v)
    print('req=%d hours_new=%d err=%d total_hours=%d elapsed=%.0fs'
          % (stats['req'], stats['hours'], stats['err'], n, time.time() - started), flush=True)


if __name__ == '__main__':
    main()
