# nodes/timers.py
import time
import math

from core.event_bus import bus
from core.signals import single_input_value

from . import register_node

try:
    from functions.func_system import execute_sleep
except ImportError as e:
    print(f"⚠️ 警告: Timers 底层库导入失败 ({e})")

# ---------------------------------------------------------
# 强制等待
# ---------------------------------------------------------
wait_schema = {"等待时长(s)": "2.0", "输出内容": ["原样传递输入", "完成信号"]}


@register_node(name="等待时间", category="时间", schema=wait_schema)
def wait_node(config, inputs):
    duration = float(config.get("等待时长(s)", 2.0))
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("等待时长必须是非负有限数")
    value = single_input_value(inputs, default=True) if config.get("输出内容") == "原样传递输入" else True
    if not execute_sleep(duration):
        return {"status": "Cancelled"}
    return {"status": "Success", "value": value}


# ---------------------------------------------------------
# 脉冲计时器 (增加标签识别版)
# ---------------------------------------------------------
timer_schema = {
    "__out_ports__": ["执行脉冲", "超时跳出"],
    "节点标签": "未命名计时器",  # <-- 新增：方便在 Log 里区分
    "监测间隔(s)": "30",
    "最大超时(s)": "3600",
}


@register_node(name="脉冲计时器", category="时间", schema=timer_schema)
def pulse_timer(config, inputs):
    interval = float(config.get("监测间隔(s)", 30))
    max_time = float(config.get("最大超时(s)", 3600))
    if not all(math.isfinite(value) and value >= 0 for value in (interval, max_time)):
        raise ValueError("监测间隔和最大超时必须是非负有限数")

    context = inputs.get("__global_context__", {})
    key = f"timer_start_{inputs.get('__node_id__', 'unknown')}"
    now = time.monotonic()
    started = context.setdefault(key, now)
    remaining = max(0.0, started + max_time - now)
    if remaining > 0 and not execute_sleep(min(interval, remaining)):
        return {"status": "Cancelled"}
    if remaining <= interval or time.monotonic() >= started + max_time:
        context.pop(key, None)
        return {"status": "Success", "active_port": "超时跳出"}
    return {"status": "Success", "active_port": "执行脉冲"}
