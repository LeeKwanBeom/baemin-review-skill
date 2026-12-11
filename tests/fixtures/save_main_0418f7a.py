import json, sys, re, os
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.numbers import FORMAT_TEXT

DATA, XLSX = sys.argv[1], sys.argv[2]
HEADER = ['매장명','날짜','별점','리뷰번호','닉네임','주문메뉴','리뷰내용']
WIDTHS = [24,14,10,20,16,36,60]

def star(n):
    try: n = int(n)
    except: return '?점'
    return '★'*n + '☆'*(5-n) if 1 <= n <= 5 else '?점'

def norm_date(d):
    """YYYY-MM-DD로 정규화. 예전 형식 'YYYY년 M월 D일'도 받아 자동 마이그레이션한다."""
    s = str(d or '').strip()
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})$', s)
    if m: return s
    m = re.match(r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일', s)
    if m: return f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    return s

def sort_key(s):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})$', str(s or ''))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (0,0,0)

with open(DATA, encoding='utf-8') as f:
    stores = json.load(f)

# ok가 정확히 True인 매장만 동기화 대상이다. 키가 없으면 실패로 본다(기본값 실패).
ok_stores = [s for s in stores if s.get('ok') is True]
skipped   = [s for s in stores if s.get('ok') is not True]
skip_names = {s['storeName'] for s in skipped}

if not ok_stores:
    print(json.dumps({'saved': False, 'reason': '정상 수집된 매장이 없어 저장하지 않음',
                      'skipped': [[s['storeName'], s.get('reason','')] for s in skipped]}, ensure_ascii=False))
    sys.exit(0)

try:
    wb = openpyxl.load_workbook(XLSX); print('[OK] 기존 엑셀 로드', file=sys.stderr)
except FileNotFoundError:
    wb = openpyxl.Workbook()
    if 'Sheet' in wb.sheetnames: del wb['Sheet']
    print('[OK] 새 엑셀 생성', file=sys.stderr)

if '전체' in wb.sheetnames:
    ws = wb['전체']
else:
    ws = wb.create_sheet('전체'); ws.append(HEADER)

rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True) if any(v not in (None,'') for v in r)]
for r in rows:
    r[1] = norm_date(r[1])

collected = {s['storeName']: {str(x['reviewNo']) for x in s.get('reviews', [])} for s in ok_stores}

kept, deleted, untouched = [], 0, 0
for r in rows:
    name, no = str(r[0] or '').strip(), str(r[3] or '').strip()
    if name in skip_names:    # 확인 필요 매장 — 손대지 않는다
        kept.append(r); untouched += 1; continue
    if name in collected and no not in collected[name]:
        deleted += 1          # 이번 수집 범위에서 사라진 행
    else:
        kept.append(r)        # 수집하지 않은 매장의 행은 그대로 보존

existing = {(str(r[0]).strip(), str(r[3]).strip()) for r in kept}
new = []
for s in ok_stores:
    for x in s.get('reviews', []):
        key = (s['storeName'], str(x['reviewNo']))
        if key in existing: continue
        existing.add(key)
        new.append([s['storeName'], norm_date(x.get('date')), star(x.get('stars')), str(x['reviewNo']),
                    x.get('nickname',''), x.get('menu',''), x.get('reviewText','')])

data = kept + new
data.sort(key=lambda r: sort_key(r[1]))

# 기존 데이터 영역을 실제로 삭제한다.
# 셀 값만 None으로 비우던 예전 방식은 빈 행이 남아 max_row가 계속 부풀었다(실측 575행 중 실데이터 1행).
if ws.max_row >= 2:
    ws.delete_rows(2, ws.max_row - 1)

ws.row_dimensions[1].height = 20.0
for i, w in enumerate(WIDTHS, start=1):
    ws.column_dimensions[chr(64+i)].width = w
fill = PatternFill(patternType='solid', fgColor='2F5496')
for c in ws[1]:
    c.font = Font(name='Arial', bold=True, color='FFFFFF')
    c.fill = fill
    c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

align = Alignment(horizontal='center', vertical='center', wrap_text=True)
for i, row in enumerate(data, start=2):
    ws.row_dimensions[i].height = 40.0
    for j, v in enumerate(row, start=1):
        c = ws.cell(row=i, column=j)
        if j == 4:
            c.value = str(v); c.number_format = FORMAT_TEXT   # 리뷰번호는 텍스트 강제
        else:
            c.value = v
        c.alignment = align; c.font = Font(bold=False)

try:
    wb.save(XLSX); saved = XLSX
except Exception as e:
    saved = os.path.expanduser('~/mnt/review/backup/배민_저점수리뷰_backup.xlsx')
    os.makedirs(os.path.dirname(saved), exist_ok=True)
    wb.save(saved)
    print(f'[WARN] 원본 저장 실패 ({e}) → {saved}', file=sys.stderr)

# 저장 검증: 파일을 다시 열어 행수와 (매장명, 리뷰번호) 집합이 kept + new 와 같은지 확인한다.
expect_keys = {(str(r[0]).strip(), str(r[3]).strip()) for r in data}
wb2 = openpyxl.load_workbook(saved); ws2 = wb2['전체']
rows2 = [r for r in ws2.iter_rows(min_row=2, values_only=True) if any(v not in (None,'') for v in r)]
got_keys = {(str(r[0]).strip(), str(r[3]).strip()) for r in rows2}
verified = (len(rows2) == len(data)) and (got_keys == expect_keys)
if not verified:
    print(f'[WARN] 저장 검증 실패 — 파일 {len(rows2)}행 vs 기대 {len(data)}행, 키 차이 {len(got_keys ^ expect_keys)}', file=sys.stderr)

print(json.dumps({'saved': True, 'verified': verified, 'new': len(new), 'deleted': deleted, 'rows': len(data), 'file_rows': len(rows2),
                  'untouched_rows': untouched, 'synced': [s['storeName'] for s in ok_stores],
                  'skipped': [[s['storeName'], s.get('reason','')] for s in skipped],
                  'saved_to': saved, 'new_rows': new}, ensure_ascii=False))
