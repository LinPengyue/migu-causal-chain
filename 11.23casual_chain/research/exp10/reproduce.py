"""Reproduce Exp10 research metrics with the frozen Gold Events evaluator.

The identity-NMS wrapper is experimental, process-local and NOT production code.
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
    from causal_chain6 import strip_pipeline as sp, online_strip_engine as oe
    from causal_chain2 import timeline_highlights as th
    import eval_online_strip as online
    import eval_offline_strip as offline

    # Exp5-D3: preserve the original predicate, then require same terminal
    # event ID and event-ID set Jaccard >= 0.30. Missing IDs use legacy behavior.
    origscore, origred = sp.score_segment_chain4, th._same_chain_redundant

    def score(events, seg, **kw):
        s = origscore(events, seg, **kw)
        s.identity = tuple(str(e.get('event_id') or '') for e in events[seg.i0:seg.i1+1])
        return s

    def redundant(a, b, **kw):
        if not origred(a, b, **kw):
            return False
        x, y = getattr(a, 'identity', ()), getattr(b, 'identity', ())
        if not x or not y or not all(x) or not all(y):
            return True
        return x[-1] == y[-1] and len(set(x) & set(y)) / len(set(x) | set(y)) >= .30

    sp.score_segment_chain4 = oe.score_segment_chain4 = score
    th._same_chain_redundant = redundant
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
