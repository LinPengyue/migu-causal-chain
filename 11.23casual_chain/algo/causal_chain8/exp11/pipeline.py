"""Frozen A10 offline inference. Input is the complete received event stream.
No gold, eval imports, cached predictions or match-specific decisions.
"""
from causal_chain6.config import load_profile
from causal_chain6.strip_pipeline import run_strip_highlights_events
from causal_chain8.schema.rules import RulesContext
from causal_chain8.highlight_schema import HighlightChain, ChainEvent, ChainEdge
from . import a5, a7, a9, a10


def offline_strips(events, match_id):
    if not events:
        return []
    profile = load_profile('exp10_offline')
    profile['llm']['enabled'] = False
    s = profile['strip']
    out = run_strip_highlights_events(
        events=events, match_id=match_id[:32], profile=profile,
        model=None, processor=None, device='cpu', max_new_tokens=512,
        pre_ms=int(s['pre_ms']), post_ms=int(s['post_ms']),
        window_ms=int(s['window_ms']), step_ms=int(s['step_ms']),
        min_margin=float(s['min_margin']), min_prob_top1=0.0,
        iou_dedupe_thresh=float(s['iou_dedupe']), iou_recall_thresh=float(s['iou_recall']),
        max_events=int(s['max_events']), use_sliding_recall=True,
        template_whitelist=None, sliding_merge_mode=str(s['sliding_merge_mode']),
        sliding_post_nms=str(s['sliding_post_nms']),
    )
    return list(out.get('clips') or [])


def fuse(events, base, strips, profile, phase=None):
    if phase is not None and len(phase) != len(events):
        raise ValueError('phase length must match events')
    ctx = RulesContext.from_profile(profile)
    base = [a5.refine(events, p, strips, profile, 'guard_strip_expand_safe') for p in base]
    ps = a7.select(events, base, strips, profile, 'all_repair_prefix8s_t1')
    out = []
    for p in ps:
        allowed = None
        if phase is not None:
            a = a10.a6.anchor(p['events'])
            if a:
                ai = p['events'][a[1]]['global_index']
                allowed = {i for i, ph in enumerate(phase) if ph == phase[ai] and ph in ('LIVE', 'REPLAY')}
            else:
                allowed = set()
        q = a9.repair(events, p, ctx, allowed)
        out.append(a10.revise(events, q, ctx, 'trim_suffix', phase))
    return out


def to_chain(p):
    return HighlightChain(clip_id=p['clip_id'], chain_template_id=p['chain_template_id'],
        chain_label_zh=p['chain_label_zh'], chain_category=p['chain_category'],
        t0_ms=p['t0_ms'], t1_ms=p['t1_ms'], anchor_type=p['anchor_event']['type'],
        anchor_t_ms=p['anchor_event']['t_ms'], events=[ChainEvent(**e) for e in p['events']],
        context_events=[ChainEvent(**e) for e in p['context_events']],
        edges=[ChainEdge(**e) for e in p['edges']], narrative_zh=p['narrative_zh'],
        confidence=p['confidence'], margin=p['margin'], fast_path=p['fast_path'], validation=p['validation'])


def merge_material_spans(clips):
    """Playback interval union for diagnostics only; not a change to Type 5 contract."""
    spans = []
    for p in sorted(clips, key=lambda p: (p['t0_ms'], p['t1_ms'])):
        if spans and p['t0_ms'] <= spans[-1]['end_ms']:
            spans[-1]['end_ms'] = max(spans[-1]['end_ms'], p['t1_ms'])
            spans[-1]['clip_ids'].append(p['clip_id'])
        else:
            spans.append({'start_ms': p['t0_ms'], 'end_ms': p['t1_ms'], 'clip_ids': [p['clip_id']]})
    return spans
