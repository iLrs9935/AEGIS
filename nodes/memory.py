# nodes/memory.py
from core.event_bus import bus
from core.signals import single_input_value

from . import register_node

try:
    from functions.func_memory import vault
except ImportError as e:
    print(f"⚠️ 警告: Memory 底层库导入失败 ({e})")

# ---------------------------------------------------------
# 节点 1：写入记忆 (Data Injector)
# ---------------------------------------------------------
write_schema = {
    "写入来源": ["输入连线", "面板固定值", "兼容旧接线"],
    "__out_ports__": ["已写入"],
    "记忆键名 (Key)": "llm_context",
    "要写入的值 (可接线)": "",
}


@register_node(name="写入记忆", category="记忆", schema=write_schema)
def memory_write_node(config, inputs):
    key = config.get("记忆键名 (Key)", "").strip()

    # 动态数据覆盖：优先用连线传来的数据，其次用面板手填的数据
    source = config.get("写入来源", "兼容旧接线")
    fixed = config.get("要写入的值 (可接线)", "")
    if source == "输入连线":
        val = single_input_value(inputs)
    elif source == "面板固定值":
        val = fixed
    else:
        val = inputs.get("要写入的值 (可接线)")
        if val is None:
            val = fixed

    if not key:
        raise Exception("❌ 无法写入：记忆键名(Key)不能为空！")

    success = vault.write(key, val)
    if success:
        bus.log_emitted.emit("INFO", "Memory", f"💾 数据已持久化至磁道 -> [Key: {key}]")
        return {"status": "Success", "active_port": "已写入", "当前值": val}
    else:
        raise Exception("❌ 写入失败，底层保险库拒绝访问。")


# ---------------------------------------------------------
# 节点 2：提取记忆 (Data Extractor)
# ---------------------------------------------------------
read_schema = {
    "输出内容": ["记忆原值", "带字段的对象"],
    "__out_ports__": ["提取成功", "无此记忆"],
    "记忆键名 (Key)": "llm_context",
}


@register_node(name="读取记忆", category="记忆", schema=read_schema)
def memory_read_node(config, inputs):
    key = config.get("记忆键名 (Key)", "").strip()
    if not key:
        raise Exception("❌ 无法读取：记忆键名(Key)不能为空！")

    missing = object()
    val = vault.read(key, default=missing, strict=True)

    if val is not missing:
        bus.log_emitted.emit("SUCCESS", "Memory", f"📂 提取记忆成功 -> [Key: {key}]")
        result = {"status": "Success", "active_port": "提取成功", "提取的值": val}
        if config.get("输出内容") == "记忆原值":
            result["value"] = val
        return result
    else:
        bus.log_emitted.emit(
            "WARN", "Memory", f"⚠️ 记忆保险库中未找到记录 -> [Key: {key}]"
        )
        return {"status": "Success", "active_port": "无此记忆", "提取的值": None}


# ---------------------------------------------------------
# 节点 3：神经擦除 (Memory Eraser)
# ---------------------------------------------------------
delete_schema = {
    "__out_ports__": ["已清理"],
    "目标键名 (输入 * 擦除全部)": "llm_context",
}


@register_node(name="删除记忆", category="记忆", schema=delete_schema)
def memory_delete_node(config, inputs):
    key = config.get("目标键名 (输入 * 擦除全部)", "").strip()

    if not key:
        raise Exception("❌ 目标键名不能为空！")

    if key == "*":
        if not vault.wipe_all():
            raise RuntimeError("清空记忆失败")
        bus.log_emitted.emit(
            "ERROR", "Memory", "💥 警告：执行格式化指令！系统全盘记忆已彻底粉碎。"
        )
    else:
        if not vault.delete(key):
            raise RuntimeError(f"删除记忆失败：{key}")
        bus.log_emitted.emit("INFO", "Memory", f"🗑️ 记忆簇已定点擦除 -> [Key: {key}]")

    return {"status": "Success", "active_port": "已清理"}
