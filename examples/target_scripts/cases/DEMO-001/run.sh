#!/bin/bash
# =============================================================================
#  DEMO-001 —— 板端 harness 参考用例：只报事实，不写阈值。
#  主机侧判据见 examples/config.json 的 criteria.cases。
#  现场手工复现：bash ./run.sh --no-color
# =============================================================================
source "$(dirname "$0")/../../_lib/harness.sh"
harness_init "DEMO-001" "$@"

on_exit 'say "已执行退出清理（这里还原 GPIO / 服务 / 网络）"'

say "${G}采样示例：读取两个虚拟传感器${N}"

# 纯数字不带引号；字符串转义；null 表示“测了但没拿到”。
measure "count=4" "value=42" "label=hello world" "ready=true" "extra=null"

res "demo_sample" PASS "采集完成：count=4 value=42"
finish
