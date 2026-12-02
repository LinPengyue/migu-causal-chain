# 足球因果链最终工程交接（Exp10 + Exp11 A10）

版本：2026-12-02，Final RC（本地验证候选，未部署、未推送 GitHub）。

## Cursor 更新方式

目标仓库 `LinPengyue/migu-causal-chain`。以既有 Exp10 integration 分支为基础，新建集成分支；不要覆盖其他开发分支，不改 Story Agent、篮球、数据集、Gold 或原有评测器。先检查 `git status` 与当前 HEAD；若基础源码与交付基线有差异，逐文件合并，不强行覆盖。

从仓库根目录执行 `git apply --check /path/to/HANDOFF/runtime_update.patch`，通过后执行 `git apply /path/to/HANDOFF/runtime_update.patch`。此补丁针对上传的 `11.23casual_chain_exp10_integration.zip` 文件内容生成并逐字节验证；不是针对任意远端 HEAD 的保证。补丁包含两处接口修改、两份独立配置、A10 推理模块及新集成测试。也可按 `manifest.json` 的 runtime_patch_files 逐文件合并。完整源码、研究报告和冻结评测集在 `11.23casual_chain/` 下，评测材料不必部署。

## 启动和回滚

```bash
cd 11.23casual_chain
export PYTHONPATH="$PWD/algo:$PWD"
export MIGU_STRIP_PROFILE=exp10_online
export MIGU_HIGHLIGHT_MODE=exp11_a10
python -m uvicorn api.app:app --host 127.0.0.1 --port 8000 --workers 1
```

两开关独立；未设置时保留旧生产行为。取消两个变量并重启即可回滚。A10 只支持 production 集锦 profile、纯规则模式。`/highlight/sync` 仅运行在线拆条；`/highlight/end` 赛后重新计算全场 Exp10 offline 证据、运行 A10 并返回 Type 5 / chainType 19。保留原协议及业务 clipId，不新增在线集锦。

## 冻结指标（用户选择截图口径）

| 指标 | Exp10 Offline 拆条 | Exp10 Online 拆条 | A10 Offline 集锦 |
|---|---:|---:|---:|
| 逻辑完整率 | 83.98% | 79.18% | 81.79% |
| Precision | 93.86% | 81.60% | 97.61% |
| Recall | 83.98% | 79.18% | 97.03% |
| F1 | 88.65% | 80.37% | 97.32% |
| 严格召回率 | 83.98% | 79.18% | 81.31% |

拆条原口径：TP 按时间、类别、首尾事件等旧严格条件匹配，逻辑完整率=Recall=TP/参考数，Precision=TP/预测数。Offline 367/437、预测391；Online 346/437、预测424。在线媒体时间延迟 P50=8s，P90=45.882s。集锦 V4：严格正确链274，预测335，参考337，定位正确327。逻辑完整率=274/335；定位 P=327/335、R=327/337；严格召回率=274/337；F1 为定位 P/R 调和平均。两套指标匹配条件及分母不同，不直接横向比较。禁止为了统一表格修改旧指标。

## Cursor 验收

```bash
cd 11.23casual_chain
export PYTHONPATH="$PWD/algo:$PWD"
python -m pytest -q api/tests research/exp10/test_confirm.py research/exp10/test_identity_nms_d3.py
python reports/exp11_final/verify.py controlled 0 63
python reports/exp11_final/verify.py full 0 63
python research/exp10/reproduce.py delivery online --out reports/exp11_final/strip_online.json
python research/exp10/reproduce.py delivery offline --out reports/exp11_final/strip_offline.json
```

本地最终复跑 78 passed（去重后合并测试套件）。此前集成报告：受控及完整事件流 63/63 逐场一致；无关键锚点丢失。确认 end 回调只发一次 Type 5、sync 不发 Type 5、两配置隔离，确认无付费 API。验收后再提交新分支并报告 commit、测试结果、指标和未解决问题。不要自动部署。

## 限制与待办

- 受控 Gold Events 模块评测，不代表完整视频独立人工验收。完整事件流结构回归：359 链、202 关键事件、121 对时间重叠；有回放属性时14条非法转移、13条单事件链。
- 缺少可靠回放关联 ID，不能强行去掉回放；区间合并仅为诊断，Type 5 不改变业务回调合同，不宣称视频渲染或跨时间去重已完成。
- 实际业务 eventTypeId 正式映射仍需核对；此前本地 TestClient + loopback 回调不代表实网生产联调。
- 本包是最终研发交接候选，默认 legacy；待 Cursor 审核、回归、业务确认后开启新算法。

详细证据见 `11.23casual_chain/reports/exp11_final/`。
