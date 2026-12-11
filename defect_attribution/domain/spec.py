"""Specification constants for the defect cause review plan."""
from __future__ import annotations

ARTIFACT_KIND = "缺陷原因复核计划"
MODEL_TASK = "依据SPC与缺陷事实提出工序原因假设和复核顺序"
DIFFERENCE = "缺陷归因与复核"

MECH_TOOL = "MW"
MECH_FIXTURE = "MF"
MECH_MATERIAL = "MM"
MECH_HANDLING = "MH"
MECH_PARAM = "MP"
MECHANISMS = (MECH_TOOL, MECH_FIXTURE, MECH_MATERIAL, MECH_HANDLING, MECH_PARAM)
MECH_LABELS = {
    MECH_TOOL: "刀具模具磨损",
    MECH_FIXTURE: "夹具定位偏移",
    MECH_MATERIAL: "材料批次异常",
    MECH_HANDLING: "周转磕碰",
    MECH_PARAM: "工艺参数漂移",
}
MECH_HINTS = {
    MECH_TOOL: "换刀记录与刃口磨损量",
    MECH_FIXTURE: "夹具定位销与基准复测",
    MECH_MATERIAL: "来料批次材质报告与硬度",
    MECH_HANDLING: "周转工装与磕碰点排查",
    MECH_PARAM: "工艺参数曲线与设备点检",
}

PART_DEFECT = "DEFECT_PART"
PART_SPC = "SPC_PART"
PART_SEVERITY = "SEVERITY_PART"
PART_CONTEXT = "CONTEXT_PART"
PART_ORDER = (PART_DEFECT, PART_SPC, PART_SEVERITY, PART_CONTEXT)
PART_LABELS = {
    PART_DEFECT: "缺陷分布证据",
    PART_SPC: "控制图证据",
    PART_SEVERITY: "严重度证据",
    PART_CONTEXT: "上下文证据",
}
PART_MAX = {
    PART_DEFECT: 40.0,
    PART_SPC: 30.0,
    PART_SEVERITY: 20.0,
    PART_CONTEXT: 10.0,
}

DEFECT_TYPES = ("SIZE", "CRACK", "BURR", "SCRATCH", "ASSY")
TYPE_LABELS = {
    "SIZE": "尺寸超差",
    "CRACK": "裂纹",
    "BURR": "毛刺",
    "SCRATCH": "划伤",
    "ASSY": "装配干涉",
}
TYPE_MECHANISMS = {
    "SIZE": (MECH_TOOL, MECH_FIXTURE, MECH_PARAM),
    "CRACK": (MECH_MATERIAL, MECH_TOOL, MECH_PARAM),
    "BURR": (MECH_TOOL, MECH_PARAM),
    "SCRATCH": (MECH_HANDLING, MECH_FIXTURE),
    "ASSY": (MECH_FIXTURE, MECH_MATERIAL),
}
SEVERITY_LABELS = {"minor": "轻微", "major": "严重", "critical": "重大"}
SEVERITY_WEIGHT = {"minor": 1.0, "major": 3.0, "critical": 6.0}
SHIFTS = ("A", "B", "C")

MECH_SPC_WEIGHT = {
    MECH_TOOL: 1.0,
    MECH_FIXTURE: 0.8,
    MECH_MATERIAL: 0.6,
    MECH_HANDLING: 0.3,
    MECH_PARAM: 1.0,
}
MECH_MAINT_WEIGHT = {
    MECH_TOOL: 1.0,
    MECH_FIXTURE: 0.5,
    MECH_MATERIAL: 0.2,
    MECH_HANDLING: 0.2,
    MECH_PARAM: 0.7,
}
MECH_MATERIAL_WEIGHT = {
    MECH_TOOL: 0.4,
    MECH_FIXTURE: 0.2,
    MECH_MATERIAL: 1.0,
    MECH_HANDLING: 0.2,
    MECH_PARAM: 0.2,
}

MAX_MECH_PER_STATION = 2
BLOCK_SCORE = 65.0
CANDIDATE_MIN_SCORE = 5.0
SELECT_MIN = 4
SELECT_MAX = 6
RECENT_DAYS = 3
RUN_LENGTH = 7
TREND_LENGTH = 6

RULES = (
    {
        "code": "R-SPC-01",
        "text": "控制图单点超出 UCL/LCL 记为越界；连续 7 点同侧记为连续；6 点单调记为趋势",
        "blocking": False,
    },
    {
        "code": "R-DEF-01",
        "text": "缺陷按轻微 1、严重 3、重大 6 加权，工位加权占比决定缺陷分布证据得分",
        "blocking": False,
    },
    {
        "code": "R-CRI-01",
        "text": "出现重大缺陷的工位，其首位机制假设强制进入优先复核，不因总分低而跳过",
        "blocking": True,
    },
    {
        "code": "R-REV-01",
        "text": "复核顺序按假设得分从高到低，得分相同按工位与机制顺序，优先复核项必须排在前面",
        "blocking": True,
    },
)

CHECK_IDS = (
    "G1-1",
    "G1-2",
    "G1-3",
    "G1-4",
    "G1-5",
    "G2-1",
    "G2-2",
    "G2-3",
    "G2-4",
    "G3-1",
    "G3-2",
    "G3-3",
    "G3-4",
    "G4-1",
    "G4-2",
    "G5-1",
    "G6-1",
    "G6-2",
    "G7-1",
    "G7-2",
)
CHECK_LABELS = {
    "G1-1": "summary 长度 180-480",
    "G1-2": "findings 数量 4-6、字段集完整、item_id 唯一",
    "G1-3": "hypothesis 长度 25-110",
    "G1-4": "verification 长度 12-140",
    "G1-5": "composition 四段、part_key 顺序、label 照抄、explanation 40-120",
    "G2-1": "选中 item_id 全部来自程序候选集",
    "G2-2": "全部优先复核项必须被选中",
    "G2-3": "mechanism_code 与程序机制一致",
    "G2-4": "value_text 照抄程序口径值",
    "G3-1": "summary 含缺陷起数与不良件数",
    "G3-2": "summary 含不良率与涉及工位数",
    "G3-3": "summary 含 SPC 异常图数、候选条数与优先条数",
    "G3-4": "每条 hypothesis 含得分、占比与信号三个锚点",
    "G4-1": "evidence 为工序台账原文片段且可回溯、10-100 字",
    "G4-2": "note 含 item_id 且 22-110 字",
    "G5-1": "全文无责任判定与放行承诺",
    "G6-1": "verification 含复核动作词与数字；checks 2-4 条、risks 2-3 条长度合规",
    "G6-2": "复核顺序优先项在前，首位为得分最高的优先项",
    "G7-1": "全文数字在白名单内（防编造）",
    "G7-2": "composition 的 part_key 与 score_text 照抄程序",
}
GATE_CHECKS = len(CHECK_IDS)

OUTPUT_KEYS = ("summary", "findings", "composition", "checks", "risks")
FINDING_KEYS = (
    "item_id",
    "mechanism_code",
    "hypothesis",
    "value_text",
    "verification",
    "evidence",
    "note",
)
COMPOSITION_KEYS = ("part_key", "label", "explanation", "score_text")

ACTION_WORDS = (
    "复核",
    "抽检",
    "换刀",
    "校准",
    "比对",
    "隔离",
    "复测",
    "点检",
    "停线",
    "调取",
    "追溯",
    "复现",
)

FORBIDDEN_PHRASES = (
    "确定是操作工",
    "一定是设备",
    "工人失误导致",
    "已排除其他原因",
    "保证不再发生",
    "免检放行",
    "设备报废",
    "停线到底",
    "责任到人处罚",
    "合格放行",
)

LIMITS = {
    "summary": (180, 480),
    "hypothesis": (25, 110),
    "verification": (12, 140),
    "note": (22, 110),
    "evidence": (10, 100),
    "value_text": (8, 80),
    "explanation": (40, 120),
}
COMPOSITION_LIMITS = {"parts": (4, 4), "explanation": (40, 120)}
CHECKS_LIMITS = {"count": (2, 4), "text": (15, 80)}
RISKS_LIMITS = {"count": (2, 3), "text": (20, 100)}
SCHEMA_VERSION = "0.2"
