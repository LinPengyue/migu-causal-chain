"""FanEdit v1.2.1 evaluation addendum: full coverage and response validity.
The frozen story evaluator is unchanged. Invalid model outputs contribute no
predictions; missing/infrastructure-blocked attempts cannot produce a full score.
"""
import math

VALID = 'VALID_RESPONSE'
INVALID = 'INVALID_RESPONSE'


def aggregate(expected_ids, receipts, predictions):
    expected = set(expected_ids)
    if not expected or len(expected) != len(expected_ids):
        raise ValueError('empty or duplicate evaluation manifest')
    by_id = {}
    for r in receipts:
        mid = r['match_id']
        if mid not in expected or mid in by_id:
            raise ValueError('unknown or duplicate receipt')
        if r['status'] not in (VALID, INVALID):
            raise ValueError('unresolved attempt; full score blocked')
        by_id[mid] = r
    if set(by_id) != expected:
        raise ValueError('incomplete coverage; full score blocked')
    for p in predictions:
        if p['match_id'] not in expected or by_id[p['match_id']]['status'] != VALID:
            raise ValueError('prediction from invalid or unknown attempt')
    n = len(expected)
    valid = sum(r['status'] == VALID for r in receipts)
    def mean(key):
        vals = [r.get(key) for r in receipts]
        if not all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in vals):
            return None
        return sum(vals) / n
    return {'protocol': 'fanedit-response-validity-v1', 'expected_matches': n,
            'completed_matches': n, 'valid_responses': valid,
            'invalid_responses': n-valid, 'valid_response_rate': valid/n,
            'time_sec_per_match': mean('elapsed_sec'),
            'api_cost_usd_per_match': mean('api_cost_usd')}
