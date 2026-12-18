#!/usr/bin/env python3
"""자재SOS 업종 필터 — 앱(index.html)의 isRelevantPlace·classifyPlace 와 같은 규칙.

앱의 정규식과 낱말을 그대로 옮겨 두어, 빌드할 때 거른 결과가 앱 화면에서
다시 거르는 결과와 같도록 한다. 앱 쪽 규칙을 고치면 여기도 같이 고친다.
"""
import re

NEVER_CAT_RE = re.compile(r'자동차|충전소|운송|부동산|단체|협회|공단|관리,운영|정보통신|편의점|휴대폰|스포츠|숙박|식당|카페|미용|세탁|은행|병원|약국|학원|노래|건설기계|조경|목공소|청소|전문대행|서비스센터|산업단지')
SERVICE_CAT_RE = re.compile(r'시공업체|종합건설사|인테리어|건축설계|> 공장')
SERVICE_CAT_OK_RE = re.compile(r'총판|도매|유통|자재|철물|백화점|(?:^|[^스])마트|판매|대리점|영업소|용접봉')
SERVICE_NAME_RE = re.compile(r'공사|시공|설치|수리|에이에스|A/?S|CS센터|서비스센터|서비스센타|서비스지정|정비|리모델링|건축사|건축설계|용역|방역|하청|도급|조경|천막|어닝|도배|장판|판금|설계|디자인|공작기계|공작|기계공업|임대')
EQUIP_NAME_RE = re.compile(r'지게차|크레인|호이스트|중기|가설|렌터카|렌트|펌프카|충전소|이사|부동산|청소|방역|철거|해체')
FACTORY_CAT_RE = re.compile(r'제조업|공장')
FACTORY_NAME_RE = re.compile(r'테크|정밀|금형|기어|정공|중공업|공장|제조|생산|화학|케미칼|와이어|앰프|카본|레이저|특수용접|산업|시스템|전자|계전|배전반|발전|변압기|솔루션|이엔지|ENG|엔티|리드|아이티|기계|공업(?!사)|공작')
SHOP_NAME_RE = re.compile(r'상사|상회|백화점|(?:^|[^스])마트|유통|도매|총판|대리점|영업소|판매|철물|공구|자재|재료|볼트|너트|철강|스틸|상가')
RETAIL_NAME_RE = re.compile(r'철물|공구|자재|재료|상사|상회|백화점|(?:^|[^스])마트|유통|도매|총판|대리점|영업소|판매|볼트|너트|철강|스틸|전선|케이블|조명|배관|파이프|공압|유공압|용접봉|연마|압축기|콤프레샤|펌프|공업사|로프|실리콘|페인트|도료|툴|안전|냉동|공조|에어컨|냉매|냉장')
MAT_NAME_RE = re.compile(r'철물|공구|자재|재료|철강|스틸|건재|목재|합판|석고|몰딩|타일|페인트|도료|실리콘|코킹|전선|케이블|조명|LED|배관|파이프|밸브|위생|도기|보일러|냉매|동관|후렉시블|덕트|환기|공조|냉동|단열|보온|방수|시멘트|벽돌|골재|판넬|샷시|철근|안전용품|작업복|용접봉|연마|압축기|콤프레샤|공압|유공압|펌프|전구|소방|화학|전기')
SPECIFIC_CAT_RE = re.compile(r'철물점|조명기기판매|보일러판매|열쇠,도장|페인트,도장|바닥재|내,외장재|셔터|조립식자재|전기자재|공구,공작기계|산업용품|전자제품판매|철강|화학')
VAGUE_NAME_RE = re.compile(r'테크|이엔씨|디자인|개발|건설|건업|티앤씨|글로벌|본사|산업|공업|목형|로링|솔루션|시스템|중기|가설|실업|정밀')

CAT_RULES = [
    (re.compile(r'철물점|열쇠,도장'), 'HARDWARE'),
    (re.compile(r'페인트,도장'), 'PAINT'),
    (re.compile(r'보일러판매'), 'HVAC_PIPE'),
    (re.compile(r'냉난방기시공|냉난방기제조|공조|냉동'), 'AC'),
    (re.compile(r'조명기기판매|조명기기제조'), 'ELECTRIC'),
    (re.compile(r'바닥재|내,외장재|셔터|조립식자재'), 'BUILDING'),
    (re.compile(r'펌프,압축기'), 'TOOL_BOLT'),
    (re.compile(r'전기자재|전기,전자|발전,변압기|배전반|전지,배터리'), 'ELECTRIC'),
    (re.compile(r'철물|철강'), 'HARDWARE'),
]
NAME_RULES = [
    (re.compile(r'에어컨|냉동|냉매|공조|환기|덕트|실외기|히트펌프|냉장|동관'), 'AC'),
    (re.compile(r'배관|설비|보온|단열|보일러|위생|도기|수전|밸브|파이프|급수|배수|난방|온수'), 'HVAC_PIPE'),
    (re.compile(r'페인트|도료|실리콘|방수|코킹|퍼티|락카|에폭시|시너|도장'), 'PAINT'),
    (re.compile(r'볼트|너트|앵커|공구|전동|용접|절단|드릴|그라인더|타카|체인|와이어|연마|공압|압축기'), 'TOOL_BOLT'),
    (re.compile(r'전기|전선|조명|차단기|분전|케이블|LED|변압|스위치|콘센트|배전|전구'), 'ELECTRIC'),
    (re.compile(r'건재|건설자재|건축자재|목재|석고|합판|시멘트|벽돌|타일|철근|판넬|골재|몰딩'), 'BUILDING'),
    (re.compile(r'철물|만물|철강|금속|공구상|상사|스틸'), 'HARDWARE'),
]


def is_relevant(place):
    nm = place.get('place_name') or ''
    cat = place.get('category_name') or ''
    if EQUIP_NAME_RE.search(nm):
        return False
    if NEVER_CAT_RE.search(cat):
        return False
    if SERVICE_CAT_RE.search(cat) and not SERVICE_CAT_OK_RE.search(nm):
        return False
    if SERVICE_NAME_RE.search(nm) and not SHOP_NAME_RE.search(nm):
        return False
    if FACTORY_CAT_RE.search(cat):
        if FACTORY_NAME_RE.search(nm) or not RETAIL_NAME_RE.search(nm):
            return False
        return True
    if not MAT_NAME_RE.search(nm) and not SHOP_NAME_RE.search(nm):
        if VAGUE_NAME_RE.search(nm) or not SPECIFIC_CAT_RE.search(cat):
            return False
    return True


def classify(place):
    nm = place.get('place_name') or ''
    cat = place.get('category_name') or ''
    for rx, name in CAT_RULES:
        if rx.search(cat):
            return name
    for rx, name in NAME_RULES:
        if rx.search(nm):
            return name
    for rx, name in NAME_RULES:
        if rx.search(cat):
            return name
    return None
