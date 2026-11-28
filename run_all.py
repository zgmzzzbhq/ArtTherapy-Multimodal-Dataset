"""Run the art-therapy dataset analysis using the current Python interpreter."""
import argparse
import importlib.metadata
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    '01_data_validation.py', '02_questionnaire_scoring.py',
    '03_dataset_construction.py', '04_descriptive_statistics.py',
    '05_paired_statistical_analysis.py', '06_bootstrap_analysis.py',
    '07_radar_visualization.py', '08_stress_source_analysis.py',
    '09_text_preprocessing.py', '10_word_frequency_analysis.py',
    '11_wordcloud_visualization.py',
]
PACKAGES = ['numpy','pandas','scipy','matplotlib','openpyxl','seaborn','wordcloud','pillow']

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['public','full'], default='public')
    parser.add_argument('--versions', action='store_true', help='Record installed dependency versions only.')
    args = parser.parse_args()
    if args.versions:
        versions = '\n'.join(f'{p}=={importlib.metadata.version(p)}' for p in PACKAGES)
        (ROOT/'requirements_local.txt').write_text(versions+'\n', encoding='utf-8')
        print(sys.version, '\n'+versions)
        return
    scripts = SCRIPTS if args.mode == 'full' else SCRIPTS[3:]
    required = [ROOT/s for s in scripts]
    if args.mode == 'public':
        required += [ROOT/'dataset_draft'/f for f in ['metadata.csv','open_feedback.csv']]
    else:
        required += [ROOT/'feedback_translations.csv']
        for pattern in ['*测前卷*.xlsx','*测后卷*.xlsx']:
            matches = [p for p in ROOT.glob(pattern) if not p.name.startswith('~$')]
            if len(matches) != 1:
                parser.error(f'Expected exactly one input matching {pattern}; found {len(matches)}')
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        parser.error('Missing files:\n'+'\n'.join(missing))
    for p in PACKAGES:
        importlib.metadata.version(p)
    env = dict(os.environ, MPLBACKEND='Agg', PYTHONIOENCODING='utf-8')
    for i, script in enumerate(scripts, 1):
        print(f'[{i}/{len(scripts)}] {script}', flush=True)
        result = subprocess.run([sys.executable, str(ROOT/script)], cwd=ROOT, env=env)
        if result.returncode:
            print(f'FAIL: {script} (exit {result.returncode}); remaining steps skipped.', file=sys.stderr)
            return result.returncode or 1
    print(f'PASS: {len(scripts)} scripts completed in {args.mode} mode.')
    print('Review demographic conflicts and privacy before publication. PASS is not release approval.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
