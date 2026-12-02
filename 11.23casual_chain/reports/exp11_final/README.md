# Exp10 + Exp11 A10 足球因果链工程集成候选

## 启用（默认不开启，保留旧行为）

```bash
cd 11.23casual_chain
export PYTHONPATH="$PWD/algo:$PWD"
export MIGU_STRIP_PROFILE=exp10_online
export MIGU_HIGHLIGHT_MODE=exp11_a10
python -m uvicorn api.app:app --host 127.0.0.1 --port 8000 --workers 1
```

或者设置上述两个环境变量后运行已有 `start_api.sh`。取消两个变量即可恢复原始路径。仅 `production` 集锦 profile、规则推理模式支持 A10。两个开关独立，不会改变对方配置。无在线集锦。`/highlight/end` 时从已接收全场原子事件重新运行冻结的 Exp10 offline profile，融合原集锦候选与局部恢复，应用 A5/A6/A7/A9/A10 约束，输出 Type 5/chainType 19。保留原接口、单位、18种拆条映射及回调业务 clipId。新 runtime 无评测模块或 Gold 输入。

## 验证

```bash
python -m pytest -q api/tests
python -m pytest -q api/tests/test_exp11_integration.py research/exp10/test_confirm.py research/exp10/test_identity_nms_d3.py
python reports/exp11_final/verify.py controlled 0 63
python reports/exp11_final/verify.py full 0 63
python research/exp10/reproduce.py delivery online --out reports/exp11_final/strip_online.json
python research/exp10/reproduce.py delivery offline --out reports/exp11_final/strip_offline.json
```

`controlled_0_63.json`、`full_0_63.json`、`summary.json` 和测试日志为本次真实运行产物。集锦准确率为 V4 Gold Events 受控评测，不是独立完整视频人工验收；拆条沿用原评测（指标定义不同）。63 个完整事件流结构回归含有/无直播回放属性两种路径；原始 API 未提供该属性，不冒充 LIVE，不强行删除回放。A8 播放区间合并仅作为诊断统计，Type 5 仍按原合同展开业务 clipId，不能宣称已经实现跨时间回放去重或视频渲染。完整事件流仍有非法模板转移及单事件链，须后续标注修复和验收。真实业务 eventTypeId 正式字典仍需核对（原代码已列为 PROTOCOL_BLOCKER）。本地 TestClient + loopback HTTP 回调，不是生产平台实网联调。未部署、未推 GitHub。默认保持 legacy，候选待人工确认后启用。
