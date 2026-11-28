"""Score validated pre/post questionnaire exports (Python 3.9+, openpyxl).
Run locally on private source files. Outputs are internal until disclosure review.
No imputation, participant renumbering, or automatic duplicate removal.
"""
import argparse
import csv
import re
import hashlib
from pathlib import Path
from openpyxl import load_workbook

OPTIONS = {
    'A': ('完全不会','有几天','一半以上天数','几乎每天'),
    'B': ('完全不会','有几天','一半以上天数','几乎每天'),
    'C': ('从不','偶尔','经常','总是'),
    'D': ('从未','偶尔','有时','经常','总是'),
    'E': ('完全不同意','比较不同意','有点不同意','既同意也不同意','有点同意','比较同意','完全同意'),
    'F': ('非常不同意','不同意','一般','同意','非常同意'),
}
COUNTS = dict(A=7,B=9,C=5,D=10,E=10,F=10)
REVERSE = {'D': {4,5,6,7,9}, 'E': {2,4,6,8,10}}
TIPI = {'extraversion':(1,6),'agreeableness':(2,7),'conscientiousness':(3,8),'emotional_stability':(4,9),'openness':(5,10)}
EXPERIENCE = ('body_awareness_vitality','emotional_release_expression','immersion_flow','creative_achievement','cognitive_shift_connection')

def text(v):
    return '' if v is None else str(v).strip()

def score(path, phase):
    wb=load_workbook(path,read_only=True,data_only=True)
    try: rows=list(wb.worksheets[0].values)
    finally: wb.close()
    headers=[text(v) for v in rows[0]]
    ids=[j for j,h in enumerate(headers) if h.startswith('编号')]
    if len(ids)!=1: raise ValueError(f'{phase}: expected one ID column')
    active='ABCDE' if phase=='pre' else 'ABCDF'
    expected={f'{p}{i}' for p in active for i in range(1,COUNTS[p]+1)}
    positions={}
    for j,h in enumerate(headers):
        m=re.match(r'^([A-F]\d+)(?!\d)',h)
        if m: positions.setdefault(m.group(1),[]).append(j)
    if set(positions)!=expected: raise ValueError(f'{phase}: unexpected or missing scale items: {sorted(set(positions)^expected)}')
    if any(len(v)!=1 for v in positions.values()): raise ValueError(f'{phase}: duplicate item columns; resolve in source first')
    totals=[]; detail=[]; seen=set()
    for row,r in enumerate(rows[1:],2):
        if not any(text(v) for v in r): continue
        raw_id=text(r[ids[0]])
        if not re.fullmatch(r'\d+(?:\.0+)?',raw_id): raise ValueError(f'{phase}: invalid ID at row {row}')
        pid=int(raw_id.split('.')[0])
        if pid in seen: raise ValueError(f'{phase}: duplicate ID {pid}')
        seen.add(pid); s={}
        for p in active:
            for i in range(1,COUNTS[p]+1):
                key=f'{p}{i}'; j=positions[key][0]; answer=text(r[j]); options=OPTIONS[p]
                if answer not in options: raise ValueError(f'{phase}: missing/unknown response at row {row}, {key}')
                raw=options.index(answer)+(1 if p in 'EF' else 0)
                rev=i in REVERSE.get(p,set())
                value=(4 if p=='D' else 8)-raw if rev else raw
                s[key]=value
                detail.append(dict(participant_id=pid,item=key,raw_score=raw,reverse_scored=rev,final_score=value))
        def total(p): return sum(s[f'{p}{i}'] for i in range(1,COUNTS[p]+1))
        out=dict(participant_id=pid,gad7=total('A'),phq9=total('B'),who5_raw=total('C'),who5=round(total('C')*100/15,2),pss=total('D'))
        if phase=='pre':
            for name,(a,b) in TIPI.items(): out[name]=(s[f'E{a}']+s[f'E{b}'])/2
        else:
            for j,name in enumerate(EXPERIENCE): out[name]=(s[f'F{2*j+1}']+s[f'F{2*j+2}'])/2
        totals.append(out)
    if seen!=set(range(1,27)): raise ValueError(f'{phase}: expected IDs 1–26; missing={sorted(set(range(1,27))-seen)}, unexpected={sorted(seen-set(range(1,27)))}')
    return sorted(totals,key=lambda x:x['participant_id']),sorted(detail,key=lambda x:(x['participant_id'],x['item'][0],int(x['item'][1:])))

def write(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args();base=args.base
    results={}; audit=[]
    for phase,word in [('pre','测前卷'),('post','测后卷')]:
        files=[p for p in base.glob(f'*{word}*.xlsx') if not p.name.startswith('~$')]
        if len(files)!=1: raise ValueError(f'{phase}: expected exactly one source workbook')
        path=files[0]; digest=hashlib.sha256(path.read_bytes()).hexdigest()
        results[phase]=score(path,phase)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest: raise ValueError('Source changed during scoring')
        audit.append(dict(phase=phase,source_file=path.name,sha256=digest,participants=len(results[phase][0]),scored_items=len(results[phase][1])))
    out=base/'scoring_results';out.mkdir(exist_ok=True)
    for phase,(totals,detail) in results.items():
        write(out/f'{phase}_scores.csv',totals);write(out/f'{phase}_item_scores.csv',detail)
        print(f'{phase}: {len(totals)} participants, {len(detail)} scored items')
    write(out/'scoring_manifest.csv',audit)
    print('PASS: scoring completed. Reports:',out)

if __name__=='__main__': main()
