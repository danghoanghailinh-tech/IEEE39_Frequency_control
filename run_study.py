"""Launch PSSE33 with its private Python 2.7 runtime and ASCII scratch paths."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import csv

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scenario', choices=['environment','flat','primary','gref_test','agc','agc4'])
    parser.add_argument('--integration-step',type=float,default=None)
    parser.add_argument('--output-name',default=None)
    args = parser.parse_args()
    runtime = ROOT / 'runtime' / 'python27' / 'python.exe'
    if not runtime.exists():
        raise SystemExit('Private Python 2.7 runtime is missing.')
    output_name=args.output_name or args.scenario
    if not output_name.isascii() or not output_name.replace('_','').isalnum():
        raise SystemExit('Output name must contain only ASCII letters, numbers or underscores.')
    target = ROOT / 'results' / output_name
    target.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='ieee39_psse33_'))
    if not str(scratch).isascii():
        raise SystemExit('PSSE33 requires an ASCII scratch directory for this runner.')
    shutil.copy2(ROOT / 'src' / 'psse33_worker.py', scratch / 'worker.py')
    if args.scenario != 'environment':
        source = ROOT / 'ref' / 'IEEE39' / 'IEEE39+RE_jconto'
        for name in ['IEEE39_v33.raw','IEEE39.dyr']:
            shutil.copy2(source / name, scratch / name)
        cfg = json.loads((ROOT / 'config' / 'study.json').read_text(encoding='utf-8'))
        if args.integration_step is not None:
            if args.integration_step<=0:
                raise SystemExit('Integration step must be positive.')
            cfg['integration_step_s']=args.integration_step
        for value,unit,name in [(cfg['sample_interval_s'],cfg['integration_step_s'],'CSV sampling'),
                                (cfg['event_time_s'],cfg['sample_interval_s'],'load event')]:
            if abs(value/unit-round(value/unit))>1e-7:
                raise SystemExit(name+' must align with the configured time grid.')
        section = 'BUS'
        cfg['loads'] = []
        cfg['machines'] = []
        for line in (source / 'IEEE39_v33.raw').read_text().splitlines():
            if 'BEGIN LOAD DATA' in line:
                section = 'LOAD'; continue
            if 'BEGIN GENERATOR DATA' in line:
                section = 'GENERATOR'; continue
            if line.lstrip().startswith('0 / END'):
                section = ''; continue
            if section not in ('LOAD','GENERATOR') or not line.strip():
                continue
            row = next(csv.reader([line],skipinitialspace=True))
            if section == 'LOAD' and int(row[2]) == 1:
                cfg['loads'].append({'bus':int(row[0]),'id':row[1].strip(" '"),'p_mw':float(row[5])})
            elif section == 'GENERATOR':
                cfg['machines'].append({'bus':int(row[0]),'id':row[1].strip(" '"),
                    'mbase_mva':float(row[8]),'p_mw':float(row[2]),'pt_mw':float(row[16])})
        (scratch / 'study.json').write_text(json.dumps(cfg,indent=2),encoding='ascii')
    # Python 2.7 itself cannot discover Lib reliably from this Unicode project path.
    scratch_runtime = scratch / 'python27'
    shutil.copytree(runtime.parent, scratch_runtime,
        ignore=shutil.ignore_patterns('*.msi', 'Doc', 'Tools', 'include', 'libs', 'tcl'))
    command = [str(scratch_runtime / 'python.exe'), '-u', str(scratch / 'worker.py'), args.scenario]
    environment = os.environ.copy()
    environment['PYTHONHOME'] = str(scratch_runtime)
    environment.pop('PYTHONPATH', None)
    try:
        with (target / 'console.log').open('w', encoding='utf-8') as log:
            completed = subprocess.run(command, cwd=scratch, env=environment, stdout=log,
                stderr=subprocess.STDOUT, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        metadata = {'scenario':args.scenario, 'returncode':completed.returncode,
                    'scratch':str(scratch), 'runtime':str(runtime)}
    except subprocess.TimeoutExpired:
        metadata = {'scenario':args.scenario, 'returncode':None, 'status':'timeout', 'scratch':str(scratch)}
    for path in scratch.iterdir():
        if path.is_file() and path.name not in ('worker.py','worker.pyc'):
            shutil.copy2(path, target / path.name)
    if metadata['returncode'] == 0:
        resolved_scratch=scratch.resolve()
        if resolved_scratch.parent == Path(tempfile.gettempdir()).resolve() and resolved_scratch.name.startswith('ieee39_psse33_'):
            shutil.rmtree(resolved_scratch)
            metadata['scratch_retained']=False
    (target / 'launch.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(json.dumps(metadata,ensure_ascii=False,indent=2))
    print((target / 'console.log').read_text(encoding='utf-8',errors='replace')[-4500:])
    return 0 if metadata['returncode'] == 0 else 1

if __name__ == '__main__':
    raise SystemExit(main())
