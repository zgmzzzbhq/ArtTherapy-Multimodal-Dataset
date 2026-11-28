"""Participant-level word frequencies, coverage and percentile bootstrap CIs."""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
N = 26
N_BOOT = 10000
SEED = 42


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    args = parser.parse_args()
    source = args.base / 'text_preprocessing_results'
    counts_path = source / 'participant_word_counts.csv'
    summary_path = source / 'preprocessing_summary.csv'
    df = pd.read_csv(counts_path, encoding='utf-8-sig', keep_default_na=False)
    summary = pd.read_csv(summary_path, encoding='utf-8-sig').set_index('question')
    if not {'participant_id', 'question', 'word', 'count'}.issubset(df.columns):
        raise ValueError('Missing word-count columns.')
    for col in ['participant_id', 'count']:
        values = pd.to_numeric(df[col], errors='raise').to_numpy(float)
        if not np.isfinite(values).all() or not (values == np.floor(values)).all():
            raise ValueError(f'Invalid integer values in {col}.')
        df[col] = values.astype(int)
    if set(df.question) != {'G1', 'G2'} or set(summary.index) != {'G1', 'G2'} or not summary.index.is_unique:
        raise ValueError('Expected G1 and G2.')
    if not df.participant_id.between(1, N).all() or not (df['count'] > 0).all():
        raise ValueError('Invalid participant ID or word count.')
    if df.word.str.strip().eq('').any() or df.duplicated(['participant_id', 'question', 'word']).any():
        raise ValueError('Empty word or duplicate word-count row.')
    # Reuse participant resampling indices across both questions and all words.
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, N, size=(N_BOOT, N))
    weights = np.stack([np.bincount(i, minlength=N) for i in indices])
    rows = []
    for question in ['G1', 'G2']:
        sub = df[df.question == question]
        s = summary.loc[question]
        if s.n_responses != N or sub['count'].sum() != s.tokens_after or N-sub.participant_id.nunique() != s.empty_after_filter:
            raise ValueError(f'Preprocessing summary mismatch: {question}')
        # Absent words have count zero, including in empty filtered responses.
        matrix = sub.pivot(index='participant_id', columns='word', values='count').reindex(range(1, N+1)).fillna(0).astype(int)
        observed = matrix.to_numpy()
        boot = weights @ observed
        lo, hi = np.quantile(boot, [.025, .975], axis=0, method='linear')
        for j, word in enumerate(matrix.columns):
            coverage = int((observed[:, j] > 0).sum())
            rows.append(dict(question=question, word=word, count=int(observed[:, j].sum()), n_participants=N,
                             participant_count=coverage, participant_percentage=100*coverage/N,
                             bootstrap_se=boot[:, j].std(ddof=1), ci95_lower=lo[j], ci95_upper=hi[j]))
    result = pd.DataFrame(rows).sort_values(['question', 'count', 'word'], ascending=[True, False, True]).reset_index(drop=True)
    result['rank'] = result.groupby('question').cumcount()+1
    top = result[result['rank'] <= 15].copy()
    out = args.base / 'word_frequency_results'
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out/'word_frequency_statistics.csv', index=False, encoding='utf-8', float_format='%.10g')
    top.to_csv(out/'top15_word_frequency.csv', index=False, encoding='utf-8', float_format='%.10g')
    manifest = dict(inputs={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [counts_path, summary_path]},
                    n_participants=N, iterations=N_BOOT, seed=SEED, rng='numpy.default_rng (PCG64)',
                    resampling_unit='participant', statistic='total occurrences in a resample of 26 participants',
                    confidence_level=.95, interval='unadjusted percentile, linear interpolation',
                    absent_word_count=0, shared_indices=True, ranking='count descending, word ascending',
                    python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__)
    (out/'analysis_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(top[['question','word','count','participant_count','participant_percentage','ci95_lower','ci95_upper']].to_string(index=False, float_format=lambda x:f'{x:.2f}'))
    print(f'PASS: {N} participants; {N_BOOT} bootstrap iterations; seed={SEED}; {len(result)} question-word pairs.')
    print('Reports:', out)


if __name__ == '__main__':
    main()
