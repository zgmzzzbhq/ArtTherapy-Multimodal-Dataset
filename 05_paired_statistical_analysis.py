"""Paired analysis of the four pre/post psychological indicators.
Positive differences denote post minus pre. No imputation or record removal.
"""
import argparse
import hashlib
import platform
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

CORE = {'GAD-7': ('GAD7_score', 21), 'PHQ-9': ('PHQ9_score', 27),
        'Adapted WHO-5': ('WHO5_score', 100),
        'PSS-based questionnaire': ('PSS10_score', 40)}


def holm(pvalues):
    """Holm step-down adjusted p-values, restored to original order."""
    p = np.asarray(pvalues, dtype=float)
    if not np.isfinite(p).all() or not ((p >= 0) & (p <= 1)).all():
        raise ValueError('Invalid p-values.')
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--metadata', type=Path, default=None)
    args = parser.parse_args()
    source = args.metadata or args.base / 'dataset_draft' / 'metadata.csv'
    df = pd.read_csv(source, encoding='utf-8-sig')
    if len(df) != 26 or df.participant_id.duplicated().any() or set(df.participant_id) != set(range(1, 27)):
        raise ValueError('Expected 26 unique participant IDs (1–26).')
    df = df.sort_values('participant_id')
    n = len(df)
    rows, normality, sensitivity, differences, plots = [], [], [], {}, []
    for name, (suffix, upper) in CORE.items():
        pre = pd.to_numeric(df['pre_'+suffix], errors='raise').to_numpy(float)
        post = pd.to_numeric(df['aft_'+suffix], errors='raise').to_numpy(float)
        if not all(np.isfinite(x).all() and ((x >= 0) & (x <= upper)).all() for x in (pre, post)):
            raise ValueError(f'Missing or out-of-range scores: {name}')
        d = np.round(post - pre, 8)
        differences[suffix] = d
        mean = d.mean(); sd = d.std(ddof=1)
        if sd == 0:
            raise ValueError(f'Constant paired differences: {name}; t-test and effect size require review.')
        half = stats.t.ppf(.975, n-1) * sd / np.sqrt(n)
        t, p = stats.ttest_1samp(d, 0)
        w, swp = stats.shapiro(d)
        # Normal approximation, with zero differences discarded and no continuity correction.
        # This explicit method handles ties and zeros consistently across supported SciPy versions.
        wt, wp = stats.wilcoxon(d, zero_method='wilcox', correction=False,
                                alternative='two-sided', method='approx')
        rows.append(dict(indicator=name,n=n,pre_mean=pre.mean(),pre_sd=pre.std(ddof=1),
                         post_mean=post.mean(),post_sd=post.std(ddof=1),mean_change=mean,
                         sd_change=sd,ci95_lower=mean-half,ci95_upper=mean+half,
                         t_statistic=t,df=n-1,p=p,cohens_dz=mean/sd))
        normality.append(dict(indicator=name,n=n,shapiro_w=w,p=swp))
        sensitivity.append(dict(indicator=name,n=n,nonzero_pairs=int(np.count_nonzero(d)),
                                wilcoxon_w=wt,p=wp))
        plots.append((name, d))
    paired=pd.DataFrame(rows); wilcoxon=pd.DataFrame(sensitivity)
    for table in (paired,wilcoxon):
        table['holm_adjusted_p']=holm(table['p'])
        table['significant_holm_0_05']=table['holm_adjusted_p']<.05
    out=args.base/'paired_results'; out.mkdir(parents=True,exist_ok=True)
    for name,d in plots:
        fig,ax=plt.subplots(figsize=(5,4))
        stats.probplot(d,dist='norm',plot=ax)
        ax.set_title(name+' — paired differences')
        fig.tight_layout(); fig.savefig(out/f'qq_{CORE[name][0]}.png',dpi=300); plt.close(fig)
    manuscript=paired[['indicator','n','mean_change','ci95_lower','ci95_upper','p','holm_adjusted_p','cohens_dz']].copy()
    manuscript.insert(2,'pre_mean_sd',[f'{a:.2f} ± {b:.2f}' for a,b in zip(paired.pre_mean,paired.pre_sd)])
    manuscript.insert(3,'post_mean_sd',[f'{a:.2f} ± {b:.2f}' for a,b in zip(paired.post_mean,paired.post_sd)])
    manifest=pd.DataFrame([dict(source_file=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),n=n,
        python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,matplotlib=matplotlib.__version__,
        difference='post minus pre',primary_test='two-sided paired t-test',confidence_interval='unadjusted 95% Student t interval',
        sensitivity_test='two-sided Wilcoxon; normal approximation; wilcox zeros; no continuity correction',
        multiplicity='Holm separately for four t-tests and four Wilcoxon tests',effect_size='mean difference / sample SD of differences',alpha=.05)])
    tables={'paired_t_tests.csv':paired,'wilcoxon_tests.csv':wilcoxon,'normality_tests.csv':pd.DataFrame(normality),
            'paired_differences.csv':pd.DataFrame({'participant_id':df.participant_id.to_numpy(),**differences}),
            'manuscript_table.csv':manuscript,'analysis_manifest.csv':manifest}
    for name,table in tables.items():
        table.to_csv(out/name,index=False,encoding='utf-8-sig',float_format='%.10g')
    print(manuscript.to_string(index=False,float_format=lambda x:f'{x:.6f}'))
    print('\nWilcoxon sensitivity analysis:')
    print(wilcoxon.to_string(index=False,float_format=lambda x:f'{x:.6f}'))
    print(f'PASS: {n} paired participants; {len(paired)} psychological indicators')
    print('Reports:',out)

if __name__=='__main__':
    main()
