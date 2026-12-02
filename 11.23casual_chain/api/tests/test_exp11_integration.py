"""New post-match path, independent online profile and wire compatibility."""
import importlib
import time
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from api.adapters import AdapterConfig
from api.service import HighlightService
from api.task_manager import TaskManager
from api.tests.test_smoke import _CallbackCapture, _clip, _start_sync


def service(mode, profile='exp10_online'):
    return HighlightService(task_manager=TaskManager(), adapter_cfg=AdapterConfig(enable_deadline_timer=False),
                            strip_profile_name=profile, highlight_mode=mode, callback_timeout_s=1, callback_max_attempts=1)


def test_independent_profiles():
    old, new = service('legacy'), service('exp11_a10')
    assert old._engine_kwargs == new._engine_kwargs
    assert old._c8_profile == new._c8_profile
    assert new._c6_profile['strip']['identity_nms_d3'] is True
    assert new._engine_kwargs['post_ms'] == 15000
    assert new._c6_profile['strip']['adaptive_confirm_v1']['anchor_wait_ms']['*'] == 8000
    assert HighlightService(task_manager=TaskManager()).highlight_mode == 'legacy'
    with pytest.raises(ValueError): service('wrong')
    with pytest.raises(ValueError): HighlightService(highlight_mode='exp11_a10',use_llm=True)


def test_api_type5_and_strip_isolation(monkeypatch):
    appmod=importlib.import_module('api.app')
    evs=[_clip('c','角球',100.0,'corner'),_clip('x','传中',103.0,'cross'),_clip('h','头球',106.0,'header_shot'),_clip('g','进球',108.351,'goal'),_clip('s','射门',300.0,'shot'),_clip('k','扑救',301.0,'keeper_save')]
    outcomes={}
    for mode in ('legacy','exp11_a10'):
        svc=service(mode);monkeypatch.setattr(appmod,'SERVICE',svc);cap=_CallbackCapture();url=cap.start()
        try:
            client=TestClient(appmod.app)
            _start_sync(client,'t','m',url,evs)
            task=svc.tm.get('t');assert task and not task.generated_results
            assert not any(b['highlightType']==5 for b in cap.bodies)
            before=deepcopy(task.strip_preds)
            assert client.post('/highlight/end',json={'taskId':'t','matchId':'m'}).json()['code']=='0'
            post=cap.wait_type(5,timeout=5);assert post and post['chainType']==19
            assert set(post)=={'taskId','matchId','highlightType','chainType','highlights'}
            assert post['highlights'] and all(h['clipId'] in {e['clipId'] for e in evs} and 0<=h['start']<=h['end']<=301.0 for h in post['highlights'])
            assert any(h['clipId']=='g' and h['end']>=108.351 for h in post['highlights'])
            assert task.status=='finished' and task.generated_results
            assert client.post('/highlight/end',json={'taskId':'t','matchId':'m'}).json()['code']=='0'
            assert sum(b['highlightType']==5 for b in cap.bodies)==1
            # Callback worker may finish asynchronously; compare deterministic engine predictions before/after end.
            outcomes[mode]=(before,deepcopy(task.strip_preds),post)
        finally:
            svc.tm.clear();cap.stop()
    assert outcomes['legacy'][:2]==outcomes['exp11_a10'][:2]


def test_empty_and_provenance():
    from api.highlight_build import build_exp11_highlight_clips_from_events
    svc=service('exp11_a10');assert svc._build_highlights([],match_id='empty')==[]
    evs=[{'event_id':'s','type':'shot','t_ms':1000,'order':0},{'event_id':'g','type':'goal','t_ms':2000,'order':1}]
    clips,stats=build_exp11_highlight_clips_from_events(evs,match_id='m',profile=svc._c8_profile)
    assert stats['source']=='exp11_a10' and stats['phase_available'] is False
    assert any(e.event_id=='g' for c in clips for e in c.events)
    assert all(e.event_id==evs[e.global_index]['event_id'] for c in clips for e in c.events)
