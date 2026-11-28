"""Construct scored dataset tables from validated workbooks and step-02 outputs.
Private source files and translation ledger must not be committed to GitHub.
Baseline demographics are provisional where paired entries disagree.
"""
import argparse
import csv
import hashlib
import importlib.util
import re
from pathlib import Path
from openpyxl import load_workbook

MAJORS = {'人工智能':'Artificial Intelligence','电子科学与技术':'Electronic Science and Technology','电子科学与技术（演艺工程与舞台技术）':'Electronic Science and Technology','数字媒体技术':'Digital Media Technology','软件工程':'Software Engineering','软件工程（传媒大数据）':'Software Engineering','网络工程':'Network Engineering','网络工程专业':'Network Engineering','广播电视工程':'Broadcasting and Television Engineering','广播电视学':'Broadcasting and Television Engineering','广电':'Broadcasting and Television Engineering'}
STRESS = {'学业备考':'Academic preparation','实习/求职':'Internship / job seeking','人际关系困扰':'Interpersonal issues','情感状态波动':'Emotional fluctuation','经济压力':'Financial pressure','健康状况变化':'physical health issues','无特殊压力':'No special stress','感到有压力但原因不明':'Feel stressed but unclear reason','项目研发/竞赛':'Project development / competition'}
CORE = {'gad7':'GAD7_score','phq9':'PHQ9_score','who5':'WHO5_score','pss':'PSS10_score'}
TIPI = ['extraversion','agreeableness','conscientiousness','emotional_stability','openness']
F = {'body_awareness_vitality':'body_perception_vitality','emotional_release_expression':'emotional_expression','immersion_flow':'flow_experience','creative_achievement':'creative_achievement','cognitive_shift_connection':'cognitive_connection'}
IDS = set(range(1,27))
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def index(rows):
    out={}
    for r in rows:
        i=int(r['participant_id'])
        if i in out: raise ValueError(f'Duplicate participant ID: {i}')
        out[i]=r
    if set(out)!=IDS: raise ValueError('Expected exactly IDs 1–26')
    return out
def write(path, rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def raw(path,phase):
    wb=load_workbook(path,read_only=True,data_only=True)
    try: rows=list(wb.active.values)
    finally: wb.close()
    h=[str(x).strip() for x in rows[0]]
    def pos(prefix):
        a=[j for j,v in enumerate(h) if v.startswith(prefix)]
        if len(a)!=1: raise ValueError(f'Expected one column: {prefix}')
        return a[0]
    cols={k:pos(v) for k,v in {'participant_id':'编号','gender':'性别','grade':'年级','major':'专业','stress':'近期主要生活状态'}.items()}
    if phase=='post': cols.update(G1=pos('G1'),G2=pos('G2'))
    return index([{k:str(r[j]).strip() if r[j] is not None else '' for k,j in cols.items()} for r in rows[1:] if any(x is not None for x in r)])
def grade(x):
    if not re.fullmatch(r'20\d{2}(?:级|\.0)?',x): raise ValueError('Unknown enrollment year')
    return x[:4]
def stress(x): return '┋'.join(STRESS[v.strip()] for v in x.split('┋'))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',type=Path,default=Path(__file__).resolve().parent);a=p.parse_args();b=a.base
    spec=importlib.util.spec_from_file_location('scoring',b/'02_questionnaire_scoring.py');sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc)
    source={}; scores={}; audit=[]
    for phase,word in [('pre','测前卷'),('post','测后卷')]:
        files=[x for x in b.glob(f'*{word}*.xlsx') if not x.name.startswith('~$')]
        if len(files)!=1: raise ValueError(f'{phase}: expected one workbook')
        source[phase]=raw(files[0],phase)
        scores[phase]=index(read(b/'scoring_results'/f'{phase}_scores.csv'))
        calculated=index(sc.score(files[0],phase)[0])
        for i in IDS:
            if set(calculated[i])!=set(scores[phase][i]) or any(float(v)!=float(scores[phase][i][k]) for k,v in calculated[i].items()): raise ValueError(f'{phase}: stale scoring output, rerun step 02')
    translations=index(read(b/'feedback_translations.csv'))
    meta=[]; pre=[]; post=[]; feedback=[]
    for i in sorted(IDS):
        x,y=source['pre'][i],source['post'][i]; s,t=scores['pre'][i],scores['post'][i]; tr=translations[i]
        if x['gender']!=y['gender']: raise ValueError(f'Gender conflict for ID {i}')
        for field,func in [('grade',grade),('major',lambda z:MAJORS[z])]:
            if func(x[field])!=func(y[field]): audit.append(dict(participant_id=i,field=field,pre_value=x[field],post_value=y[field],decision='Provisional baseline value; verify before release'))
        if tr['G1_source']!=y['G1'] or tr['G2_source']!=y['G2']: raise ValueError(f'Feedback source changed for ID {i}; review translation ledger')
        g=dict(participant_id=i,G1_experience_summary=tr['G1_experience_summary'],G2_participation_willingness=tr['G2_participation_willingness'])
        if not all(g[k].strip() for k in g if k!='participant_id'): raise ValueError('Missing English translation')
        u=dict(participant_id=i,recent_life_state=stress(x['stress']),**{k:s[k] for k in CORE},who5_raw=s['who5_raw'],**{k:s[k] for k in TIPI})
        v=dict(participant_id=i,recent_life_state=stress(y['stress']),**{k:t[k] for k in CORE},who5_raw=t['who5_raw'],**{k:t[k] for k in F})
        m=dict(gender={'女':'female','男':'male'}[x['gender']],participant_id=i,grade=grade(x['grade']),major=MAJORS[x['major']],pre_recent_life_state=u['recent_life_state'])
        m.update({'pre_'+name:s[k] for k,name in CORE.items()});m.update({'pre_'+k:s[k] for k in TIPI});m['aft_recent_life_state']=v['recent_life_state'];m.update({'aft_'+name:t[k] for k,name in CORE.items()});m.update({'aft_'+name:t[k] for k,name in F.items()});m.update({k:g[k] for k in g if k!='participant_id'})
        meta.append(m);pre.append(u);post.append(v);feedback.append(g)
    out=b/'dataset_draft';out.mkdir(exist_ok=True)
    tables={'metadata.csv':meta,'questionnaire_pre.csv':pre,'questionnaire_aft.csv':post,'open_feedback.csv':feedback}
    dictionary=[]
    for name,rows in tables.items():
        write(out/name,rows)
        for k in rows[0]:
            basekey=re.sub(r'^(pre_|aft_)','',k)
            reverse={v:k for k,v in {**CORE,**F}.items()}; key=reverse.get(basekey,basekey)
            bounds={'gad7':'0–21','phq9':'0–27','who5':'0–100','who5_raw':'0–15','pss':'0–40',**{k:'1–7' for k in TIPI},**{k:'1–5' for k in F}}
            desc={'participant_id':'Participant linkage identifier','grade':'Baseline enrollment year','major':'Standardized baseline academic major','gender':'Self-reported gender','recent_life_state':'Self-reported stress sources, separated by ┋','G1_experience_summary':'English translation of experience feedback','G2_participation_willingness':'English translation of willingness feedback','who5':'Adapted WHO-5 rescaled score','who5_raw':'Adapted WHO-5 raw sum','pss':'PSS-based questionnaire total','gad7':'GAD-7 total','phq9':'PHQ-9 total'}.get(key,key.replace('_',' '))
            dictionary.append(dict(file=name,field=k,description=desc,range=bounds.get(key,'')))
    write(out/'data_dictionary.csv',dictionary)
    private=b/'construction_results';private.mkdir(exist_ok=True)
    with (private/'demographic_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['participant_id','field','pre_value','post_value','decision']);w.writeheader();w.writerows(audit)
    print(f'PASS: {len(meta)} participants; {len(meta[0])} metadata fields; {len(audit)} unresolved demographic differences')
    print('Draft dataset:',out,'\nPrivate review:',private,'\nReview demographic conflicts and text privacy before release.')
if __name__=='__main__': main()
