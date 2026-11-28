"""Reproduce Figures 4 and 5 from the participant-level dataset."""
from pathlib import Path
import hashlib
import json
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
import seaborn as sns

BASE = Path(__file__).resolve().parent
PRE = 'pre_recent_life_state'
POST = 'aft_recent_life_state'
NO_STRESS = 'No special stress'
CATEGORIES = sorted(['Academic preparation', 'No special stress',
    'Feel stressed but unclear reason', 'Emotional fluctuation',
    'Interpersonal issues', 'physical health issues',
    'Internship / job seeking', 'Financial pressure',
    'Project development / competition'])
PRE_ALPHA, POST_ALPHA = 1.0, 0.30


def split_items(value):
    """Return distinct reported options, without modifying the responses."""
    if pd.isna(value) or not str(value).strip():
        raise ValueError('Missing stress-source response')
    items = {x.strip() for x in re.split(r'[┋|;，、,]', str(value)) if x.strip()}
    unknown = items - set(CATEGORIES)
    if unknown or not items:
        raise ValueError(f'Invalid stress-source options: {unknown}')
    return items


def save_figure(fig, folder, stem, dpi):
    folder.mkdir(parents=True, exist_ok=True)
    for extension in ('png', 'pdf', 'svg'):
        fig.savefig(folder / f'{stem}.{extension}', dpi=dpi, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def main(data_path=None, output_dir=None, dpi=600):
    data_path = Path(data_path) if data_path else BASE / 'dataset_draft' / 'metadata.csv'
    output_dir = Path(output_dir) if output_dir else BASE / 'figures'
    f4, f5 = output_dir / 'figure4', output_dir / 'figure5'
    df = pd.read_csv(data_path, encoding='utf-8-sig')
    ids = pd.to_numeric(df['participant_id'], errors='raise')
    if len(df) != 26 or ids.isna().any() or ids.duplicated().any() or set(ids) != set(range(1, 27)):
        raise ValueError('Expected exactly 26 unique participant IDs, 1–26.')
    df = df.assign(participant_id=ids.astype(int)).sort_values('participant_id')
    ids = df.participant_id.to_numpy()
    matrices = {}
    for time, col in [('Pre', PRE), ('Post', POST)]:
        choices = [split_items(v) for v in df[col]]
        matrices[time] = pd.DataFrame([{c: int(c in s) for c in CATEGORIES} for s in choices], index=ids)
    pre, post = matrices['Pre'], matrices['Post']
    counts = pd.DataFrame({'source': CATEGORIES, 'pre_count': pre.sum().values, 'post_count': post.sum().values})
    counts['pre_percent'] = counts.pre_count / len(df) * 100
    counts['post_percent'] = counts.post_count / len(df) * 100
    colors = dict(zip(CATEGORIES, sns.color_palette('husl', len(CATEGORIES))))
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
    # Figure 4: paired bars, consistent category colors and explicit time legend.
    fig, ax = plt.subplots(figsize=(11, 5.8))
    x = np.arange(len(CATEGORIES)); w = .36
    for i, c in enumerate(CATEGORIES):
        for offset, count, alpha in [(-w/2, counts.pre_count[i], PRE_ALPHA), (w/2, counts.post_count[i], POST_ALPHA)]:
            ax.bar(i+offset, count, w, color=colors[c], alpha=alpha, edgecolor=colors[c], linewidth=.7)
            ax.text(i+offset, count+.22, str(count), ha='center', va='bottom', fontsize=9)
    time_handles = [Patch(facecolor='0.3', alpha=PRE_ALPHA, label='Pre-intervention (left)'), Patch(facecolor='0.3', alpha=POST_ALPHA, label='Post-intervention (right)')]
    ax.legend(handles=time_handles, frameon=False, loc='upper right')
    ax.set_xticks(x, CATEGORIES, rotation=35, ha='right', fontsize=9)
    ax.set_ylabel('Number of participants (n = 26)')
    ax.set_ylim(0, max(counts.pre_count.max(), counts.post_count.max())+4)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_axisbelow(True); ax.grid(axis='y', alpha=.2)
    ax.spines[['top','right']].set_visible(False)
    ax.set_title('Reported stress-source options before and after art therapy')
    fig.tight_layout()
    save_figure(fig, f4, 'figure4_stress_sources', dpi)
    counts.to_csv(f4 / 'figure4_plot_data.csv', index=False)
    # Figure 5: participant-level paired stacked bars, including contradictory selections.
    fig, ax = plt.subplots(figsize=(14, 6))
    x = np.arange(len(ids)); w = .38
    rows = []
    for time, matrix, offset, alpha, marker in [('Pre',pre,-w/2,PRE_ALPHA,'x'),('Post',post,w/2,POST_ALPHA,'o')]:
        bottom = np.zeros(len(ids))
        for c in CATEGORIES:
            values = matrix[c].to_numpy()
            ax.bar(x+offset, values, w, bottom=bottom, color=colors[c], alpha=alpha, edgecolor='white', linewidth=.3)
            bottom += values
        flagged = (matrix[NO_STRESS].to_numpy()==1) & (bottom>1)
        ax.scatter((x+offset)[flagged], bottom[flagged]+.12, color='black', marker=marker, s=30, zorder=5)
        for i,pid in enumerate(ids):
            rows.append({'participant_id':pid,'time':time,**matrix.loc[pid].to_dict(),'n_reported_options':int(bottom[i]),'no_special_stress_with_other':bool(flagged[i])})
    ax.set_xticks(x, [f'{p:02d}' for p in ids], fontsize=9)
    ax.set_xlabel('Participant ID')
    ax.set_ylabel('Number of selected options')
    ax.set_ylim(0, max(pre.sum(axis=1).max(),post.sum(axis=1).max())+1)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.spines[['top','right']].set_visible(False)
    ax.set_title('Individual distribution of reported stress-source options')
    handles = [Patch(facecolor=colors[c],label=c) for c in CATEGORIES] + time_handles + [Line2D([],[],color='black',marker='x',linestyle='None',label='Pre: no special stress + other'),Line2D([],[],color='black',marker='o',linestyle='None',label='Post: no special stress + other')]
    ax.legend(handles=handles, loc='upper left',bbox_to_anchor=(1.01,1),frameon=False,fontsize=9)
    fig.tight_layout()
    save_figure(fig,f5,'figure5_individual_stress_sources',dpi)
    individual = pd.DataFrame(rows).sort_values(['participant_id','time'])
    individual.to_csv(f5/'figure5_plot_data.csv',index=False)
    manifest = {'input_file': 'dataset_draft/metadata.csv', 'sha256': hashlib.sha256(data_path.read_bytes()).hexdigest(), 'n':len(df), 'counting_rule':'One count per participant per distinct option per time point; no special stress retained as a response option', 'pre_alpha':PRE_ALPHA,'post_alpha':POST_ALPHA,'categories':CATEGORIES,'matplotlib':matplotlib.__version__,'pandas':pd.__version__,'numpy':np.__version__,'seaborn':sns.__version__,'png_dpi':dpi}
    for folder in (f4,f5):
        (folder/'analysis_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(counts[['source','pre_count','post_count']].to_string(index=False))
    print('\nCo-selection flags:')
    print(individual.groupby('time')['no_special_stress_with_other'].sum().to_string())
    print(f'PASS: {len(df)} paired participants; Figures 4 and 5 generated.')
    print(f'Output: {output_dir}')

if __name__ == '__main__':
    main()
