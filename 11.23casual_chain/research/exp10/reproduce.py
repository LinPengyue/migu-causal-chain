"""Reproduce Exp10 research metrics with the frozen Gold Events evaluator.

Identity NMS (Exp5-D3) is sourced via strip.identity_nms_d3 in online.json;
no process-local monkeypatch.
"""
import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dataset', choices=['fanedit', 'delivery'])
    ap.add_argument('mode', choices=['online', 'offline'])
    ap.add_argument('--data-root', type=pathlib.Path, default=ROOT)
    ap.add_argument('--out', type=pathlib.Path, required=True)
    args = ap.parse_args()
    sys.path[:0] = [str(ROOT / 'algo'), str(ROOT / 'eval')]
    import eval_common as ec
    import eval_online_strip as online
    import eval_offline_strip as offline

    ec.DATA = args.data_root / ('datasets_fanedit' if args.dataset == 'fanedit' else 'datasets')
    ev = online if args.mode == 'online' else offline
    ev._ROOT = args.data_root
    # Fail explicitly if archive extraction mangled Unicode directory names.
    for match in ec.load_index()['matches']:
        if not (args.data_root / match['dir']).is_dir():
            raise FileNotFoundError(args.data_root / match['dir'])
    if args.mode == 'online':
        replay = ev.online_replay

        def checked_replay(*a, **kw):
            result = replay(*a, **kw)
            assert all(all(p['t1_ms'] <= t for p in ps) for t, ps in result)
            return result

        ev.online_replay = checked_replay
    source = '--stream-source' if args.mode == 'online' else '--event-source'
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = ev.main(['--profile', str(HERE / (args.mode + '.json')), source, 'gold_events', '--out', str(args.out)])
    expected = {'fanedit': (99, 715), 'delivery': (63, 437)}[args.dataset]
    assert (report['n_matches'], report['total_gold']) == expected, report
    return report


if __name__ == '__main__':
    main()
