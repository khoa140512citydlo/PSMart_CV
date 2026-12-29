"""Command line for the locked Policenta V3.1 comparison."""
from .evidence import (REGISTRY, NAMES, ARMS, key, start, read, verify)
import argparse
import json


def main():
    root = start()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('plan','status','control','develop','verify','show'))
    args=parser.parse_args()
    reg=root/REGISTRY
    if args.stage=='status':
        for f in sorted(reg.glob('*.json')):
            if f.name.startswith(('E','smoke_')):
                ptr=read(f)
                run=root/ptr['run']
                name=read(run/'configuration.json')['name']
                result=read(run/name/'selection.json')
                print(f.stem,'complete',result['training']['epochs_completed'],result['metrics']['map50_95'])
        for f in sorted(reg.glob('*.log'),key=lambda p:p.stat().st_mtime,reverse=True)[:1]:
            print(f.name, f.read_text(encoding='utf8', errors='replace')[-350:])
        return
    if args.stage=='show':
        print(json.dumps(read(reg/'plan.json'),ensure_ascii=False,indent=2))
        return
    if args.stage=='verify':
        from .evidence import locked, plan, by_key
        plan(root)
        locked(root)
        for f in reg.glob('*.json'):
            if f.name.startswith(('E','smoke_')):
                by_key(root,f.stem)
        verify(root, read(reg/'protected.json'))
        print('Historical evidence and all registered development runs verified')
        return
    import msvcrt
    from .study import control, develop, preregister
    with (reg/'gpu.lock').open('a+b') as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        {'plan':preregister,'control':control,'develop':develop}[args.stage](root)


if __name__=='__main__':
    main()
