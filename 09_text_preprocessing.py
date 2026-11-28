"""Deterministic preprocessing of English open-ended feedback for Figures 6–7."""
from pathlib import Path
import hashlib
import json
import platform
import re
import unicodedata
from collections import Counter
import pandas as pd

BASE = Path(__file__).resolve().parent
QUESTIONS = ['G1_experience_summary', 'G2_participation_willingness']
# Fixed project-specific list of grammatical function words; negations are retained.
STOPWORDS = frozenset('''a an the and or but if as at by for from in into of on onto to with without about over under through between during before after is am are was were be been being have has had having do does did doing i me my we us our you your he him his she her it its they them their this that these those which who whom whose what when where how will would shall should can could may might must very really so too also just there here then than such'''.split()) | frozenset(["i'm", "it's", "we're", "you're", "they're", "that's", "i've", "we've", "i'll", "we'll", "i'd"])
TOKEN_PATTERN = r"[a-z]+(?:'[a-z]+)*"

def tokenize(text):
    normalized = unicodedata.normalize('NFKC', text).lower().replace('’', "'").replace('‘', "'")
    tokens = re.findall(TOKEN_PATTERN, normalized)
    return tokens, [token for token in tokens if token not in STOPWORDS]

def main(input_path=None, output_dir=None):
    source = Path(input_path) if input_path else BASE / 'dataset_draft' / 'open_feedback.csv'
    out = Path(output_dir) if output_dir else BASE / 'text_preprocessing_results'
    df = pd.read_csv(source, encoding='utf-8-sig', keep_default_na=False)
    required = ['participant_id'] + QUESTIONS
    if not set(required).issubset(df.columns):
        raise ValueError(f'Missing columns: {set(required)-set(df.columns)}')
    ids = pd.to_numeric(df.participant_id, errors='raise')
    if len(df) != 26 or sorted(ids.tolist()) != list(range(1,27)):
        raise ValueError('Expected exactly one record for each participant ID 1–26.')
    df = df.assign(participant_id=ids.astype(int)).sort_values('participant_id')
    records, counts, summary = [], [], []
    for question, col in zip(['G1','G2'], QUESTIONS):
        for row in df[['participant_id', col]].itertuples(index=False, name=None):
            pid, text = row
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f'Empty response: {question}, participant {pid}')
            raw, filtered = tokenize(text)
            records.append(dict(participant_id=pid, question=question, tokens_before_json=json.dumps(raw), tokens_after_json=json.dumps(filtered), n_before=len(raw), n_after=len(filtered)))
            for word, count in sorted(Counter(filtered).items()):
                counts.append(dict(participant_id=pid, question=question, word=word, count=count))
        subset = [r for r in records if r['question']==question]
        summary.append(dict(question=question, n_responses=len(subset), tokens_before=sum(r['n_before'] for r in subset), tokens_after=sum(r['n_after'] for r in subset), empty_after_filter=sum(r['n_after']==0 for r in subset)))
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(out/'participant_tokens.csv', index=False, encoding='utf-8')
    pd.DataFrame(counts, columns=['participant_id','question','word','count']).to_csv(out/'participant_word_counts.csv', index=False, encoding='utf-8')
    pd.DataFrame(summary).to_csv(out/'preprocessing_summary.csv', index=False, encoding='utf-8')
    (out/'stopwords.txt').write_text('\n'.join(sorted(STOPWORDS))+'\n', encoding='utf-8')
    manifest = dict(input_file=source.name, input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), python=platform.python_version(), pandas=pd.__version__, normalization='Unicode NFKC; lowercase; curly apostrophes to ASCII', token_pattern=TOKEN_PATTERN, stopwords=sorted(STOPWORDS), stemming=False, lemmatization=False, synonym_merging=False, spelling_correction=False, negations_retained=True, n_participants=26)
    (out/'analysis_manifest.json').write_text(json.dumps(manifest, indent=2),encoding='utf-8')
    print(pd.DataFrame(summary).to_string(index=False))
    for q in ['G1','G2']:
        c=Counter()
        for r in counts:
            if r['question']==q: c[r['word']]+=r['count']
        print(q, sorted(c.items(), key=lambda x:(-x[1],x[0]))[:10])
    print('PASS: 26 participants; 52 responses preprocessed.')
    print(f'Reports: {out}')

if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path)
    args=parser.parse_args()
    main(args.input,args.output)
