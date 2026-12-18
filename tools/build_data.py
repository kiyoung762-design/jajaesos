#!/usr/bin/env python3
"""자재SOS 전국 데이터 타일 굽기 — 수집한 카카오 로컬 결과를 앱이 읽는 JSON 타일로 만든다.

입력: tools/tmp/nation_places.json (collect_nation.py 원자료, id→문서)
      tools/tmp/nation_hours.json  (선택: id→[월~일 영업시간 7칸], enrich_hours.py 결과)
출력: data/t/<i>_<j>.json (0.05도 격자 타일)
      data/tiles.json, data/summary.json
사용: python3 build_data.py
"""
import json, math, os, re, sys, collections

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
TMP = os.path.join(BASE, 'tmp')
DATA = os.path.join(ROOT, 'data')
GRID = 0.05

sys.path.insert(0, BASE)
import jfilter as F  # noqa


def province(addr):
    a = (addr or '').strip()
    if a.startswith('전남광주통합특별시') or a.startswith('광주'):
        return '광주'
    for p in ['서울', '부산', '대구', '인천', '대전', '울산', '세종', '경기', '강원',
              '충북', '충남', '전북', '전남', '경북', '경남', '제주']:
        if a.startswith(p):
            return p
    return '기타'


def main():
    places = json.load(open(os.path.join(TMP, 'nation_places.json'), encoding='utf-8'))
    hours = {}
    hf = os.path.join(TMP, 'nation_hours.json')
    if os.path.exists(hf):
        hours = json.load(open(hf, encoding='utf-8'))

    kept = []
    for pid, p in places.items():
        if not F.is_relevant(p):
            continue
        cat = F.classify(p)
        if cat is None:
            continue
        try:
            lat, lng = float(p['y']), float(p['x'])
        except Exception:
            continue
        kept.append((pid, p, cat, lat, lng))

    # 같은 가게가 이름·좌표(≈100m)로 두 번 들어온 것은 하나만 (전화번호 있는 쪽 우선)
    dedup = {}
    for pid, p, cat, lat, lng in kept:
        k = (re.sub(r'\s+', '', p.get('place_name') or ''), round(lat, 3), round(lng, 3))
        cur = dedup.get(k)
        if cur is None or (not cur[1].get('phone') and p.get('phone')):
            dedup[k] = (pid, p, cat, lat, lng)
    if len(dedup) != len(kept):
        print('중복 정리 %d → %d곳' % (len(kept), len(dedup)))
    rows = list(dedup.values())

    tiles = collections.defaultdict(list)
    stats = {'total': 0, 'phone': 0, 'road': 0, 'hours': 0, 'cat': {}, 'prov': {}}
    for pid, p, cat, lat, lng in rows:
        hr = hours.get(pid)
        rec = [
            p.get('place_name') or '', round(lat, 5), round(lng, 5), cat,
            p.get('category_name') or '', p.get('phone') or '',
            p.get('road_address_name') or '', p.get('address_name') or '',
            p.get('place_url') or '', pid,
            hr if hr and any(hr) else None,
        ]
        i = int(math.floor(lat / GRID)); j = int(math.floor(lng / GRID))
        tiles['%d_%d' % (i, j)].append(rec)
        stats['total'] += 1
        stats['phone'] += 1 if rec[5] else 0
        stats['road'] += 1 if rec[6] else 0
        stats['hours'] += 1 if rec[10] else 0
        stats['cat'][cat] = stats['cat'].get(cat, 0) + 1
        pv = province(rec[7] or rec[6])
        stats['prov'][pv] = stats['prov'].get(pv, 0) + 1

    os.makedirs(os.path.join(DATA, 't'), exist_ok=True)
    for old in os.listdir(os.path.join(DATA, 't')):
        if old.endswith('.json'):
            os.remove(os.path.join(DATA, 't', old))
    for key, recs in tiles.items():
        recs.sort(key=lambda r: (r[3], r[0]))
        with open(os.path.join(DATA, 't', key + '.json'), 'w', encoding='utf-8') as f:
            json.dump(recs, f, ensure_ascii=False, separators=(',', ':'))
    with open(os.path.join(DATA, 'tiles.json'), 'w', encoding='utf-8') as f:
        json.dump({'v': 1, 'grid': GRID, 'keys': sorted(tiles)}, f, separators=(',', ':'))
    stats['prov'] = dict(sorted(stats['prov'].items(), key=lambda kv: -kv[1]))
    with open(os.path.join(DATA, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    print('tiles %d, shops %d' % (len(tiles), stats['total']))
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
