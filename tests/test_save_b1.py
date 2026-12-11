# -*- coding: utf-8 -*-
"""B1 — 배민 저장 스크립트(SKILL.md Step 5-2) 시험 (2026-12-11 리뷰 수집 개선 회차 · 계산)

실행(저장소 맨 위에서): python -X utf8 -m unittest tests.test_save_b1 -v
SKILL.md 의 Step 5-2 `<< 'ENDPY'` 칸을 글자 그대로 꺼내 임시 폴더의 엑셀에 돌린다(실제 엑셀·backup 쓰기 0).
옛 스크립트는 tests/fixtures/save_main_0418f7a.py(main 0418f7a 의 같은 칸) — 완료 기준 4 의 나란히 비교용.
저장 실패 갈래(689행 `~/mnt/…` 글자 경로 — 이월 14)는 밟지 않는다.
완료 기준(D:\\review\\리뷰수집_개선기록.md 탐색 기준선 4절): 1 · 2 · 3 · 4 · 5 · 6 · 7 (K1 과 같은 표, 열 7개 · 별점 -1).
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
OLD = (ROOT / 'tests' / 'fixtures' / 'save_main_0418f7a.py').read_text(encoding='utf-8')
HEADER = ['매장명', '날짜', '별점', '리뷰번호', '닉네임', '주문메뉴', '리뷰내용']
A, B, C = '김치찜의 정석', '참 제육', '퍽퍽살이 싫어 내가 만든 곱도리'
OBS = '리뷰수집_관찰.jsonl'


def new_script():
    md = (ROOT / 'SKILL.md').read_text(encoding='utf-8').replace('\r\n', '\n')
    sec = md.split('### 5-2. 저장 스크립트', 1)[1].split('\n## ', 1)[0]
    m = re.findall(r"python3 - [^\n]*<< 'ENDPY'\n(.*?)\nENDPY\n", sec, re.S)
    assert len(m) == 1, f'저장 칸 {len(m)}개'
    return m[0] + '\n'


NEW = new_script()


def star(n):
    return '★' * n + '☆' * (5 - n)


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def make_xlsx(path, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = '전체'
    ws.append(HEADER)
    for r in rows:
        ws.append(r)
    wb.save(path)


def sheet(path):
    ws = openpyxl.load_workbook(path)['전체']
    return [list(r) for r in ws.iter_rows(values_only=True)]


def rv(no, stars, text, date='2026-12-01', nick='닉', menu='메뉴'):
    return {'reviewNo': no, 'stars': stars, 'date': date, 'nickname': nick, 'menu': menu, 'reviewText': text}


def store(name, ok, reviews, reason=''):
    return {'storeName': name, 'ok': ok, 'reason': reason, 'warn': '', 'expectedTotal': 100, 'collected': 99,
            'blocked': 1, 'parseFail': 0, 'reviews': reviews}


BASE_ROWS = [
    [A, '2026-12-01', star(3), '101', '닉', '메뉴', '맛없음'],              # 같음
    [A, '2026-12-01', star(2), '102', '닉', '메뉴', '짜요'],                # 별점 2 → 1
    [A, '2026-12-01', star(1), '103', '닉', '메뉴', '원래 글'],             # 본문 고침
    [A, '2026-12-01', '?점', '104', '닉', '메뉴', '[별점확인필요] 글'],      # 옛 ?점 → 이번 읽힘: 둘 다
    [A, '2026-12-01', star(3), '105', '닉', '메뉴', '그대로'],              # 이번 별점 -1: 둘 다 그대로
    [A, '2026-12-01', star(2), '106', '닉', '메뉴', '삭제될 것'],           # 이번 수집에 없음 → 삭제
    [A, '2026-12-01', star(2), '107', '닉', '메뉴', '줄\n바꿈'],            # 이번 \r\n — 같음
    [A, '2026-12-01', star(2), '108', '닉', '메뉴', '빈 본문 앞'],          # 이번 본문 빔 — 그대로
    [B, '2026-12-01', star(1), '109', '닉', '메뉴', 'B 행'],                # B ok:false — 그대로
    ['다른 매장', '2026-12-01', star(2), '110', '닉', '메뉴', '밖'],        # JSON 에 없는 매장 — 그대로
]
BASE_JSON = [
    store(A, True, [rv('101', 3, '맛없음'), rv('102', 1, '짜요'), rv('103', 1, '고친 글 — 손님이 덧붙임'),
                    rv('104', 2, '글'), rv('105', -1, '[별점확인필요] 그대로2'), rv('107', 2, '줄\r\n바꿈'),
                    rv('108', 2, ''), rv('111', 2, '신규 글')]),
    store(B, False, [rv('109', 3, 'B 바뀐 글')], reason='누락 의심'),
    store(C, True, []),
]


class Run:
    def __init__(self, tc, script, rows, data, extra=None, t0=None, obs_dir_block=False):
        self.d = Path(tempfile.mkdtemp(prefix='b1_'))
        tc.addCleanup(lambda: shutil.rmtree(self.d, ignore_errors=True))
        self.work = self.d / 'skillwork'
        self.work.mkdir()
        self.xdir = self.d / 'review'
        self.xdir.mkdir()
        self.xlsx = self.xdir / '배민_저점수리뷰.xlsx'
        self.json = self.work / 'baemin.json'
        make_xlsx(self.xlsx, rows)
        self.json.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        if t0 is not None:
            (self.work / 'baemin.t0').write_text(str(t0), encoding='utf-8')
        if obs_dir_block:
            (self.xdir / OBS).mkdir()
        args = [sys.executable, '-X', 'utf8', '-', str(self.json), str(self.xlsx)]
        if extra is not None:
            args.append(extra)
        p = subprocess.run(args, input=script.encode('utf-8'), capture_output=True)
        self.rc, self.out, self.err = p.returncode, p.stdout.decode('utf-8'), p.stderr.decode('utf-8')
        lines = [x for x in self.out.splitlines() if x.strip()]
        self.res = json.loads(lines[-1]) if lines else None
        self.stdout_lines = lines

    def obs(self):
        p = self.xdir / OBS
        if not p.is_file():
            return []
        return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]

    def rows(self):
        return {(r[0], r[3]): r for r in sheet(self.xlsx)[1:]}


class B1(unittest.TestCase):
    def setUp(self):
        self.r = Run(self, NEW, BASE_ROWS, BASE_JSON, extra='{"window":1,"bgslow":1,"switch":1,"login":0,"recall":0}')
        self.assertEqual(self.r.rc, 0, self.r.err)
        self.rows = self.r.rows()

    def test_01_star_updated_and_format(self):
        self.assertEqual(self.rows[(A, '102')][2], star(1))
        self.assertRegex(self.rows[(A, '102')][2], r'^[★☆]{5}$')
        self.assertEqual(self.r.res['star_updated'], 2)

    def test_02_text_updated_in_7th_column(self):
        self.assertEqual(self.rows[(A, '103')][6], '고친 글 — 손님이 덧붙임')
        self.assertEqual(self.rows[(A, '103')][5], '메뉴')   # 주문메뉴 칸은 안 덮임
        self.assertEqual(self.rows[(A, '103')][4], '닉')
        self.assertEqual(self.r.res['text_updated'], 2)

    def test_03_old_unreadable_star_now_readable_updates_both(self):
        self.assertEqual(self.rows[(A, '104')][2], star(2))
        self.assertEqual(self.rows[(A, '104')][6], '글')

    def test_04_new_unreadable_star_keeps_both(self):
        self.assertEqual(self.rows[(A, '105')][2], star(3))
        self.assertEqual(self.rows[(A, '105')][6], '그대로')

    def test_05_crlf_and_empty_text_no_update(self):
        self.assertEqual(self.rows[(A, '107')][6], '줄\n바꿈')
        self.assertEqual(self.rows[(A, '108')][6], '빈 본문 앞')
        self.assertEqual({u['key'] for u in self.r.res['updated_rows']}, {'102', '103', '104'})

    def test_06_updated_rows_report_old_full_text(self):
        u = {x['key']: x for x in self.r.res['updated_rows']}
        self.assertEqual(u['102']['star'], [star(2), star(1)])
        self.assertIsNone(u['102']['text'])
        self.assertEqual(u['103']['text'], ['원래 글', '고친 글 — 손님이 덧붙임'])
        self.assertEqual(u['104']['star'], ['?점', star(2)])
        self.assertEqual(u['104']['text'], ['[별점확인필요] 글', '글'])

    def test_07_skipped_and_unknown_store_untouched(self):
        self.assertEqual(self.rows[(B, '109')], [B, '2026-12-01', star(1), '109', '닉', '메뉴', 'B 행'])
        self.assertEqual(self.rows[('다른 매장', '110')], ['다른 매장', '2026-12-01', star(2), '110', '닉', '메뉴', '밖'])
        self.assertEqual(self.r.res['untouched_rows'], 1)

    def test_08_delete_new_and_deleted_rows(self):
        self.assertNotIn((A, '106'), self.rows)
        self.assertIn((A, '111'), self.rows)
        self.assertEqual((self.r.res['deleted'], self.r.res['new'], self.r.res['rows']), (1, 1, 10))
        self.assertEqual(self.r.res['deleted_rows'], [[A, '106', '2026-12-01', star(2)]])

    def test_09_verified(self):
        self.assertTrue(self.r.res['verified'])

    def test_10_observation_line(self):
        o = self.r.obs()
        self.assertEqual(len(o), 1)
        o = o[0]
        self.assertEqual((o['v'], o['platform'], o['rehearsal']), (1, 'baemin', False))
        self.assertEqual(o['save'], {'saved': True, 'new': 1, 'deleted': 1, 'star_updated': 2, 'text_updated': 2,
                                     'rows': 10, 'verified': True})
        self.assertEqual(o['stores'][0], {'name': A, 'ok': True, 'reason': '', 'total': 100, 'collected': 99,
                                          'blocked': 1, 'low': 8, 'warn': ''})
        self.assertEqual(o['extra'], {'window': 1, 'bgslow': 1, 'switch': 1, 'login': 0, 'recall': 0})
        self.assertIsNone(o['sec_total'])

    def test_11_stdout_is_one_json_line(self):
        self.assertEqual(len(self.r.stdout_lines), 1, self.r.out)


class B1Compare(unittest.TestCase):
    def test_12_no_update_input_sheet_identical_to_old(self):
        rows = [r for r in BASE_ROWS if r[3] != '104']
        data = [store(A, True, [rv('101', 3, '맛없음'), rv('102', 2, '짜요'), rv('103', 1, '원래 글'),
                                rv('105', -1, '[별점확인필요] x'), rv('107', 2, '줄\r\n바꿈'), rv('108', 2, ''),
                                rv('111', 2, '신규 글'), rv('112', -1, '[별점확인필요] 신규')]),
                store(B, False, [rv('109', 3, 'B')], reason='x'), store(C, True, [])]
        new, old = Run(self, NEW, rows, data), Run(self, OLD, rows, data)
        self.assertEqual((new.rc, old.rc), (0, 0), new.err + old.err)
        self.assertEqual(new.res['star_updated'] + new.res['text_updated'], 0)
        self.assertEqual(sheet(new.xlsx), sheet(old.xlsx))
        for k in ('new', 'deleted', 'rows', 'untouched_rows', 'verified', 'new_rows', 'file_rows'):
            self.assertEqual(new.res[k], old.res[k], k)

    def test_13_with_updates_only_star_text_cells_differ(self):
        new, old = Run(self, NEW, BASE_ROWS, BASE_JSON), Run(self, OLD, BASE_ROWS, BASE_JSON)
        sn, so = sheet(new.xlsx), sheet(old.xlsx)
        self.assertEqual(len(sn), len(so))
        diffs = {(i, j) for i, (a, b) in enumerate(zip(sn, so)) for j in range(7) if a[j] != b[j]}
        self.assertTrue(diffs)
        self.assertTrue(all(j in (2, 6) for _, j in diffs), diffs)   # 별점(3번째) · 본문(7번째) 칸만
        self.assertEqual({sn[i][3] for i, _ in diffs}, {'102', '103', '104'})
        for k in ('new', 'deleted', 'rows', 'untouched_rows', 'new_rows'):
            self.assertEqual(new.res[k], old.res[k], k)


class B1Observe(unittest.TestCase):
    def test_14_no_ok_store_branch_writes_line_and_keeps_excel(self):
        r = Run(self, NEW, BASE_ROWS, [store(A, False, [], reason='로그인'), store(B, False, [])])
        self.assertEqual((r.rc, r.res['saved']), (0, False))
        self.assertEqual(sheet(r.xlsx)[1:], BASE_ROWS)
        o = r.obs()
        self.assertEqual(len(o), 1)
        self.assertEqual(o[0]['save'], {'saved': False})
        self.assertEqual(len(r.stdout_lines), 1)

    def test_15_observation_failure_keeps_output_and_exit(self):
        good = Run(self, NEW, BASE_ROWS, BASE_JSON)
        bad = Run(self, NEW, BASE_ROWS, BASE_JSON, obs_dir_block=True)
        self.assertEqual(bad.rc, 0)
        self.assertIn('[WARN] 관찰 기록 실패', bad.err)
        strip = lambda res: {k: v for k, v in res.items() if k != 'saved_to'}
        self.assertEqual(strip(bad.res), strip(good.res))
        self.assertEqual(sheet(bad.xlsx), sheet(good.xlsx))
        bad0 = Run(self, NEW, BASE_ROWS, [store(A, False, [])], obs_dir_block=True)
        self.assertEqual((bad0.rc, bad0.res['saved']), (0, False))
        self.assertIn('[WARN] 관찰 기록 실패', bad0.err)

    def test_16_t0_fresh_stale_and_extra_broken(self):
        fresh = Run(self, NEW, BASE_ROWS, BASE_JSON, t0=int(time.time()) - 100, extra='{깨진')
        o = fresh.obs()[0]
        self.assertTrue(95 <= o['sec_total'] <= 160, o['sec_total'])
        self.assertIsNone(o['extra'])
        self.assertFalse((fresh.work / 'baemin.t0').exists())
        stale = Run(self, NEW, BASE_ROWS, BASE_JSON, t0=int(time.time()) - 4 * 3600)
        self.assertIsNone(stale.obs()[0]['sec_total'])
        self.assertFalse((stale.work / 'baemin.t0').exists())

    def test_17_observation_appends_and_second_run_no_phantom_update(self):
        r = Run(self, NEW, BASE_ROWS, BASE_JSON)
        p = subprocess.run([sys.executable, '-X', 'utf8', '-', str(r.json), str(r.xlsx)], input=NEW.encode('utf-8'),
                           capture_output=True)
        self.assertEqual(p.returncode, 0)
        o = r.obs()
        self.assertEqual(len(o), 2)
        self.assertEqual(o[1]['save']['star_updated'] + o[1]['save']['text_updated'], 0)


class B1Verify(unittest.TestCase):
    def test_18_mutation_star_cell_write_breaks_verified(self):
        mut = NEW.replace('            c.value = v\n', '            c.value = (\'★★★★★\' if j == 3 else v)\n', 1)
        self.assertNotEqual(mut, NEW)
        r = Run(self, mut, BASE_ROWS, BASE_JSON)
        self.assertFalse(r.res['verified'])
        self.assertIn('갱신 칸 다름', r.err)
        mut_old = OLD.replace('            c.value = v\n', '            c.value = (\'★★★★★\' if j == 3 else v)\n', 1)
        self.assertTrue(Run(self, mut_old, BASE_ROWS, BASE_JSON).res['verified'])

    def test_19_script_compiles_and_single_block(self):
        compile(NEW, 'save', 'exec')
        md = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        self.assertEqual(md.count("<< 'ENDPY'"), 1)


PH = '(텍스트 없음)'


class B1Placeholder(unittest.TestCase):
    """④ 검증 막음 1(2026-12-11 · 수정 1) — 수집 JS 가 본문 없을 때 넣는 '(텍스트 없음)' · '[배달리뷰] <칩>' 은
    기존 본문을 덮지 않는다(완료 기준 2 '빈 본문이면 그대로'). 별점 갱신은 그대로 한다."""
    ROWS = [
        [A, '2026-12-01', star(2), '201', '닉', '메뉴', '밥이 덜 익었어요'],     # (텍스트 없음) · 별점 같음 → 그대로
        [A, '2026-12-01', star(2), '202', '닉', '메뉴', '배달이 늦었어요'],      # 칩 · 별점 같음 → 그대로
        [A, '2026-12-01', star(2), '203', '닉', '메뉴', '고기가 질겨요'],        # 칩 · 별점 2 → 1 → 별점만
        [A, '2026-12-01', star(3), '204', '닉', '메뉴', '[배달리뷰] 아쉬워요'],  # 옛 칸 칩 · 이번 다른 칩 → 그대로
        [A, '2026-12-01', star(3), '205', '닉', '메뉴', PH],                    # 옛 칸 자리표시 · 이번 글 생김 → 본문 갱신
    ]
    DATA = [store(A, True, [rv('201', 2, PH), rv('202', 2, '[배달리뷰] 아쉬워요'),
                            rv('203', 1, '[배달리뷰] 아쉬워요, 배달이 늦어요'), rv('204', 3, '[배달리뷰] 좋아요'),
                            rv('205', 3, '새로 쓴 글')])]

    def test_20_collector_emits_these_placeholders(self):
        md = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn("let review = '(텍스트 없음)';", md)          # Step 3 수집 JS 의 기본값
        self.assertIn("review = `[배달리뷰] ${chip}`;", md)          # 본문 없는 카드의 칩 — 시험 입력과 같은 꼴

    def test_21_placeholder_keeps_old_text(self):
        r = Run(self, NEW, self.ROWS, self.DATA)
        self.assertEqual(r.rc, 0, r.err)
        rows = r.rows()
        self.assertEqual(rows[(A, '201')][6], '밥이 덜 익었어요')
        self.assertEqual(rows[(A, '202')][6], '배달이 늦었어요')
        self.assertEqual(rows[(A, '203')][6], '고기가 질겨요')
        self.assertEqual(rows[(A, '203')][2], star(1))
        self.assertEqual(rows[(A, '204')][6], '[배달리뷰] 아쉬워요')
        self.assertEqual(rows[(A, '205')][6], '새로 쓴 글')
        self.assertEqual((r.res['star_updated'], r.res['text_updated']), (1, 1))   # 203 별점 · 205 본문
        u = {x['key']: x for x in r.res['updated_rows']}
        self.assertEqual(set(u), {'203', '205'})
        self.assertIsNone(u['203']['text'])
        self.assertEqual(u['205']['text'], [PH, '새로 쓴 글'])
        self.assertTrue(r.res['verified'])

    def test_22_placeholder_text_column_same_as_old(self):
        rows, data = self.ROWS[:4], [store(A, True, self.DATA[0]['reviews'][:4])]
        new, old = Run(self, NEW, rows, data), Run(self, OLD, rows, data)
        self.assertEqual((new.rc, old.rc), (0, 0), new.err + old.err)
        self.assertEqual(new.res['text_updated'], 0)
        sn, so = sheet(new.xlsx), sheet(old.xlsx)
        self.assertEqual([x[6] for x in sn], [x[6] for x in so])   # 본문 칸 = 옛 스크립트
        diffs = {(i, j) for i, (a, b) in enumerate(zip(sn, so)) for j in range(7) if a[j] != b[j]}
        self.assertEqual({(sn[i][3], j) for i, j in diffs}, {('203', 2)})   # 다른 칸은 203 별점 하나


if __name__ == '__main__':
    unittest.main()
