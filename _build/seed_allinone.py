#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""부곡 SK 테니스 올인원 플랫폼 — 초기 데이터 SQL 생성기

원천
  downloads/부곡SK테니스클럽--회비(260101)(By CSW).xls
    · 월회비납부현황(출력용)  → tennis_dues (2026년 1~12월)
    · 일기장(2026년 행)        → tennis_ledger (이월금 + 실제 입출금)
    · 총괄분석(2026년)         → 대조 보정 5건(일기장에 개별 내역 없음), 연말 결산 기준
    · 회원현황                → tennis_players 보강(근무지·직책)
  downloads/부곡SK테니스클럽--2026년정기총회(V26121001).PDF
    · 5~6쪽 회칙 전문 → tennis_docs

산출: work/supabase/migrations/2026-12-14_tennis-allinone-seed.sql
"""
import datetime
import json
from pathlib import Path

import pymupdf
import xlrd

ROOT = Path(__file__).resolve().parents[3]
XLS = ROOT / 'downloads/부곡SK테니스클럽--회비(260101)(By CSW).xls'
PDF = ROOT / 'downloads/부곡SK테니스클럽--2026년정기총회(V26121001).PDF'
OUT = ROOT / 'work/supabase/migrations/2026-12-14_tennis-allinone-seed.sql'
YEAR = 2026
# tennis_players 에 있는 정회원 26명 (배우자·비회원 줄은 빼고 적재)
ROSTER26 = {
    '금창렬', '김덕욱', '김민성', '김용범', '김지태', '김태호', '박성준', '박종익', '박찬민',
    '설명하', '오인섭', '왕승미', '윤세민', '윤영미', '이상열', '이성완', '이영민', '이윤정',
    '이인', '장지웅', '조상우', '최대림', '최실호', '추상원', '황순영', '황정호'}

ACCOUNT = {
    'S2601': '월회비', 'S2602': '찬조금', 'S2603': '기타수입', 'S2604': '기타수입',
    'T2601': '수선충당금', 'T2602': '행사준비', 'T2603': '회식비', 'T2604': '관리비',
    'T2605': '대회참가비', 'T2606': '경조사비', 'T2607': '코트소모품',
    'T2608': '시설유지보수', 'T2609': '기타지출',
}

# 회원 상태(2026): 유보 9명 · 코치 1명 · 활동 16명  (정기총회 회원현황 기준)
RESERVE = {
    '오인섭': '개인사정', '박찬민': '부상(2025.07~)', '설명하': '개인사정',
    '왕승미': '휴회(2026.08~)', '윤세민': '어머니 간병', '이성완': '개인사정',
    '이영민': '개인사정', '장지웅': '육아', '황순영': '개인사정',
}
COACH = {'이인': '전담코치 — 특별적립으로 별도 관리'}
FEE_30 = {'이윤정', '왕승미', '황순영'}   # 부부 여성 회원
# 엑셀 '전년 과미납액' (음수 = 과납)
CARRY = {'금창렬': -200000, '김민성': -1810000, '박성준': -120000, '설명하': 40000}

# 일기장 → 총괄분석 대조 보정 (일기장에 개별 내역이 빠져 있는 금액)
RECONCILE = [
    ('in', '찬조금', 1037500, '일기장에 개별 내역 없이 총괄분석표에만 있는 금액'),
    ('in', '기타수입', 200000, '일기장에 개별 내역 없이 총괄분석표에만 있는 금액'),
    ('out', '행사준비', 357500, '일기장에 개별 내역 없이 총괄분석표에만 있는 금액'),
    ('out', '회식비', 905100, '일기장에 개별 내역 없이 총괄분석표에만 있는 금액'),
    ('out', '코트소모품', 28500, '일기장에 개별 내역 없이 총괄분석표에만 있는 금액'),
]


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def ser2date(v):
    return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))).isoformat()


def load_dues(book):
    s = book.sheet_by_name('월회비납부현황(출력용)')
    out = {}
    for r in range(4, 36):
        no = s.cell_value(r, 194)
        name = str(s.cell_value(r, 195)).strip()
        if not name or not isinstance(no, (int, float)):
            continue
        name = '이인' if name.replace(' ', '') == '이인' else name
        months = []
        for m in range(12):
            v = s.cell_value(r, 196 + m)
            if isinstance(v, (int, float)):
                months.append((int(round(v)), ''))
            elif isinstance(v, str) and v.strip():
                months.append((0, v.strip()))
            else:
                months.append((0, ''))
        out[name] = months
    return out


def load_ledger(book):
    s = book.sheet_by_name('일기장')
    rows = []
    for r in range(3, s.nrows):
        d = s.cell_value(r, 1)
        if not isinstance(d, (int, float)) or not (46023 <= d <= 60000):
            continue
        desc = str(s.cell_value(r, 2)).strip()
        code = str(s.cell_value(r, 3)).strip()
        inc = s.cell_value(r, 4)
        exp = s.cell_value(r, 5)
        memo = str(s.cell_value(r, 7)).strip()
        inc = float(inc) if isinstance(inc, (int, float)) else 0.0
        exp = float(exp) if isinstance(exp, (int, float)) else 0.0
        if not desc and not inc and not exp:
            continue
        # 박종익 보관 특별적립분(이인 코치) — 클럽 통장이 아닌 별도 보관분이라 장부에서 제외
        if '보관분' in desc and '특별적립' in desc:
            continue
        if '이월' in desc and inc:
            rows.append(dict(date=ser2date(d), kind='in', account='이월금', desc=desc,
                             amount=int(round(inc)), member='', code='', note=memo))
            continue
        if inc:
            rows.append(dict(date=ser2date(d), kind='in', account=ACCOUNT.get(code, '기타수입'),
                             desc=desc, amount=int(round(inc)), member=member_of(desc, code), code=code, note=memo))
        if exp:
            rows.append(dict(date=ser2date(d), kind='out', account=ACCOUNT.get(code, '기타지출'),
                             desc=desc, amount=int(round(exp)), member=member_of(desc, code), code=code, note=memo))
    return rows


def member_of(desc, code):
    if code not in ('S2601', 'S2602'):
        return ''
    body = desc
    for pre in ('월회비', '찬조', '찬조금'):
        if body.startswith(pre):
            body = body[len(pre):]
            break
    return body.strip(' -–:()).')


def load_members(book):
    s = book.sheet_by_name('회원현황')
    out = {}
    for r in range(11, 43):
        name = str(s.cell_value(r, 1)).strip()
        if not name:
            continue
        company = str(s.cell_value(r, 4)).strip()
        career = str(s.cell_value(r, 5)).strip()
        if name.replace(' ', '') == '이인':
            name = '이인'
        out[name] = dict(company=company, role=career)
    return out


def load_bylaws():
    doc = pymupdf.open(str(PDF))
    text = (doc[4].get_text() + '\n' + doc[5].get_text())
    lines = [ln.rstrip() for ln in text.splitlines()]
    out = []
    for ln in lines:
        if not ln.strip():
            continue
        out.append(ln.strip())
    return '\n'.join(out)


def main():
    book = xlrd.open_workbook(str(XLS))
    dues = load_dues(book)
    for nm in list(dues):
        if nm not in ROSTER26:
            dues.pop(nm)
    ledger = load_ledger(book)
    members = load_members(book)

    inc = sum(r['amount'] for r in ledger if r['kind'] == 'in')
    exp = sum(r['amount'] for r in ledger if r['kind'] == 'out')
    print('ledger rows', len(ledger), 'in', inc, 'out', exp, 'balance', inc - exp)
    for k in ('in', 'out'):
        pass
    # 대조 보정 전 계정 합계 확인
    bal = inc - exp
    assert bal == 8518320, bal

    sql = []
    sql.append('-- 2026-12-14 부곡 SK 테니스 올인원 — 테이블 보강 + 초기 적재')
    sql.append('-- 생성: work/sk-tennis/_build/seed_allinone.py (엑셀·PDF 원본에서 직접 뽑음)')
    sql.append('')

    # ── 회원 보강 ────────────────────────────────────────────────
    sql.append('-- ── 회원 보강: 월회비·자격·근무지·직책 ─────────────────────')
    sql.append("alter table tennis_players add column if not exists monthly_fee int not null default 40000;")
    sql.append("alter table tennis_players add column if not exists member_status text not null default 'active';")
    sql.append("alter table tennis_players add column if not exists dues_note text not null default '';")
    sql.append("alter table tennis_players add column if not exists carry_in int not null default 0;")
    sql.append("alter table tennis_players add column if not exists company text not null default '';")
    sql.append("alter table tennis_players add column if not exists role text not null default '';")
    sql.append('')
    for name, info in members.items():
        if status(name) == 'active':
            fee = 30000 if name in FEE_30 else 40000
        elif name in FEE_30:
            fee = 30000
        else:
            fee = 40000
        note = exempt_note(name)
        sql.append(
            'update tennis_players set monthly_fee={fee}, member_status={st}, dues_note={note}, carry_in={carry},'
            ' company={co}, role={ro} where name={nm};'.format(
                fee=fee, st=q(status(name)), note=q(note), carry=CARRY.get(name, 0),
                co=q(info['company']), ro=q(info['role']), nm=q(name)))

    # ── dues ────────────────────────────────────────────────────
    sql.append('')
    sql.append('-- ── 회비(tennis_dues): 2026년 1~12월, 정기총회 월회비납부현황 그대로 ──')
    sql.append('delete from tennis_dues where year=%d;' % YEAR)
    rows = []
    for name, months in dues.items():
        fee = 30000 if name in FEE_30 else 40000
        st = status(name)
        for i, (amt, note) in enumerate(months, start=1):
            exempt = st != 'active'
            if amt:
                status_v, due = 'paid', (0 if exempt else fee)
            elif exempt:
                status_v, due = 'exempt', 0
            elif note:
                status_v, due = 'exempt', 0
            else:
                status_v, due = 'unpaid', fee
            note_v = note
            if exempt and not note_v:
                note_v = exempt_note(name)
            rows.append(
                '((select id from tennis_players where name={nm}),{y},{m},{due},{amt},{stv},{note})'.format(
                    nm=q(name), y=YEAR, m=i, due=due, amt=amt, stv=q(status_v), note=q(note_v)))
    sql.append('insert into tennis_dues(member_id,year,month,due_amount,paid_amount,status,note) values')
    sql.append(',\n'.join(rows) + ';')

    # ── ledger ──────────────────────────────────────────────────
    sql.append('')
    sql.append('-- ── 금전출납부(tennis_ledger): 이월금 + 2026년 일기장 실제 입출금 + 총괄 대조분 ──')
    sql.append("delete from tennis_ledger where source='excel';")
    sql.append("delete from tennis_ledger where source='reconcile';")
    vals = []
    for r in ledger:
        vals.append(
            '({d},{k},{a},{de},{amt},{mn},{note},{mem},{src})'.format(
                d=q(r['date']), k=q(r['kind']), a=q(r['account']), de=q(r['desc']),
                amt=r['amount'], mn='null', note=q(r['note'] or ''), mem=q(r['member']),
                src=q('excel')))
    for kind, account, amount, note in RECONCILE:
        vals.append('({d},{k},{a},{de},{amt},null,\'\',{note},{src})'.format(
            d=q('2026-12-10'), k=q(kind), a=q(account),
            de=q('총괄분석표 대조분 · %s' % account), amt=amount, note=q(note), src=q('reconcile')))
    sql.append('insert into tennis_ledger(date,kind,account,descr,amount,member_id,note,member_name,source) values')
    sql.append(',\n'.join(vals) + ';')

    # ── settngs ─────────────────────────────────────────────────
    sql.append('')
    sql.append('-- ── 코트·계좌 안내 설정 ──')
    for k, v in [
        ('keybox_pin', '2848'),
        ('account_bank', '부산은행'),
        ('account_no', '101-2024-5435-06'),
        ('account_holder', '부곡SK테니스클럽'),
        ('ball_boxes', ''),
        ('court_note', ''),
        ('dues_year', str(YEAR)),
        ('rsvp_target', '2027-01'),
    ]:
        sql.append('insert into tennis_settings(key,value) values ({k},{v}) '
                   'on conflict (key) do nothing;'.format(k=q(k), v=q(v)))

    # ── docs ────────────────────────────────────────────────────
    sql.append('')
    sql.append('-- ── 문서함(tennis_docs) ──')
    sql.append("delete from tennis_docs where sort_order between 10 and 89;")
    docs = []
    bylaws = load_bylaws()
    docs.append((10, '회칙', '부곡SK아파트 테니스클럽 회칙', bylaws))
    docs.append((20, '회의록', '2026년 정기총회 회의록', MINUTES))
    docs.append((30, '입대의', '입주자대표회의 대응 자료 — 코트 기여 통계', CONTRIB))
    docs.append((40, '결산', '2026년 회비 결산 보고', SETTLE))
    for order, cat, title, body in docs:
        docs_sql = ('insert into tennis_docs(category,title,body,sort_order,updated_by) values ({c},{t},{b},{o},{u});'
                    .format(c=q(cat), t=q(title), b=q(body), o=order, u=q('정기총회 자료(2026-12-13)')))
        sql.append(docs_sql)

    OUT.write_text('\n'.join(sql) + '\n', encoding='utf-8')
    print('wrote', OUT, len(sql), 'statements')


def status(name):
    if name in RESERVE:
        return 'reserve'
    if name in COACH:
        return 'coach'
    return 'active'


def exempt_note(name):
    if name in RESERVE:
        return '자격유보 — ' + RESERVE[name]
    if name in COACH:
        return COACH[name]
    return ''


MINUTES = """2026년 정기총회 회의록
일시: 2026년 12월 13일(일) 14시 — 12월 월례대회와 함께 개최
장소: 부곡SK아파트 테니스코트
자료: 2026년 정기총회 안건집(회비 현황·회원 현황·회칙), 2026.12.10 기준

■ 1. 회비 결산 보고 (총무)
· 2025년 이월금 5,920,257원
· 2026년 수입 11,935,344원 (월회비 7,310,000 · 찬조금 4,017,500 · 기타 607,844)
· 2026년 지출 9,390,881원
· 장부 잔액 8,464,720원 = 부산은행 통장 잔액 8,464,720원 (차이 0원, 이상 무)
· 특별적립(이인 코치)분은 관리 대상에서 제외하고 별도 보관

■ 2. 회원 현황 보고
· 정원 26명 (남 21 · 여 5), 활동 17명 · 자격유보 9명
· SK 단지 거주 4명, 그 외 22명

■ 3. 회칙 개정 논의
· 제6조·제9조(회비·자격유보): 최초 1년 유보는 회비 면제를 유지하고, 1년이 지나면 본인 의사를 확인해
  회비 반액 납부 후 1년 단위로 연장하거나 탈퇴(추후 재가입)하는 것으로 개정.
· 제20조(제명): '3회 이상 미납·불참' 기준을 당해 연도 정기총회 시점까지로 현실화.
· 제5조(입회 동의): '회원 전원 동의'를 '3분의 2 동의'로 완화하자는 의견과, 단지 코트 특성상 전원 동의를
  유지하자는 의견이 맞서 추후 재논의로 보류.

■ 4. 임원 선출
· 2027년 회장: 이인 (입주민 자격으로 출마, 찬반 투표 과반 찬성으로 선출)
· 부회장: 이상열 / 총무: 황정호 / 경기이사: 김민성
· 감사: 직전 회장(김덕욱)

■ 5. 코트 운영 대응
· 입주자대표회의에서 단지 내 테니스장 용도 변경 관련 예산 편성이 의결됨.
· 회장 후보 공약(체육시설 환경 개선)과 맞물려, 내년에는 입주민 중심의 적극적인 대응이 필요하다는 데 뜻을 모음.
· 클럽이 그동안 부담한 수선충당금·전기수도 관리비·시설 유지보수 내역을 정리해 근거 자료로 준비하기로 함.

※ 이 문서는 총회 녹취와 안건집을 바탕으로 정리한 회의록 초안입니다. 총회 확정본은 총무 확인을 거쳐 확정해 주세요."""


CONTRIB = """입주자대표회의 대응 자료 — 클럽이 코트에 부담한 비용(2014~2026)

■ 요약
· 클럽은 2014년부터 2026년까지 13년 동안 코트 유지·관리에 아래 금액을 직접 부담했습니다.
· 수선충당금 17,250,000원
· 전기·상수도 관리비 9,379,431원
· 코트 시설 유지보수(조명·하우스·펜스 등) 16,646,050원
· 코트 소모품(시합구·생수·커피 등) 21,530,770원
· 네 항목 합계 64,806,251원

■ 연도별 수선충당금·관리비
2014년 수선 1,000,000 / 관리비 77,630
2015년 1,200,000 / 511,650
2016년 1,200,000 / 420,150
2017년 1,200,000 / 660,050
2018년 1,700,000 / 746,000
2019년 1,650,000 / 726,470
2020년 1,650,000 / 576,270
2021년 1,650,000 / 764,960
2022년 1,800,000 / 971,290
2023년 1,800,000 / 985,050
2024년 1,650,000 / 1,101,970
2025년 0 / 1,171,480
2026년 1,650,000 / 666,461
합계 17,250,000 / 9,379,431

■ 2026년 상세
· 수선충당금 1,650,000원 (월 15만원 · 11회)
· 관리비(전기·상수도) 666,461원
· 코트 소모품 777,940원 · 시설 유지보수 0원

■ 근거
· 2014~2026년 회비 총괄분석표(연도별 결산) — 정기총회 안건집
· 2026년 금전출납부(일기장) 원장
· 앱의 '회비·장부' 탭에서 2026년 지출 내역을 항목별로 확인할 수 있습니다.

※ 2025년은 수선충당금 적립을 하지 않았습니다(총괄분석표 2025년 T2501 = 0)."""


SETTLE = """2026년 회비 결산 보고 (2026.12.10 기준)

■ 수입
· 2025년 이월금        5,920,257
· 월회비              7,310,000
· 찬조금              4,017,500
· 기타수입(이자 등)      607,844
· 특별적립(이인 코치)          0  (관리 제외)
· 수입 합계          17,855,601

■ 지출
· 수선충당금          1,650,000
· 각종대회 행사 준비(다과·상품) 1,624,280
· 각종대회 회식비        3,371,200
· 관리비(전기·상수도)      666,461
· 대회참가비            120,000
· 경조사비              800,000
· 코트소모품(시합구·커피·생수) 777,940
· 코트시설유지보수(조명·하우스)      0
· 기타지출(명절선물·입대의 면담) 381,000
· 지출 합계           9,390,881

■ 잔액
· 장부 잔액 8,464,720원
· 부산은행 입출금 통장 잔액 8,464,720원 — 차이 0원(이상 무)

■ 회원 회비 납부(2026년)
· 26명 중 활동 17명, 자격유보 9명(회비 면제), 전담코치 1명(면제)
· 월회비 납부 총액 8,470,000원(회비납부현황 년계 합계)
· 미납: 김지태 40,000원 외 — 앱 '회비·장부' 탭의 회원별 현황 참고

※ 특별적립(이인 코치)분은 클럽 통장과 분리해 별도 보관하며 위 수입·지출에 넣지 않았습니다."""


if __name__ == '__main__':
    main()
