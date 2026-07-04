# Dual Model Talk

这是一个独立于 `SatelliteSimJulia` 的临时项目，用来让两个不同模型通过 Codex 轮流对话。

目标很简单：
- 先把双模型转发跑通
- 再加轮次控制、停止条件和摘要
- 最后如果需要，再接语音

当前只放最小骨架，不依赖主仓库。

入口：
- `main.py`

常用命令：

```bash
./run.sh --rounds 4 "怎么更好地和模型对话"
./run.sh --rounds 4 --print-summary "怎么更好地和模型对话"
./run.sh --rounds 4 --send-summary "怎么更好地和模型对话"
```

说明：
- 默认只在终端显示并保存到 `runs/`
- `--print-summary` 只打印精简摘要
- `--send-summary` 会把精简摘要发送到当前 Codex 窗口
- `--send-full` 会发送全文，建议只在很短的测试里用
