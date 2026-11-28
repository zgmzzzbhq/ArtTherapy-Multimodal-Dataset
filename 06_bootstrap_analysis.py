"""Participant-level paired percentile bootstrap of mean score changes."""
import argparse
import hashlib
import platform
from pathlib import Path
import numpy as np
import pandas as pd

CORE = {'GAD-7': ('GAD7_score', 21), 'PHQ-9': ('PHQ9_score', 27),
        'Adapted WHO-5': ('WHO5_score', 100),
        'PSS-based questionnaire': ('PSS10_score', 40)}
N_BOOT = 10000
SEED = 42


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--metadata', type=Path)
    args = parser.parse_args()
    source = args.metadata or args.base / 'dataset_draft' / 'metadata.csv'
    df = pd.read_csv(source, encoding='utf-8-sig')
    if len(df) != 26 or df.participant_id.duplicated().any() or set(df.participant_id) != set(range(1, 27)):
        raise ValueError('Expected 26 unique participant IDs (1–26).')
    df = df.sort_values('participant_id')
    n = len(df)
    # Reuse participant indices across indicators, preserving their joint structure.
    rng = np.random.default_rng(SEED)
    indices = rng.integers(0, n, size=(N_BOOT, n))
    rows = []
    for name, (suffix, upper) in CORE.items():
        pre = pd.to_numeric(df['pre_'+suffix], errors='raise').to_numpy(float)
        post = pd.to_numeric(df['aft_'+suffix], errors='raise').to_numpy(float)
        if not all(np.isfinite(x).all() and ((x >= 0) & (x <= upper)).all() for x in (pre, post)):
            raise ValueError(f'Missing or out-of-range scores: {name}')
        differences = np.round(post - pre, 8)
        estimates = differences[indices].mean(axis=1)
        lower, upper_ci = np.quantile(estimates, [.025, .975], method='linear')
        rows.append(dict(indicator=name, n=n, mean_change=differences.mean(),
                         bootstrap_se=estimates.std(ddof=1), ci95_lower=lower,
                         ci95_upper=upper_ci, includes_zero=bool(lower <= 0 <= upper_ci)))
    result = pd.DataFrame(rows)
    out = args.base / 'bootstrap_results'
    out.mkdir(parents=True, exist_ok=True)
    result.to_csv(out/'bootstrap_confidence_intervals.csv', index=False, encoding='utf-8-sig', float_format='%.10g')
    manifest = dict(source_file=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    n=n, iterations=N_BOOT, seed=SEED, rng='numpy.default_rng (PCG64)',
                    unit='participant paired record', difference='post minus pre',
                    statistic='mean paired difference', confidence_level=.95,
                    interval='unadjusted percentile; linear quantile interpolation',
                    python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__)
    pd.DataFrame([manifest]).to_csv(out/'analysis_manifest.csv', index=False, encoding='utf-8-sig')
    print(result.to_string(index=False, float_format=lambda x: f'{x:.6f}'))
    print(f'PASS: {n} paired participants; {N_BOOT} bootstrap iterations; seed={SEED}')
    print('Reports:', out)


if __name__ == '__main__':
    main()
