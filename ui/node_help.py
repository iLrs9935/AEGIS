"""Short wiring notes shown in the inspector for the selected node."""
from .i18n import language


WIRING_NOTES = {
    "文本输入": ("输入文字，可同时存入运行变量。输出内容可选原文或完成信号。", "Enter text and optionally save it in a run variable. Output text or a completion signal."),
    "多文本合并": ("把两段文本分别接到左侧 A 和 B，按 A、分隔符、B 拼接。未收到值的一侧读取对应变量。", "Connect text to A and B on the left. Joins A, the separator and B. A side without an incoming value reads its named variable."),
    "文本展示": ("选择输入连线可直接展示并传递收到的值。变量模式按名称读取。", "Select a connected input to display and forward its value, or read a named variable."),
    "写入记忆": ("选择一条输入连线或填写固定值。按键名写入，跨运行保留。", "Choose a single connected input or a fixed value. The key persists between runs."),
    "读取记忆": ("按键名读取。选择“记忆原值”可直接连接展示或粘贴。", "Read a stored key. Choose Stored value to connect it directly to display or paste."),
    "删除记忆": ("输入一个键名删除该项。星号 * 会清空全部记忆。", "Enter a key to delete one entry. An asterisk (*) clears all stored entries."),
    "信号暂存器": ("把选定的布尔值写入本次运行的变量。可输出写入的布尔值。", "Writes the selected boolean to a run variable. Can output the stored boolean."),
    "信号中继器": ("比较进线布尔值或控制变量与通过条件。", "Compares the input boolean or a named variable to the chosen condition."),
    "逻辑与门": ("所有有效进线或指定变量都为 true 才全选通。“等待中”立即分支。", "All active inputs or listed variables must be true. The Waiting output branches immediately."),
    "逻辑或门": ("检查所有有效进线或指定变量。任意一个为 true 即走“有选通”。", "Checks active inputs or listed variables. The positive branch runs if any is true."),
    "逻辑非门": ("对单条布尔进线取反。变量模式会把缺失的变量当作 false。", "Negates one boolean input. Variable mode treats a missing variable as false."),
    "数组遍历器": ("从正向进线装入数组，回路线请求下一项。继续出口传当前元素。", "Load an array on a forward connection. Feedback requests the next item. Continue outputs that item."),
    "信号分流器": ("按规则读取输入值或对象字段。命中的出口传原值，检查字段名与类型。", "Match the input or an object field against rules. Matching outputs forward the original value."),
    "等待时间": ("选择原样传递可把等待插入数据链。没有进线时发出完成信号。", "Choose pass-through to insert a delay into a data connection. Without an input it emits completion."),
    "脉冲计时器": ("每次进入检查一次超时；继续监测时，把后续步骤接回此节点。", "Checks its deadline on each visit. Connect the polling steps back here to keep monitoring."),
    "状态检测": ("每次触发查询一次。输出 running 和 hwnd；按进程名查询时句柄为空。", "Checks once per trigger. Outputs running and hwnd. Process-name checks have no window handle."),
    "视觉寻图": ("OUT 输出 found。命中时还含 target_x、target_y、hwnd。右键可添加找到／未找到分支。", "OUT carries found. A match adds target_x, target_y and hwnd. Right-click to add found / not found branches."),
    "物理点击": ("指定坐标需要 target_x 和 target_y；后台点击还需要 hwnd。请连接寻图的命中分支。", "Specified coordinates require target_x and target_y. Background clicks also need hwnd. Connect a matched image branch."),
    "连续物理点击": ("指定坐标读取 target_x、target_y。当前位置模式使用运行时的鼠标位置。", "Specified coordinates read target_x and target_y. Current position uses the live pointer."),
    "持续滚轮": ("按方向和时长滚动，完成后传递输入值。", "Scrolls for the chosen duration and forwards the incoming value."),
    "强制粘贴": ("粘贴面板里的文本。优先使用上游 hwnd，否则使用前台窗口。", "Pastes the configured text. Uses the upstream hwnd or the foreground window."),
    "键盘操作": ("按键或文本取自面板。后台方式使用上游 hwnd 或按标题查找窗口。", "The key or text comes from the form. Background mode uses hwnd or finds a window by title."),
    "动态变量粘贴": ("优先粘贴进线中的非空文本，否则读取配置变量。出口传实际粘贴的文本。", "Pastes nonempty incoming text, falling back to the configured variable. Outputs the pasted text."),
    "启动程序": ("按配置启动或复用进程，输出 pid。OK-WW 恢复模式另记录启动结果。", "Starts or reuses a process and outputs pid. OK-WW recovery also records the launch result."),
    "结束进程": ("目标退出或原本不存在时走已清理；仍在运行或无法检查时走清理失败。", "Cleared means the target exited or was absent. A live target or inspection error selects Cleanup failed."),
    "唤醒并置顶窗口": ("确认置顶后传 hwnd。可以分别连接未找到目标与激活失败两个出口。", "Outputs hwnd after confirming focus. Missing window and activation failure have separate outputs."),
    "运行新图纸": ("切换成功后由新图接管。倒计时期间可停止；当前图到此结束。", "The new workflow takes over. Stop during the countdown to cancel. This ends the current workflow."),
    "系统休眠": ("保留终端可继续传值。退出或休眠会结束终端；日常任务可要求成功与清理校验。", "Keep terminal forwards its input. Exit and hibernate end the terminal. Daily runs can require verified success and cleanup."),
    "加载大模型": ("按模型文件加载，成功与失败分别接线。模型在应用内共享。", "Loads a model file. Connect the loaded and failed branches separately. The model is shared across the application."),
    "卸载大模型": ("释放当前应用共享的模型，随后发出完成信号。", "Releases the shared model and emits a completion signal."),
    "构建提示词": ("从运行变量填充模板。输出提示词可直接接大模型推理。", "Fills the template from run variables. Connect the prompt text directly to model inference."),
    "大模型推理": ("可从进线读文本或消息数组，推理完成后直接输出回复。", "Accepts text or a message list from an input connection and outputs the reply."),
    "加载并组装对话": ("从记忆取历史，追加用户输入，可将消息数组直接接大模型推理。", "Loads stored history, appends the user input and can send the message list directly to inference."),
    "追加并保存对话": ("从变量读消息数组和回复，存储成功后才更新历史并发出完成信号。", "Reads the message list and reply from variables. Updates history and emits completion after storage succeeds."),
    "通用网页嗅探": ("输出账本中待处理的兑换码数组。没有待办时输出空数组。", "Outputs the ledger's pending codes as an array. An empty array means there are no pending codes."),
    "记录兑换码结果": ("读取文本兑换码或兼容变量，记账后输出该码。可接回数组遍历器。", "Reads a code from text or a legacy variable. Outputs the code after recording it. Connect back to the iterator."),
    "Bark通知": ("OUT 表示服务确认发送；未配置和发送失败可分别接线。", "OUT means the service confirmed delivery. Not configured and Delivery failed can be connected separately."),
    "可靠Bark通知": ("用上游对象填充消息模板。输出对象的 notification 标明送达、入队或失败等结果。", "Formats a message from the input object. Its output includes notification with the delivery or outbox result."),
    "OK-WW监控初始化": ("预检本次会话，允许启动后再接启动程序。负出口对象含 state 和 summary。", "Preflights the session. Connect the allowed branch to launch. The other branch carries state and summary."),
    "OK-WW任务监控": ("按本次会话的日志和进程判断状态。把轮询接回监控，成功或最终失败接收尾。", "Checks session logs and processes. Feed polling back here and route success or final failure to cleanup."),
    "OK-WW安全清理": ("复核并清理本次会话进程。输出对象含 cleanup 和 summary。", "Verifies and cleans up this session's processes. The output includes cleanup and summary."),
}


def wiring_note(node_type):
    notes = WIRING_NOTES.get(node_type)
    if not notes:
        return ""
    chinese, english = notes
    return english if language() == "en" else chinese
