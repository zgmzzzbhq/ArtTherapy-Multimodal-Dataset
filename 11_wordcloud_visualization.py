"""Reproduce Figures 6 and 7 from the word statistics generated in step 10."""
from pathlib import Path
import hashlib
import json
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import wordcloud
from wordcloud import WordCloud

BASE = Path(__file__).resolve().parent
REQUIRED = ['question','word','count','n_participants','participant_count','participant_percentage','ci95_lower','ci95_upper','rank']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-dir', type=Path, default=BASE)
    parser.add_argument('--dpi', type=int, default=600)
    args = parser.parse_args()
    base = args.base_dir.resolve()
    source = base / 'word_frequency_results' / 'word_frequency_statistics.csv'
    top_source = source.with_name('top15_word_frequency.csv')
    full = pd.read_csv(source, keep_default_na=False)
    top = pd.read_csv(top_source, keep_default_na=False)
    for df in (full, top):
        if not set(REQUIRED).issubset(df.columns):
            raise ValueError('Missing required word statistics columns')
        if df.duplicated(['question','word']).any() or set(df.question) != {'G1','G2'}:
            raise ValueError('Unexpected question or duplicate word')
        if not (df.n_participants.eq(26).all() and df['count'].gt(0).all() and df.participant_count.between(1,26).all() and (df.participant_count <= df['count']).all()):
            raise ValueError('Invalid participant or word counts')
        if not np.allclose(df.participant_percentage, df.participant_count / 26 * 100, atol=0.005):
            raise ValueError('Invalid participant percentages')
        if not ((df.ci95_lower >= 0) & (df.ci95_lower <= df.ci95_upper)).all():
            raise ValueError('Invalid confidence intervals')
    expected = full.sort_values(['question','rank']).groupby('question').head(15).reset_index(drop=True)
    actual = top.sort_values(['question','rank']).reset_index(drop=True)
    pd.testing.assert_frame_equal(expected[REQUIRED], actual[REQUIRED], check_dtype=False)
    matplotlib.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
    font = font_manager.findfont('DejaVu Sans')
    for q, number, title in [('G1',6,'Art-therapy experience'),('G2',7,'Participation willingness')]:
        all_words = full[full.question.eq(q)].sort_values('rank')
        selected = actual[actual.question.eq(q)].copy()
        frequencies = dict(zip(all_words.word, all_words['count']))
        cloud = WordCloud(font_path=font, background_color='white', width=1200,height=800,random_state=42,collocations=False,max_words=len(frequencies),prefer_horizontal=0.9).generate_from_frequencies(frequencies)
        fig, (ax0, ax) = plt.subplots(1,2,figsize=(13,6.8 if q=='G1' else 5.8),gridspec_kw={'width_ratios':[1,1.45]})
        ax0.imshow(cloud,interpolation='bilinear'); ax0.axis('off'); ax0.set_title(f'{q}: {title} — word cloud',fontsize=12)
        y=np.arange(len(selected)); counts=selected['count'].to_numpy(); lo=selected.ci95_lower.to_numpy(); hi=selected.ci95_upper.to_numpy()
        ax.barh(y,counts,color='#4e79a7',height=.60,zorder=2)
        # Draw interval endpoints directly (also supports intervals not containing the estimate).
        ax.hlines(y,lo,hi,color='#222222',linewidth=1.2,zorder=3)
        ax.vlines(lo,y-.12,y+.12,color='#222222',linewidth=1.2,zorder=3)
        ax.vlines(hi,y-.12,y+.12,color='#222222',linewidth=1.2,zorder=3)
        ax.set_yticks(y,selected.word); ax.invert_yaxis()
        xmax=max(float(hi.max()),float(counts.max()))
        ax.set_xlim(0,xmax*1.10); ax.set_xlabel('Total word occurrences', labelpad=6); ax.set_title(f'{q}: {len(selected)} most frequent words',fontsize=12)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True)); ax.grid(axis='x',alpha=.18,zorder=0)
        for i, row in enumerate(selected.itertuples(index=False)):
            ax.text(1.03,i,f'{row.count:g}  |  {row.participant_count}/26 ({row.participant_percentage:.2f}%)',transform=ax.get_yaxis_transform(),va='center',fontsize=9,clip_on=False)
        ax.text(1.03,1.015,'Count | Participants (%)',transform=ax.transAxes,fontsize=9,ha='left',va='bottom')
        fig.subplots_adjust(left=.025,right=.79,bottom=.20 if q=='G2' else .17,top=.88,wspace=.32)
        fig.text(.5,.025,'Bars: observed counts; black intervals: 95% participant-level percentile bootstrap CIs.\nCoverage: participants using the word at least once (n = 26). Intervals are unadjusted.',ha='center',va='bottom',fontsize=9)
        out=base/'figures'/f'figure{number}'; out.mkdir(parents=True,exist_ok=True)
        stem=f'figure{number}_{q.lower()}_wordcloud_frequency'
        for ext in ('png','pdf','svg'):
            fig.savefig(out/f'{stem}.{ext}',dpi=args.dpi,bbox_inches='tight',facecolor='white')
        plt.close(fig)
        all_words.to_csv(out/f'figure{number}_wordcloud_data.csv',index=False)
        selected.to_csv(out/f'figure{number}_plot_data.csv',index=False)
        manifest={'question':q,'input':str(source.relative_to(base)),'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'top_input_sha256':hashlib.sha256(top_source.read_bytes()).hexdigest(),'wordcloud_seed':42,'n_participants':26,'word_count':len(all_words),'displayed_words':len(selected),'dpi':args.dpi,'matplotlib':matplotlib.__version__,'wordcloud':wordcloud.__version__,'pandas':pd.__version__,'numpy':np.__version__,'font':'DejaVu Sans','intervals':'Imported from step 10; not recalculated'}
        (out/'analysis_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        print(f'{q}: {len(all_words)} unique words; {len(selected)} displayed; {int(all_words["count"].sum())} occurrences')
    print('PASS: Figures 6 and 7 generated.')
    print(f'Output: {base / "figures"}')

if __name__=='__main__':
    main()
