# -*- coding: utf-8 -*-
"""
skill.py —— 技能层（Skill Layer）

本模块定义控制台智能体可调用的原子能力。每个技能都是一个独立的类，
统一继承 BaseSkill，并实现两个方法：
    match(text)   : 判断输入是否属于本技能，并返回解析出的参数
    execute(params): 根据参数执行具体逻辑，返回 SkillResult

技能层不关心「谁在调用我」，也不关心对话循环与 help/quit 等控制命令，
从而实现 Agent 与 Skill 的职责分离。新增能力只需新增一个 BaseSkill 子类
并注册到 SkillRegistry，无需修改 agent.py。

依赖：仅使用 Python 标准库，可离线运行。
"""

from __future__ import annotations

import ast
import operator
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Optional

# ---------------------------------------------------------------------------
# 通用数据结构
# ---------------------------------------------------------------------------


@dataclass
class SkillResult:
    """技能执行结果。"""

    success: bool
    message: str
    skill_name: str = ""
    data: Any = None

    def __str__(self) -> str:
        return self.message


class BaseSkill(ABC):
    """所有技能的抽象基类。"""

    name: ClassVar[str] = "base"
    description: ClassVar[str] = "基础技能"
    examples: ClassVar[tuple[str, ...]] = ()
    priority: ClassVar[int] = 100  # 数字越小，意图匹配优先级越高

    @abstractmethod
    def match(self, text: str) -> Optional[dict[str, Any]]:
        """若输入命中本技能，返回解析得到的参数字典；否则返回 None。"""

    @abstractmethod
    def execute(self, params: dict[str, Any]) -> SkillResult:
        """执行技能逻辑并返回结果。"""

    def handle(self, text: str) -> Optional[SkillResult]:
        """匹配 + 执行的统一入口，并捕获异常，避免单个技能拖垮整个智能体。"""
        params = self.match(text)
        if params is None:
            return None
        try:
            result = self.execute(params)
        except Exception as exc:  # noqa: BLE001 - 技能异常统一转为友好提示
            result = SkillResult(False, f"「{self.name}」执行失败：{exc}")
        result.skill_name = self.name
        return result


class SkillRegistry:
    """技能注册表：负责技能登记、查询与按优先级分发。"""

    def __init__(self) -> None:
        self._skills: dict[str, BaseSkill] = {}

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.name] = skill

    def get(self, name: str) -> Optional[BaseSkill]:
        return self._skills.get(name)

    @property
    def skills(self) -> list[BaseSkill]:
        return sorted(self._skills.values(), key=lambda s: s.priority)

    def dispatch(self, text: str) -> Optional[SkillResult]:
        """按优先级依次尝试匹配技能，返回第一个命中的执行结果。"""
        for skill in self.skills:
            result = skill.handle(text)
            if result is not None:
                return result
        return None


def create_default_registry() -> SkillRegistry:
    """创建并注册全部内置技能。"""
    registry = SkillRegistry()
    for skill_cls in (
        TranslationSkill,
        GreetingSkill,
        TimeSkill,
        CalculatorSkill,
        CaseSkill,
    ):
        registry.register(skill_cls())
    return registry


# ---------------------------------------------------------------------------
# 技能 1：中英互译（内置离线词典，支持短语优先 + 最大匹配分词）
# ---------------------------------------------------------------------------

# 英 -> 中 基础词典
_EN_TO_ZH: dict[str, str] = {
    "hello": "你好", "hi": "嗨", "hey": "嘿", "world": "世界",
    "good": "好", "great": "很棒", "fine": "很好", "beautiful": "美丽",
    "happy": "快乐", "nice": "不错", "thank": "谢谢", "thanks": "谢谢",
    "please": "请", "sorry": "抱歉", "yes": "是的", "no": "不",
    "morning": "早上", "afternoon": "下午", "evening": "晚上", "night": "夜晚",
    "today": "今天", "tomorrow": "明天", "yesterday": "昨天",
    "time": "时间", "date": "日期", "now": "现在",
    "i": "我", "you": "你", "we": "我们", "they": "他们", "he": "他", "she": "她",
    "my": "我的", "your": "你的", "our": "我们的",
    "am": "是", "is": "是", "are": "是", "be": "是",
    "a": "一个", "an": "一个", "the": "这个", "this": "这个", "that": "那个",
    "and": "和", "or": "或者", "but": "但是", "of": "的",
    "in": "在……里", "on": "在……上", "to": "到", "for": "为了",
    "with": "和……一起", "can": "能够", "help": "帮助",
    "love": "爱", "like": "喜欢", "want": "想要",
    "learn": "学习", "study": "学习", "teach": "教", "work": "工作",
    "read": "阅读", "write": "写", "speak": "说", "say": "说",
    "computer": "计算机", "science": "科学", "code": "代码", "program": "程序",
    "python": "Python", "agent": "智能体", "skill": "技能",
    "homework": "作业", "final": "期末的", "exam": "考试",
    "course": "课程", "class": "班级", "student": "学生", "teacher": "老师",
    "school": "学校", "university": "大学", "book": "书", "file": "文件",
    "data": "数据", "artificial": "人工", "intelligence": "智能",
    "translate": "翻译", "calculate": "计算", "uppercase": "大写",
    "lowercase": "小写", "open": "打开", "close": "关闭",
    "what": "什么", "how": "怎样", "why": "为什么", "it": "它",
    "goodbye": "再见", "bye": "再见", "welcome": "欢迎",
}

# 英 -> 中 短语表（整句/短语优先匹配，译文更自然）
_EN_PHRASES: dict[str, str] = {
    "hello world": "你好世界",
    "good morning": "早上好",
    "good afternoon": "下午好",
    "good evening": "晚上好",
    "thank you": "谢谢你",
    "thanks a lot": "非常感谢",
    "i love you": "我爱你",
    "computer science": "计算机科学",
    "artificial intelligence": "人工智能",
    "final exam": "期末考试",
    "final homework": "期末作业",
    "how are you": "你好吗",
    "what time is it": "现在几点",
    "nice to meet you": "很高兴认识你",
    "see you tomorrow": "明天见",
}

# 中 -> 英 短语表（补充词典无法直译的固定表达）
_ZH_PHRASES: dict[str, str] = {
    "你好世界": "hello world",
    "早上好": "good morning",
    "下午好": "good afternoon",
    "晚上好": "good evening",
    "谢谢你": "thank you",
    "非常感谢": "thanks a lot",
    "我爱你": "I love you",
    "你好吗": "how are you",
    "计算机科学": "computer science",
    "人工智能": "artificial intelligence",
    "期末考试": "final exam",
    "期末作业": "final homework",
    "现在几点": "what time is it",
    "很高兴认识你": "nice to meet you",
    "明天见": "see you tomorrow",
    "我是学生": "I am a student",
    "我是老师": "I am a teacher",
    "今天是": "today is",
}

# 由英中词典反转得到中英词典；一对多时取最先出现的英文词
_ZH_TO_EN: dict[str, str] = {}
for _en, _zh in _EN_TO_ZH.items():
    _ZH_TO_EN.setdefault(_zh, _en)
_ZH_TO_EN.update(_ZH_PHRASES)


def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fff"


def _segment_zh(text: str, max_len: int = 6) -> list[str]:
    """中文正向最大匹配分词，非中文连续片段整体保留。"""
    tokens: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if not _is_cjk(text[i]):
            j = i
            while j < n and not _is_cjk(text[j]):
                j += 1
            chunk = text[i:j].strip()
            if chunk:
                tokens.append(chunk)
            i = j
            continue
        matched = None
        for length in range(min(max_len, n - i), 0, -1):
            candidate = text[i : i + length]
            if candidate in _ZH_TO_EN:
                matched = candidate
                break
        if matched is not None:
            tokens.append(matched)
            i += len(matched)
        else:
            tokens.append(text[i])
            i += 1
    return tokens


def _segment_en(text: str) -> list[str]:
    """英文按单词/数字/空白/标点切分。"""
    return re.findall(r"[A-Za-z]+|\d+|\s+|[^\sA-Za-z\d]", text)


class TranslationSkill(BaseSkill):
    """基于内置词典的中英互译技能（无需联网或第三方依赖）。"""

    name = "translate"
    description = "中英互译（内置离线词典，支持常用词与短语）"
    examples = ("翻译：你好世界", "translate: good morning", "计算机的英文怎么说")
    priority = 10

    _CMD_RE = re.compile(
        r"^(?:翻译|译|translate|中译英|英译中|译成中文|译成英文|"
        r"中文翻译英文|英文翻译中文)\s*[:：]?\s*(.+)$",
        re.IGNORECASE,
    )
    _ASK_RE = re.compile(
        r"^(.+?)\s*(?:的英文(?:是什么|怎么说)?|的中文(?:是什么|怎么说)?|"
        r"英文怎么说|中文怎么说|用英文说|用中文说|in english|in chinese)\s*[?？]?$",
        re.IGNORECASE,
    )

    def match(self, text: str) -> Optional[dict[str, Any]]:
        text = text.strip()
        m = self._CMD_RE.match(text)
        if m:
            direction = None
            head = text[: m.start(1)].lower()
            if any(k in head for k in ("中译英", "译成英文", "中文翻译英文")):
                direction = "zh2en"
            elif any(k in head for k in ("英译中", "译成中文", "英文翻译中文")):
                direction = "en2zh"
            return {"source": m.group(1).strip(), "direction": direction}

        m = self._ASK_RE.match(text)
        if m:
            tail = text[m.end(1) :].lower()
            direction = "zh2en" if any(k in tail for k in ("英文", "english")) else "en2zh"
            return {"source": m.group(1).strip(), "direction": direction}
        return None

    def execute(self, params: dict[str, Any]) -> SkillResult:
        source = params["source"].strip()
        if not source:
            return SkillResult(False, "请输入要翻译的内容，例如：翻译：你好世界")

        direction = params.get("direction")
        if direction is None:
            direction = "zh2en" if any(_is_cjk(ch) for ch in source) else "en2zh"

        # 去掉首尾标点后先尝试整句短语匹配
        core = source.strip(" \t!！。.?？,，\"'“”‘’")
        if direction == "zh2en":
            if core in _ZH_TO_EN:
                return SkillResult(True, f"中译英：{_ZH_TO_EN[core]}")
            words = _segment_zh(core)
            translated: list[str] = []
            unknown: list[str] = []
            for token in words:
                if token in _ZH_TO_EN:
                    translated.append(_ZH_TO_EN[token])
                elif _is_cjk(token[0]):
                    translated.append(token)
                    unknown.append(token)
                else:
                    translated.append(token)
            answer = " ".join(translated).strip()
            label = "中译英"
        else:
            if core.lower() in _EN_PHRASES:
                return SkillResult(True, f"英译中：{_EN_PHRASES[core.lower()]}")
            words = _segment_en(core)
            translated = []
            unknown = []
            for token in words:
                if token.isspace() or re.fullmatch(r"[^\sA-Za-z\d]", token):
                    translated.append(token)
                elif token.lower() in _EN_TO_ZH:
                    translated.append(_EN_TO_ZH[token.lower()])
                else:
                    translated.append(token)
                    unknown.append(token)
            answer = "".join(translated).strip()
            label = "英译中"

        message = f"{label}：{answer}"
        if unknown:
            message += f"\n（提示：以下词未收录于内置词典，已保留原文：{', '.join(dict.fromkeys(unknown))}）"
        return SkillResult(True, message)


# ---------------------------------------------------------------------------
# 技能 2：问候
# ---------------------------------------------------------------------------


class GreetingSkill(BaseSkill):
    """识别中英文问候语，并按当前时段回应。"""

    name = "greeting"
    description = "问候功能（按时段自动回应）"
    examples = ("你好", "hello", "早上好")
    priority = 20

    _RE = re.compile(
        r"^(?:你好|您好|嗨|哈喽|hello|hi|hey|greetings|早上好|上午好|下午好|"
        r"晚上好|good\s+(?:morning|afternoon|evening))[\s!！。.~～]*$",
        re.IGNORECASE,
    )

    def match(self, text: str) -> Optional[dict[str, Any]]:
        if self._RE.match(text.strip()):
            return {"text": text.strip()}
        return None

    def execute(self, params: dict[str, Any]) -> SkillResult:
        hour = datetime.now().hour
        if 5 <= hour < 12:
            period = "早上好"
        elif 12 <= hour < 18:
            period = "下午好"
        else:
            period = "晚上好"
        return SkillResult(
            True,
            f"{period}！我是控制台智能体 ConsoleAgent，很高兴为你服务。\n"
            "输入 help 查看我支持的全部功能。",
        )


# ---------------------------------------------------------------------------
# 技能 3：查看当前时间
# ---------------------------------------------------------------------------


class TimeSkill(BaseSkill):
    """返回当前系统日期、星期与时间。"""

    name = "time"
    description = "查看当前日期和时间"
    examples = ("现在几点", "当前时间", "time")
    priority = 30

    _KEYWORDS = (
        "现在几点", "当前时间", "当前日期", "今天几号", "今天日期",
        "几点了", "时间", "日期", "what time", "current time", "date", "time",
    )
    _WEEKDAYS = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")

    def match(self, text: str) -> Optional[dict[str, Any]]:
        lowered = text.strip().lower()
        if any(keyword in lowered for keyword in self._KEYWORDS):
            return {"text": text.strip()}
        return None

    def execute(self, params: dict[str, Any]) -> SkillResult:
        now = datetime.now()
        pretty = (
            f"{now.year}年{now.month}月{now.day}日 "
            f"{self._WEEKDAYS[now.weekday()]} "
            f"{now.hour:02d}:{now.minute:02d}:{now.second:02d}"
        )
        return SkillResult(
            True,
            f"当前时间：{pretty}\nISO 格式：{now.strftime('%Y-%m-%d %H:%M:%S')}",
            data={"iso": now.strftime("%Y-%m-%d %H:%M:%S")},
        )


# ---------------------------------------------------------------------------
# 技能 4：四则运算（基于 AST 的安全求值，不使用 eval）
# ---------------------------------------------------------------------------

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000}


def _cn_to_int(text: str) -> Optional[int]:
    """将简单的中文数字（如 三、十二、二百零五）转换为整数。"""
    if not text or any(ch not in _CN_DIGITS and ch not in _CN_UNITS for ch in text):
        return None
    total, section, number = 0, 0, 0
    for ch in text:
        if ch in _CN_DIGITS:
            number = _CN_DIGITS[ch]
        else:
            unit = _CN_UNITS[ch]
            if number == 0 and unit == 10:
                number = 1
            section += number * unit
            number = 0
    return total + section + number


def _normalize_expression(expr: str) -> str:
    """把中文数字、中文运算符与全角符号规范化为可解析的算术表达式。"""
    trans = str.maketrans("＋－×÷（）＝", "+-*/()=")
    expr = expr.translate(trans)
    expr = expr.replace("除以", "/").replace("加", "+").replace("减", "-")
    expr = expr.replace("乘以", "*").replace("乘", "*").replace("除", "/")
    expr = expr.replace(" ", "")

    # 替换中文数字片段（如 "三加五" -> "3+5"）
    def _replace_cn(match: re.Match[str]) -> str:
        value = _cn_to_int(match.group(0))
        return str(value) if value is not None else match.group(0)

    expr = re.sub(r"[零〇一二两三四五六七八九十百千]+", _replace_cn, expr)
    return expr


def _eval_ast(node: ast.AST) -> float:
    """仅允许数字、正负号与加减乘除四种二元运算，杜绝任意代码执行。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _eval_ast(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    raise ValueError("仅支持数字与加(+)、减(-)、乘(*)、除(/)运算")


def safe_calculate(expression: str) -> float:
    """对外暴露的安全四则运算函数。"""
    normalized = _normalize_expression(expression)
    if not normalized:
        raise ValueError("表达式为空")
    tree = ast.parse(normalized, mode="eval")
    return _eval_ast(tree.body)


class CalculatorSkill(BaseSkill):
    """支持加减乘除、小数、中文运算符与简单中文数字的计算技能。"""

    name = "calculator"
    description = "四则运算（加减乘除，支持小数与中文数字）"
    examples = ("计算 12 + 8 * 3", "10 / 4", "三加五")
    priority = 40

    _PREFIX_RE = re.compile(
        r"^(?:请|帮我)?\s*(?:计算|算一下|帮我算|算|calc(?:ulate)?)\s*[:：]?\s*",
        re.IGNORECASE,
    )

    def match(self, text: str) -> Optional[dict[str, Any]]:
        text = text.strip()
        if any(word in text for word in ("时间", "几点", "日期", "翻译")):
            return None
        cleaned = self._PREFIX_RE.sub("", text)
        cleaned = re.sub(r"[=？?。\s]+$", "", cleaned).strip()
        # 排除纯日期，避免 "2026-12-22" 被当成减法
        if re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", cleaned):
            return None
        has_operand = bool(re.search(r"\d|[零〇一二两三四五六七八九十百千]", cleaned))
        has_operator = bool(re.search(r"[+\-*/＋－×÷]|加|减|乘|除", cleaned))
        if has_operand and has_operator:
            return {"expression": cleaned}
        return None

    def execute(self, params: dict[str, Any]) -> SkillResult:
        expr = params["expression"]
        try:
            value = safe_calculate(expr)
        except ZeroDivisionError:
            return SkillResult(False, "计算失败：除数不能为 0")
        except (SyntaxError, ValueError, TypeError) as exc:
            return SkillResult(False, f"无法解析表达式「{expr}」：{exc}")
        shown = int(value) if value.is_integer() else round(value, 10)
        return SkillResult(True, f"{expr} = {shown}", data={"value": shown})


# ---------------------------------------------------------------------------
# 技能 5：英文大小写转换
# ---------------------------------------------------------------------------


class CaseSkill(BaseSkill):
    """英文大小写转换：全大写、全小写、首字母大写、大小写互换。"""

    name = "case"
    description = "英文大小写转换（大写 / 小写 / 首字母大写 / 大小写互换）"
    examples = ("转大写 hello world", "小写：PYTHON", "首字母大写 hello python")
    priority = 50

    # 只从开头剥离一次指令前缀，避免误删目标文本中的 "upper"/"大写" 等词
    _CMD_RE = re.compile(
        r"^\s*(?:请|帮我)?\s*(?:把|将)?\s*"
        r"(?:转换为|转成|转为|换成|改为|变成|转|改|变)?\s*"
        r"(?:大小写互换|互换大小写|反转大小写|首字母大写|标题格式|标题|"
        r"全大写|全小写|大写|小写|uppercase|upper|lowercase|lower|titlecase|title|swapcase)"
        r"\s*[:：,，]?\s*",
        re.IGNORECASE,
    )

    def _detect_mode(self, text: str) -> Optional[str]:
        lower = text.lower()
        if any(k in text for k in ("大小写互换", "互换大小写", "反转大小写")) or "swapcase" in lower:
            return "swapcase"
        if any(k in text for k in ("首字母大写", "标题")) or re.search(r"\btitlecase?\b", lower):
            return "title"
        if "大写" in text or re.search(r"\bupper(?:case)?\b", lower):
            return "upper"
        if "小写" in text or re.search(r"\blower(?:case)?\b", lower):
            return "lower"
        return None

    def match(self, text: str) -> Optional[dict[str, Any]]:
        mode = self._detect_mode(text)
        if mode is None:
            return None
        m = self._CMD_RE.match(text)
        target = (text[m.end() :] if m else text).strip().strip("\"'“”‘’")
        return {"mode": mode, "text": target}

    def execute(self, params: dict[str, Any]) -> SkillResult:
        target = params["text"]
        if not target:
            return SkillResult(False, "请提供要转换的英文文本，例如：转大写 hello world")
        mode = params["mode"]
        converters = {
            "upper": (str.upper, "全大写"),
            "lower": (str.lower, "全小写"),
            "title": (str.title, "首字母大写"),
            "swapcase": (str.swapcase, "大小写互换"),
        }
        func, label = converters[mode]
        return SkillResult(True, f"{label}：{func(target)}", data={"result": func(target)})
