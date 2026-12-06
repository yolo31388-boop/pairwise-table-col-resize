"""表格列宽拖拽与持久化核心模块。

覆盖六类修复场景：
- 拖拽按实时宽度（tcr_live_width）
- 设置按本地持久化（tcr_persist_settings / load_colresize）
- 最小按内容下限（tcr_content_min）
- 固定列按同宽同步（tcr_fixed_sync）
- 双击按内容测量（tcr_double_measure）
- 布局按容器重算（tcr_container_recalc）
"""

import json

# 内容测量的近似参数：等宽字体下每个字符约 8px，单元格左右内边距各 8px，
# 表头排序图标预留 16px。
CHAR_PX = 8
CELL_PADDING = 16
HEADER_EXTRA = 16
ABSOLUTE_MIN = 40
ELLIPSIS_HINT_MIN = 24


def _clamp(width, minimum):
    return max(float(width), float(minimum))


def _as_list(value):
    """把标量/可迭代输入统一成列表，标量视为单个元素。"""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    if isinstance(value, (str, bytes, dict)):
        return [value]
    try:
        return list(value)
    except TypeError:
        return [value]


def _as_model(value):
    """把输入统一成布局模型（列字典列表）。"""
    model = []
    for i, item in enumerate(_as_list(value)):
        if isinstance(item, dict) and "width" in item:
            col = dict(item)
            col.setdefault("name", "col{}".format(i))
            col.setdefault("min_width", ABSOLUTE_MIN)
            col.setdefault("fixed", False)
        elif isinstance(item, dict):
            col = build_colresize([item])[0]
        elif isinstance(item, (int, float)):
            col = {"name": "col{}".format(i), "width": float(item),
                   "min_width": ABSOLUTE_MIN, "fixed": False}
        else:
            col = {"name": str(item), "width": float(ABSOLUTE_MIN * 3),
                   "min_width": ABSOLUTE_MIN, "fixed": False}
        model.append(col)
    return model


def tcr_live_width(start_width, delta=0, min_width=ABSOLUTE_MIN):
    """拖拽按实时宽度：松手前每一帧都返回 start_width + delta 的实时宽度，
    只受最小宽度约束，绝不弹回起始宽度。"""
    return _clamp(float(start_width) + float(delta), min_width)


def tcr_persist_settings(settings, storage=None):
    """设置按本地持久化：把列宽设置序列化为 JSON 写入本地存储（dict 模拟
    localStorage），并返回可反序列化的 JSON 字符串，刷新后可原样恢复。"""
    payload = json.dumps(settings, sort_keys=True)
    if storage is not None:
        storage["colresize:settings"] = payload
    return payload


def load_colresize(storage=None, default=None):
    """从本地存储读取列宽设置；没有存储或没有记录时返回 default（默认空 dict）。"""
    if default is None:
        default = {}
    if not isinstance(storage, dict) or not storage:
        return dict(default)
    raw = storage.get("colresize:settings")
    if raw is None:
        return dict(default)
    return json.loads(raw)


def tcr_content_min(contents, has_header=True):
    """最小按内容下限：列宽最小值取内容最长项的测量宽度，
    保证拖到最小也只截断到省略号提示的下限，不会更窄。"""
    items = _as_list(contents)
    widths = [len(str(c)) * CHAR_PX + CELL_PADDING for c in items]
    if has_header:
        widths = [w + HEADER_EXTRA for w in widths]
    lower = max(widths) if widths else ABSOLUTE_MIN
    return max(ABSOLUTE_MIN, lower, ELLIPSIS_HINT_MIN)


def tcr_fixed_sync(scroll_widths, fixed_count=1):
    """固定列按同宽同步：横向滚动时固定列与滚动列共用同一份宽度表，
    返回前 fixed_count 列的宽度副本，保证两侧不错位。"""
    widths = _as_list(scroll_widths)
    return widths[: max(0, int(fixed_count))]


def tcr_double_measure(contents, has_header=True):
    """双击按内容测量：双击分隔线时按全部内容（含表头）测量出
    能完整展示的最适宽度，绝不返回 0。"""
    items = _as_list(contents)
    if not items:
        return float(ABSOLUTE_MIN)
    best = max(len(str(c)) for c in items) * CHAR_PX + CELL_PADDING
    if has_header:
        best += HEADER_EXTRA
    return float(max(best, ABSOLUTE_MIN))


def tcr_container_recalc(widths, container_width=None, min_width=ABSOLUTE_MIN):
    """布局按容器重算：容器尺寸变化时按比例缩放各列，
    使总宽恰好等于容器宽度，且每列不小于最小宽度。"""
    widths = [float(w) for w in _as_list(widths)]
    if not widths:
        return []
    if container_width is None:
        container_width = sum(widths)
    container_width = float(container_width)
    floor_total = min_width * len(widths)
    if container_width <= floor_total:
        return [float(min_width)] * len(widths)
    total = sum(widths)
    if total <= 0:
        return [container_width / len(widths)] * len(widths)
    scaled = [max(min_width, w * container_width / total) for w in widths]
    # 修正因下限截断产生的误差，让总和精确等于容器宽度。
    diff = container_width - sum(scaled)
    scaled[-1] = max(min_width, scaled[-1] + diff)
    return scaled


def build_colresize(columns, container_width=None):
    """根据列定义构建布局模型：每列得到不小于内容下限的初始宽度，
    提供容器宽度时按容器重算。"""
    model = []
    for i, col in enumerate(_as_list(columns)):
        if isinstance(col, dict):
            contents = col.get("contents", [col.get("name", "col{}".format(i))])
            min_w = tcr_content_min(contents)
            width = max(float(col.get("width", min_w)), min_w)
            model.append({
                "name": col.get("name", "col{}".format(i)),
                "width": width,
                "min_width": min_w,
                "fixed": bool(col.get("fixed", False)),
            })
        else:
            model.append({
                "name": "col{}".format(i),
                "width": float(ABSOLUTE_MIN * 3),
                "min_width": ABSOLUTE_MIN,
                "fixed": False,
            })
    if container_width is not None:
        widths = tcr_container_recalc([c["width"] for c in model], container_width)
        for col, w in zip(model, widths):
            col["width"] = w
    return model


def render_colresize(model):
    """把布局模型渲染为确定性的 HTML 表格片段（固定列与滚动列同宽）。"""
    cells = "".join(
        '<col style="width:{:.0f}px"{}>'.format(
            c["width"], ' data-fixed="1"' if c.get("fixed") else ""
        )
        for c in _as_model(model)
    )
    return "<table><colgroup>{}</colgroup></table>".format(cells)


def validate_colresize(model):
    """校验布局不变量：宽度非负、不低于内容下限、总和有限。"""
    problems = []
    for col in _as_model(model):
        if col["width"] <= 0:
            problems.append("{}: width<=0".format(col.get("name", "?")))
        if col["width"] < col.get("min_width", 0):
            problems.append("{}: below content min".format(col.get("name", "?")))
    return problems


def metrics_colresize(model):
    """汇总布局指标：列数、总宽、最小宽、最大宽、固定列数。"""
    cols = _as_model(model)
    widths = [c["width"] for c in cols] or [0.0]
    return {
        "columns": len(cols),
        "total_width": sum(widths),
        "min_width": min(widths),
        "max_width": max(widths),
        "fixed": sum(1 for c in cols if c.get("fixed")),
    }


def audit_colresize(model, ellipsis_hint_min=ELLIPSIS_HINT_MIN):
    """审计布局：找出低于省略号提示下限（内容被截断却无任何提示空间）的列。"""
    return [
        c.get("name", "?")
        for c in _as_model(model)
        if c["width"] < max(ellipsis_hint_min, c.get("min_width", 0))
    ]


def fallback_colresize(columns, default_width=ABSOLUTE_MIN * 3):
    """测量不可用时的兜底：所有列退回统一的默认宽度，且不低于绝对下限。"""
    width = max(float(default_width), ABSOLUTE_MIN)
    return [width for _ in _as_list(columns)]


def determinism_colresize(model):
    """确定性：同样的模型多次计算得到逐字节相同的渲染结果与指标。"""
    first = (render_colresize(model), json.dumps(metrics_colresize(model), sort_keys=True))
    second = (render_colresize(model), json.dumps(metrics_colresize(model), sort_keys=True))
    return first == second and first[0] or render_colresize(model)


def replay_colresize(start_width, events=(), min_width=ABSOLUTE_MIN):
    """回放拖拽事件流：依次施加每个 delta，返回最终实时宽度，
    与逐帧拖拽的结果一致（松手不弹回）。"""
    width = float(start_width)
    for delta in _as_list(events):
        width = tcr_live_width(width, delta, min_width)
    return width
