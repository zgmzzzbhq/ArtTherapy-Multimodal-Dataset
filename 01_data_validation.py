"""Validate exported pre/post questionnaires without changing source files.
Run with Python 3.9+; dependency: openpyxl.
Reports are local audit files, not intended for public release.
"""
import argparse
import csv
import hashlib
import re
from collections import Counter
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
COUNTS = {'A':7,'B':9,'C':5,'D':10,'E':10,'F':10,'G':2}

def text(v):
    return '' if v is None else str(v).strip()

def validate(path, phase, issues, schema):
    def issue(level, item, row, message):
        issues.append((level,phase,item,row,message))
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(wb.worksheets[0].values)
    finally:
        wb.close()
    if not rows:
        issue('ERROR','file','','Empty worksheet'); return {}, {}, 0
    headers = [text(v) for v in rows[0]]
    records = [(i,r) for i,r in enumerate(rows[1:],2) if any(text(v) for v in r)]
    active = 'ABCDE' if phase=='pre' else 'ABCDFG'
    expected = {f'{p}{i}' for p in active for i in range(1,COUNTS[p]+1)}
    positions = {}
    for j,h in enumerate(headers):
        m = re.match(r'^([A-G]\d+)(?!\d)',h)
        if m:
            positions.setdefault(m.group(1),[]).append(j)
    for key in sorted(expected-set(positions)):
        issue('ERROR',key,'','Missing question')
    for key in sorted(set(positions)-expected):
        issue('ERROR',key,'','Unexpected question')
    for key, cols in positions.items():
        if len(cols)>1:
            if phase=='pre' and key=='D5' and len(cols)==2:
                a,b=cols
                same = re.sub(r'\s+','',headers[a])==re.sub(r'\s+','',headers[b])
                different = sum(text(r[a])!=text(r[b]) for _,r in records)
                issue('WARNING' if same else 'ERROR',key,'',f'Duplicate D5; first column selected; differing answers: {different}; matching question wording: {same}')
            else:
                issue('ERROR',key,'','Unexpected duplicate question')
        for k,j in enumerate(cols):
            schema.append((phase,key,j+1,headers[j],k==0))
    fields={}
    for name,prefix in [('id','编号'),('gender','性别'),('grade','年级'),('major','专业'),('stress','近期主要生活状态')]:
        cols=[j for j,h in enumerate(headers) if h.startswith(prefix)]
        if len(cols)!=1:
            issue('ERROR',name,'',f'Expected one column, found {len(cols)}')
        else:
            fields[name]=cols[0]
    known=set(fields.values())|{j for cols in positions.values() for j in cols}
    for j,h in enumerate(headers):
        if j not in known and (h or any(text(r[j]) for _,r in records)):
            issue('ERROR','schema','',f'Unexpected column {j+1}')
    ids=[]; demographics={}
    for row,r in records:
        pid=None
        for key,j in fields.items():
            v=text(r[j])
            if not v: issue('ERROR',key,row,'Missing value')
            if key=='id':
                if re.fullmatch(r'\d+(?:\.0+)?',v):
                    pid=int(v.split('.')[0]); ids.append(pid)
                else: issue('ERROR','id',row,'Invalid integer participant ID')
        if pid is not None:
            demographics[pid]={k:text(r[j]) for k,j in fields.items() if k in ('gender','grade','major')}
        for key in expected & positions.keys():
            for j in positions[key]:
                v=text(r[j]); options=OPTIONS.get(key[0])
                if not v: issue('ERROR',key,row,'Missing response')
                elif options and v not in options: issue('ERROR',key,row,'Response outside allowed options')
    for pid,n in Counter(ids).items():
        if n>1: issue('ERROR','id','','Duplicate participant ID: '+str(pid))
    if len(records)!=26: issue('ERROR','sample','','Expected 26 records; found '+str(len(records)))
    if set(ids)!=set(range(1,27)):
        issue('ERROR','id','',f'Missing IDs: {sorted(set(range(1,27))-set(ids))}; unexpected IDs: {sorted(set(ids)-set(range(1,27)))}')
    return demographics, {k:headers[v[0]] for k,v in positions.items()}, len(records)

def write_csv(path, header, rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(header); w.writerows(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args(); base=args.base
    issues=[]; schema=[]; summaries=[]; data={}
    for phase,word in [('pre','测前卷'),('post','测后卷')]:
        candidates=[p for p in base.glob(f'*{word}*.xlsx') if not p.name.startswith('~$')]
        if len(candidates)!=1:
            issues.append(('ERROR',phase,'file','',f'Expected exactly one matching workbook; found {len(candidates)}')); continue
        p=candidates[0]
        try:
            demo,questions,n=validate(p,phase,issues,schema)
            data[phase]=(demo,questions)
            summaries.append((phase,p.name,n,len(demo),hashlib.sha256(p.read_bytes()).hexdigest()))
        except Exception as exc:
            issues.append(('ERROR',phase,'file','',f'Read/validation failed: {type(exc).__name__}'))
    if set(data)=={'pre','post'}:
        a,qa=data['pre']; b,qb=data['post']
        if set(a)!=set(b): issues.append(('ERROR','paired','id','','Participant ID sets differ'))
        for pid in sorted(set(a)&set(b)):
            for field in ('gender','grade','major'):
                if a[pid].get(field)!=b[pid].get(field):
                    issues.append(('WARNING','paired',field,'',f'Demographic wording differs for participant {pid}; manual review required'))
        for key in sorted(set(qa)&set(qb)):
            if re.sub(r'\s+','',qa[key])!=re.sub(r'\s+','',qb[key]):
                issues.append(('WARNING','paired',key,'','Question wording differs across phases'))
    out=base/'validation_results'; out.mkdir(exist_ok=True)
    write_csv(out/'validation_summary.csv',['phase','source_file','records','unique_ids','sha256'],summaries)
    write_csv(out/'validation_issues.csv',['severity','phase','field','excel_row','message'],issues)
    write_csv(out/'question_schema.csv',['phase','item','excel_column','question','selected'],schema)
    errors=sum(r[0]=='ERROR' for r in issues); warnings=sum(r[0]=='WARNING' for r in issues)
    for phase,_,n,u,_ in summaries: print(f'{phase}: {n} records, {u} unique IDs')
    print(f'Errors: {errors}; warnings: {warnings}')
    print('Reports:',out)
    print('FAIL' if errors else 'PASS (review warnings)' if warnings else 'PASS')
    return 1 if errors else 0

if __name__=='__main__':
    raise SystemExit(main())
