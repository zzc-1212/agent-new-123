# ConsoleAgent —— 基于 Agent + Skill 架构的控制台智能体

一个面向计算机课程期末作业的 Python 控制台交互智能体。采用 **Agent（调度层）与 Skill（能力层）分离** 的设计，仅依赖 Python 标准库，无需安装第三方包、无需联网即可运行。

## 功能一览

| 功能 | 技能类 | 示例输入 |
| --- | --- | --- |
| 中英互译 | `TranslationSkill` | `翻译：你好世界`、`translate: good morning`、`计算机的英文怎么说` |
| 四则运算 | `CalculatorSkill` | `计算 12 + 8 * 3`、`10 / 4`、`三加五` |
| 查看当前时间 | `TimeSkill` | `现在几点`、`当前时间`、`time` |
| 英文大小写转换 | `CaseSkill` | `转大写 hello world`、`小写：PYTHON`、`首字母大写 hello python` |
| 问候 | `GreetingSkill` | `你好`、`hello`、`早上好` |

会话控制：`help` 查看全部指令说明，`quit` 退出程序（也支持 `exit` / `q`）。

## 目录结构

```text
console-agent/
├── agent.py          # 智能体层：对话循环、help/quit 控制、意图分发
├── skill.py          # 技能层：BaseSkill、SkillRegistry 与 5 个具体技能
├── test_agent.py     # unittest 单元测试（17 个用例）
├── README.md         # 本文件：使用说明与扩展指南
├── REPORT.md         # 实验报告：需求分析、设计、测试与总结
└── .gitignore        # Python 项目忽略规则
```

## 快速开始

环境要求：**Python 3.8+**（推荐 3.10 及以上，已在 Python 3.13 验证），无第三方依赖。

```bash
# 1. 进入项目目录
cd console-agent

# 2. 启动交互模式
python agent.py

# 3. 单次执行一条指令（便于快速验证）
python agent.py -c "计算 12 + 8 * 3"

# 4. 查看已注册技能
python agent.py --list-skills

# 5. 运行单元测试
python -m unittest test_agent.py -v
```

> **Windows 中文乱码**：若终端显示为乱码，可先执行 `chcp 65001` 切换 UTF-8 代码页；程序内部已尝试将标准输出设为 UTF-8。

## 指令速查

**1. 中英互译**（内置离线词典，短语优先 + 中文正向最大匹配分词；未收录词保留原文并提示）

```text
翻译：你好世界
翻译：期末作业
translate: computer science
translate: thank you
计算机的英文怎么说
final exam 的中文是什么
中译英：人工智能
英译中：artificial intelligence
```

**2. 四则运算**（基于 AST 的安全求值，不使用 `eval`；支持小数、括号、中文运算符与中文数字）

```text
计算 1 + 2 * 3
(1 + 2) * 3.5
10 / 4
三加五
十二除以四
10 / 0        # 会提示「除数不能为 0」
```

**3. 当前时间**（返回本地日期、星期、时分秒及 ISO 格式）

```text
现在几点
当前时间
今天几号
time
```

**4. 英文大小写转换**

```text
转大写 hello world
小写：PYTHON
首字母大写 hello python
大小写互换 AbC
upper hello
```

**5. 问候**（根据当前时段自动回应早上好 / 下午好 / 晚上好）

```text
你好
hello!
早上好
```

**6. 会话控制**

```text
help      # 动态生成帮助信息（自动包含所有已注册技能）
quit      # 退出程序
```

## 架构设计

```text
用户输入
   │
   ▼
┌─────────────────────────────┐
│  agent.py  ConsoleAgent     │  ← 控制层：help/quit、交互循环、异常兜底
│  handle() → registry.dispatch()
└──────────────┬──────────────┘
               │ 按 priority 依次尝试 match()
               ▼
┌─────────────────────────────┐
│  skill.py  SkillRegistry    │  ← 注册表：登记、排序、分发
└──────────────┬──────────────┘
               │
   ┌───────────┼───────────┬──────────────┬─────────────┐
   ▼           ▼           ▼              ▼             ▼
Translation  Greeting     Time        Calculator      Case
   └───────────┴───────────┴──────────────┴─────────────┘
      每个技能：match(text) → 参数 → execute(params) → SkillResult
```

- **职责分离**：`agent.py` 只负责流程控制与调度，不包含任何业务规则；`skill.py` 只负责单一能力，不感知对话循环。
- **开闭原则**：新增能力只需继承 `BaseSkill` 并注册，无需改动 `agent.py`，帮助信息也会自动更新。
- **统一结果模型**：所有技能返回 `SkillResult(success, message, skill_name, data)`，便于测试与上层扩展。
- **安全边界**：计算器使用 `ast.parse` 白名单求值，拒绝函数调用、属性访问等任意代码，避免 `eval` 注入风险。

## 如何扩展新技能

在 `skill.py` 中新增一个类，并在 `create_default_registry()` 中注册即可：

```python
class EchoSkill(BaseSkill):
    name = "echo"
    description = "回显输入内容"
    examples = ("echo hello",)
    priority = 60

    def match(self, text: str):
        return {"text": text[5:]} if text.startswith("echo ") else None

    def execute(self, params: dict) -> SkillResult:
        return SkillResult(True, f"复述：{params['text']}")
```

运行时也可以直接调用 `agent.register_skill(EchoSkill())` 动态扩展（见 `test_agent.py` 中的测试用例）。

## 上传到 GitHub

```bash
git init
git add .
git commit -m "feat: console agent with pluggable skills"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

建议仓库描述中注明：*A console agent with pluggable skills (translation, calculator, time, case conversion, greeting) for computer science final project.*

## 常见问题

- **提示「无法理解」**：请对照 `help` 中的示例调整指令格式，例如翻译使用 `翻译：内容`、大小写转换把指令词放在文本前。
- **翻译结果有原文残留**：内置词典用于离线演示，未收录词会原样保留并给出提示；可在 `skill.py` 的 `_EN_TO_ZH` / `_ZH_PHRASES` 中补充词条。
- **测试如何运行**：`python -m unittest test_agent.py -v`，应看到 `Ran 17 tests ... OK`。
