"""Unit tests for Exp5-D3 identity NMS (source-integrated, default-off)."""
from __future__ import annotations

import pathlib
import sys
import unittest

base = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(base / "algo"))

from causal_chain2.timeline_highlights import (  # noqa: E402
    ScoredSegment,
    _same_chain_redundant,
    post_score_candidate_nms,
)
from causal_chain6.strip_pipeline import score_segment_chain4  # noqa: E402
from causal_chain2.segmentation_geom import GeoSegment  # noqa: E402
from causal_chain6.config import load_profile  # noqa: E402


def _seg(
    *,
    tid: str = "shot_save_chain",
    t0: int = 0,
    t1: int = 1000,
    types: list | None = None,
    score: float = 0.9,
    identity: tuple | None = None,
) -> ScoredSegment:
    types = types or ["shot", "keeper_save"]
    return ScoredSegment(
        t0_ms=t0,
        t1_ms=t1,
        i0=0,
        i1=len(types) - 1,
        event_types=list(types),
        source="anchor",
        pred_chain_template_id=tid,
        pred_chain_label_zh=tid,
        prob_top1=score,
        prob_top2=0.1,
        margin=0.5,
        identity=identity,
    )


class IdentityNmsD3Tests(unittest.TestCase):
    def test_same_terminal_id_suppresses(self):
        a = _seg(identity=("e1", "e2", "e3"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=("e1", "e9", "e3"), score=0.8)
        self.assertTrue(
            _same_chain_redundant(
                a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=True
            )
        )

    def test_different_terminal_id_keeps_both(self):
        a = _seg(identity=("e1", "e2", "e3"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=("e1", "e2", "e4"), score=0.8)
        # legacy overlap would suppress; D3 blocks because terminal ID differs
        legacy = _same_chain_redundant(
            a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=False
        )
        d3 = _same_chain_redundant(
            a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=True
        )
        self.assertTrue(legacy)
        self.assertFalse(d3)

    def test_low_id_jaccard_keeps_both(self):
        a = _seg(identity=("a1", "a2", "t"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=("b1", "b2", "t"), score=0.8)
        # intersection {t} / union 5 = 0.2 < 0.30
        self.assertFalse(
            _same_chain_redundant(
                a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=True
            )
        )

    def test_missing_identity_keeps_legacy(self):
        a = _seg(identity=("e1", "e2", "e3"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=None, score=0.8)
        self.assertTrue(
            _same_chain_redundant(
                a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=True
            )
        )

    def test_incomplete_identity_keeps_legacy(self):
        a = _seg(identity=("e1", "", "e3"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=("e1", "e2", "e3"), score=0.8)
        self.assertTrue(
            _same_chain_redundant(
                a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=True
            )
        )

    def test_default_off_equivalence(self):
        a = _seg(identity=("e1", "e2", "e4"), score=0.95)
        b = _seg(t0=100, t1=1100, identity=("e1", "e2", "e3"), score=0.8)
        off = _same_chain_redundant(
            a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60, identity_nms_d3=False
        )
        default = _same_chain_redundant(
            a, b, cat_lookup={}, iou_thresh=0.65, event_jaccard_thresh=0.60
        )
        self.assertEqual(off, default)

    def test_nms_preserves_distinct_terminals(self):
        high = _seg(identity=("e1", "e2", "t1"), score=0.95)
        low = _seg(t0=100, t1=1100, identity=("e1", "e2", "t2"), score=0.8)
        kept_off = post_score_candidate_nms([high, low], identity_nms_d3=False)
        kept_on = post_score_candidate_nms([high, low], identity_nms_d3=True)
        self.assertEqual(len(kept_off), 1)
        self.assertEqual(len(kept_on), 2)

    def test_score_attaches_full_window_identity_not_truncated(self):
        # 6 events; max_events=3 would truncate classify input, but identity uses full window.
        events = [
            {"t_ms": i * 1000, "type": t, "event_id": f"id{i}", "order": i}
            for i, t in enumerate(
                ["pass", "pass", "pass", "shot", "keeper_save", "pass"]
            )
        ]
        seg = GeoSegment(
            t0_ms=0,
            t1_ms=5000,
            i0=0,
            i1=5,
            types=[e["type"] for e in events],
            source="anchor",
            anchor_i=3,
        )
        profile = load_profile("production")
        scored = score_segment_chain4(
            events, seg, profile=profile, match_id="t", max_events=3
        )
        self.assertEqual(scored.identity, tuple(f"id{i}" for i in range(6)))
        self.assertEqual(len(scored.identity), 6)

    def test_production_profile_default_off(self):
        profile = load_profile("production")
        self.assertFalse(bool((profile.get("strip") or {}).get("identity_nms_d3", False)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
