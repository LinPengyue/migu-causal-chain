"""生产路径集锦构建：直接调用 causal_chain8，不读 gold/评测真值。

与 `eval_common.build_highlight_clips` 同源（select_moments → classify → refine → assemble），
但本模块不依赖 eval/，也不接触任何 gold/label 字段。

相对 `causal_chain8.build_highlights.run_build_highlights`：
- run_build_highlights 从 timeline 文件加载（可含 ground_truth_chains 仅用于 stats，不参与选片分类）
- 本函数吃内存 events 列表，跳过文件 IO / GT 匹配，适合 HTTP end 路径
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple


def build_highlight_clips_from_events(
    events: Sequence[Dict[str, Any]],
    *,
    match_id: str,
    profile: Dict[str, Any],
    model=None,
    processor=None,
    device: str = "cpu",
    max_new_tokens: int = 512,
    drop_t2: bool = False,
) -> Tuple[List[Any], Dict[str, Any]]:
    from causal_chain8.assemble_reel import assemble_reel
    from causal_chain8.build_highlights import _moment_to_candidate
    from causal_chain8.refine import build_refined_chain, classify_candidate_chain4
    from causal_chain8.select_moments import select_moments

    evs = [dict(e) for e in events]
    if not evs:
        return [], {"moments_selected": 0, "clips_final": 0}

    moments, select_stats = select_moments(evs)
    if drop_t2:
        moments = [m for m in moments if m.tier != "T2"]
        select_stats = dict(select_stats)
        select_stats["drop_t2"] = True

    built: List[Any] = []
    fast_n = 0
    for i, moment in enumerate(moments):
        cand = _moment_to_candidate(evs, moment, idx=i)
        tid, conf, margin, fast_path, _tr = classify_candidate_chain4(
            model,
            processor,
            evs,
            cand,
            profile=profile,
            device=device,
            max_new_tokens=max_new_tokens,
            match_id=match_id,
        )
        if fast_path:
            fast_n += 1
        chain = build_refined_chain(
            clip_id=f"clip{i:02d}",
            events=evs,
            candidate=cand,
            template_id=tid,
            confidence=conf,
            margin=margin,
            fast_path=fast_path,
            profile=profile,
            model=model,
            processor=processor,
            device=device,
            use_llm_narrative=False,
        )
        # clip_id 仅算法内部编号；对外 callback 必须用业务 clipId（adapters 负责）
        chain.t0_ms = moment.t0_ms
        chain.t1_ms = moment.t1_ms
        chain.validation = dict(chain.validation or {})
        chain.validation["selection"] = moment.to_dict()
        built.append(chain)

    final = assemble_reel(built)
    for j, c in enumerate(final):
        c.clip_id = f"clip{j:02d}"
    stats = {
        "moments_selected": len(moments),
        "clips_final": len(final),
        "fast_path": fast_n,
        "select": select_stats,
        "source": "api.highlight_build → causal_chain8 (no gold)",
    }
    return final, stats


def build_exp11_highlight_clips_from_events(events, *, match_id, profile):
    """A10 post-match only; recompute offline Exp10 from the entire event stream."""
    from causal_chain8.exp11.pipeline import offline_strips, fuse, to_chain, merge_material_spans
    evs = [dict(e) for e in events]
    if profile.get('llm', {}).get('enabled'):
        raise ValueError('Exp11 only supports rule inference')
    if not evs:
        return [], {'source': 'exp11_a10', 'clips_final': 0}
    base, stats = build_highlight_clips_from_events(evs, match_id=match_id, profile=profile, drop_t2=True)
    strips = offline_strips(evs, match_id)
    phase = [e.get('video_context', {}).get('broadcast_phase') if isinstance(e.get('video_context'), dict) else None for e in evs]
    if not any(ph in ('LIVE', 'REPLAY') for ph in phase):
        phase = None
    ps = fuse(evs, [c.to_dict() for c in base], strips, profile, phase)
    return [to_chain(p) for p in ps], {**stats, 'source': 'exp11_a10', 'clips_final': len(ps),
        'offline_strip_count': len(strips), 'phase_available': phase is not None,
        'material_spans_diagnostic': merge_material_spans(ps)}
