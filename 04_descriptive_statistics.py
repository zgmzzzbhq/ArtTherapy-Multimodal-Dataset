"""Generate reproducible descriptive statistics from the processed dataset.
No raw responses, inferential tests, imputation or data modification are used.
"""
import argparse
import hashlib
from pathlib import Path
import pandas as pd

CORE = {'GAD-7': ('GAD7_score', 0, 21), 'PHQ-9': ('PHQ9_score', 0, 27),
        'Adapted WHO-5': ('WHO5_score', 0, 100), 'PSS-based questionnaire': ('PSS10_score', 0, 40)}
TIPI = ['extraversion', 'agreeableness', 'conscientiousness', 'emotional_stability', 'openness']
EXPERIENCE = ['body_perception_vitality', 'emotional_expression', 'flow_experience', 'creative_achievement', 'cognitive_connection']

def describe(df, field, indicator, phase, lower, upper):
    x = pd.to_numeric(df[field], errors='raise')
    if x.isna().any() or not x.between(lower, upper).all():
        raise ValueError(f'Missing or out-of-range score: {field}')
    return dict(indicator=indicator, phase=phase, n=len(x), mean=x.mean(), sd=x.std(ddof=1),
                median=x.median(), q1=x.quantile(.25), q3=x.quantile(.75), minimum=x.min(), maximum=x.max(),
                theoretical_min=lower, theoretical_max=upper)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--metadata', type=Path, default=None)
    args = parser.parse_args()
    source = args.metadata or args.base / 'dataset_draft' / 'metadata.csv'
    df = pd.read_csv(source, encoding='utf-8-sig')
    if len(df) != 26 or df.participant_id.duplicated().any() or set(df.participant_id) != set(range(1,27)):
        raise ValueError('Expected exactly 26 unique participant IDs (1–26).')
    if df.isna().any().any():
        raise ValueError('Missing values in metadata; review step 03.')
    demographics=[]
    for field in ['gender','grade','major']:
        for category, count in df[field].value_counts().sort_index().items():
            demographics.append(dict(characteristic=field, category=category, n=count, percentage=100*count/len(df)))
    core=[]; overview=[]
    for name,(suffix,low,high) in CORE.items():
        pre=describe(df,'pre_'+suffix,name,'pre',low,high)
        post=describe(df,'aft_'+suffix,name,'post',low,high)
        core.extend([pre,post])
        overview.append(dict(indicator=name,n=len(df),pre_mean=pre['mean'],pre_sd=pre['sd'],post_mean=post['mean'],post_sd=post['sd'],mean_change=post['mean']-pre['mean'],pre_mean_sd=f"{pre['mean']:.2f} ± {pre['sd']:.2f}",post_mean_sd=f"{post['mean']:.2f} ± {post['sd']:.2f}"))
    personality=[describe(df,'pre_'+k,k,'pre',1,7) for k in TIPI]
    experience=[describe(df,'aft_'+k,k,'post',1,5) for k in EXPERIENCE]
    out=args.base/'descriptive_results';out.mkdir(parents=True,exist_ok=True)
    tables={'demographics.csv':demographics,'core_descriptive_statistics.csv':core,'pre_post_summary.csv':overview,'tipi_descriptive_statistics.csv':personality,'art_therapy_descriptive_statistics.csv':experience,'analysis_manifest.csv':[dict(source_file=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),n=len(df),sd_definition='sample SD (ddof=1)',quantile_method='linear',demographic_status='Provisional: verify unresolved demographic differences before release')]}
    for name,rows in tables.items():
        pd.DataFrame(rows).to_csv(out/name,index=False,encoding='utf-8-sig',float_format='%.8f')
    print(pd.DataFrame(overview)[['indicator','n','pre_mean_sd','post_mean_sd']].to_string(index=False))
    print(f'PASS: {len(df)} participants; {len(core)+len(personality)+len(experience)} descriptive score summaries')
    print('Reports:',out)
    print('Demographics remain provisional until step-03 review is resolved.')

if __name__=='__main__':
    main()
