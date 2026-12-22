# 计算机课程期末作业实验报告

## 题目：基于 Agent + Skill 架构的控制台交互智能体

| 项目 | 内容 |
| --- | --- |
| 项目名称 | ConsoleAgent |
| 实现语言 | Python 3.13（兼容 3.8+） |
| 运行环境 | Windows / Python 标准库，无第三方依赖，可离线运行 |
| 交付文件 | `agent.py`、`skill.py`、`test_agent.py`、`README.md`、`REPORT.md`、`.gitignore` |

---

## 一、实验目的

1. 理解智能体（Agent）与技能（Skill）分层解耦的设计思想，掌握「意图识别 → 技能调度 → 结果返回」的基本工作流程。
2. 能够使用面向对象方法（抽象基类、注册表、策略分发）实现可扩展的插件式技能管理。
3. 综合运用正则表达式、AST 语法树、字符串处理与单元测试等 Python 基础技术，完成一个可演示、可测试的完整控制台程序。

## 二、需求分析

实现一个控制台交互智能体，用户输入一行指令后，程序自动识别意图并调用对应功能，输出结果；直到输入 `quit` 退出，`help` 可查看指令说明。具体功能包括：

| 编号 | 功能 | 说明 |
| --- | --- | --- |
| F1 | 中英互译 | 支持中文→英文、英文→中文，含常用词与短语 |
| F2 | 四则运算 | 支持加、减、乘、除，含小数、括号、中文运算符与中文数字 |
| F3 | 查看当前时间 | 输出当前日期、星期、时间 |
| F4 | 英文大小写转换 | 全大写、全小写、首字母大写、大小写互换 |
| F5 | 问候 | 识别中英文问候，按时段回应 |
| F6 | 系统指令 | `help` 查看帮助，`quit` 退出；无法识别时给出友好提示 |

非功能需求：仅使用标准库、离线可用；单个技能异常不影响整体运行；防除零、防代码注入；新增技能无需修改调度核心。

## 三、总体设计

### 3.1 分层架构

系统分为 **智能体层（Agent Layer）** 与 **技能层（Skill Layer）**：

- **Agent 层（`agent.py`）**：`ConsoleAgent` 维护交互循环，处理 `help`/`quit` 等会话级命令，并将其余输入委托给 `SkillRegistry.dispatch()`；捕获空输入与未知意图，给出引导提示。
- **Skill 层（`skill.py`）**：定义抽象基类 `BaseSkill`、结果数据类 `SkillResult`、注册表 `SkillRegistry`，以及 5 个具体技能类。每个技能通过 `match(text)` 声明自己能处理的输入并返回解析参数，通过 `execute(params)` 执行能力。

```mermaid
flowchart TD
    A[用户输入] --> B{ConsoleAgent.handle}
    B -->|help / quit| C[会话控制]
    B -->|业务指令| D[SkillRegistry.dispatch]
    D --> E[按 priority 遍历技能]
    E --> F{skill.match 命中?}
    F -->|否| E
    F -->|是| G[skill.execute params]
    G --> H[SkillResult]
    H --> I[控制台输出]
    E -->|全部未命中| J[未知指令提示]
```

```mermaid
classDiagram
    class BaseSkill {
        <<abstract>>
        +name: str
        +description: str
        +priority: int
        +match(text) Optional~dict~
        +execute(params) SkillResult
        +handle(text) Optional~SkillResult~
    }
    class SkillRegistry {
        -_skills: dict
        +register(skill)
        +dispatch(text) Optional~SkillResult~
        +skills: list
    }
    class SkillResult {
        +success: bool
        +message: str
        +skill_name: str
        +data: Any
    }
    class ConsoleAgent {
        +registry: SkillRegistry
        +handle(text) SkillResult
        +help_text() str
        +run()
    }
    ConsoleAgent --> SkillRegistry
    SkillRegistry o-- BaseSkill
    BaseSkill ..> SkillResult
    BaseSkill <|-- TranslationSkill
    BaseSkill <|-- GreetingSkill
    BaseSkill <|-- TimeSkill
    BaseSkill <|-- CalculatorSkill
    BaseSkill <|-- CaseSkill
```

### 3.2 关键设计决策

1. **统一接口 + 注册表**：所有技能继承 `BaseSkill`，由 `SkillRegistry` 按 `priority` 升序匹配。这样 Agent 不依赖任何具体技能类，符合开闭原则与依赖倒置思想。
2. **优先级机制**：翻译技能优先级最高（10），避免 `翻译：1+1` 被计算器抢先匹配；问候、时间、计算器、大小写转换依次排列。
3. **异常隔离**：`BaseSkill.handle()` 统一捕获执行异常并转为 `SkillResult(success=False, ...)`，单个技能出错不会导致程序崩溃。
4. **帮助信息动态生成**：`ConsoleAgent.help_text()` 遍历注册表生成说明，新增技能后 `help` 自动包含新功能。
5. **测试友好**：`handle(text)` 返回结构化 `SkillResult` 而非直接打印，同时提供 `-c/--command` 单次执行参数，便于自动化测试与演示。

## 四、详细设计与核心算法

### 4.1 中英互译（TranslationSkill）

- **词典构建**：内置 100 条英汉基础词、15 条英汉短语与 18 条中英固定表达；中文词典由英文词典反转生成并补充固定短语，保证双向一致性。
- **翻译流程**：先按显式指令词（翻译 / translate / 中译英 / 的英文怎么说等）判定方向；未显式指定时按源文本是否含汉字自动判断。随后优先做整句短语匹配，未命中则分词逐词翻译。
- **分词策略**：中文采用**正向最大匹配（FMM）**，最大词长 6 字，连续非汉字片段整体保留；英文按 `[A-Za-z]+|\d+|\s+|标点` 切分，单词先查原形再查小写形式。
- **未登录词处理**：词典未收录的词保留原文，并在输出末尾提示，便于用户补充词典。

### 4.2 四则运算（CalculatorSkill）

- **输入规范化**：全角符号转半角，中文运算符（加、减、乘、乘以、除、除以）转 `+ - * /`，中文数字（如「三」「十二」「二百零五」）通过 `_cn_to_int()` 转为阿拉伯数字，并排除 `YYYY-MM-DD` 形式的日期避免误判。
- **安全求值**：不使用 `eval()`，而是用 `ast.parse(expr, mode="eval")` 生成语法树，仅允许 `Constant(int/float)`、`UnaryOp(UAdd/USub)` 与 `BinOp(Add/Sub/Mult/Div)` 四类节点；其余节点（函数调用、属性访问、导入等）一律抛出 `ValueError`。
- **异常处理**：单独捕获 `ZeroDivisionError` 返回「除数不能为 0」，语法错误转为友好提示；结果为整数时去除 `.0`。

### 4.3 时间与大小写转换

- **TimeSkill**：调用 `datetime.now()`，输出「YYYY年M月D日 星期X HH:MM:SS」及 ISO 格式字符串。
- **CaseSkill**：先按关键词检测转换模式（互换 > 首字母大写/标题 > 大写 > 小写的判定顺序，避免「首字母大写」被误判为「大写」），再用锚定开头的正则仅剥离一次指令前缀，防止误删目标文本中的 `upper` / `大写` 等词，最后调用 `str.upper/lower/title/swapcase`。

### 4.4 问候与智能体控制

- **GreetingSkill**：整句正则匹配问候语，依据 `datetime.now().hour` 划分 5–12 点、12–18 点、其余时段，分别回应早上好 / 下午好 / 晚上好。
- **ConsoleAgent**：`run()` 循环读取 `input()`，捕获 `EOFError` / `KeyboardInterrupt` 实现优雅退出；`help` 与 `quit` 由 Agent 直接处理，保证控制命令优先级最高。

## 五、测试与运行验证

### 5.1 单元测试

执行 `python -m unittest test_agent.py -v`，共 **17 个测试用例全部通过**（Ran 17 tests, OK）：

| 测试模块 | 用例数 | 覆盖内容 |
| --- | --- | --- |
| `TestTranslationSkill` | 4 | 中译英短语、英译中短语、问句方向识别、未登录词提示 |
| `TestCalculatorSkill` | 4 | 优先级与小数、中文数字与运算符、除零、注入表达式拦截与日期排除 |
| `TestCaseSkill` | 3 | 全大写/全小写、首字母大写/大小写互换、目标文本保护 |
| `TestGreetingAndTime` | 2 | 中英文问候、时间格式 |
| `TestAgent` | 4 | 技能注册完整性、help/quit、7 组路由分发、运行时动态扩展技能 |

### 5.2 控制台交互演示（节选）

```text
$ python agent.py
========================================================
  欢迎使用 ConsoleAgent —— 基于 Agent + Skill 架构的控制台智能体
========================================================
  输入 help 查看全部指令，输入 quit 退出程序。

Agent> 你好
下午好！我是控制台智能体 ConsoleAgent，很高兴为你服务。
输入 help 查看我支持的全部功能。

Agent> 翻译：你好世界
中译英：hello world

Agent> translate: computer science
英译中：计算机科学

Agent> 计算 12 + 8 * 3
12 + 8 * 3 = 36

Agent> 三加五
三加五 = 8

Agent> 10 / 0
计算失败：除数不能为 0

Agent> 现在几点
当前时间：2026年12月22日 星期二 15:07:29
ISO 格式：2026-12-22 15:07:29

Agent> 转大写 hello world
全大写：HELLO WORLD

Agent> 首字母大写 hello python
首字母大写：Hello Python

Agent> 今天天气怎么样
抱歉，我暂时无法理解「今天天气怎么样」。
输入 help 查看我支持的全部功能，例如：翻译：你好、计算 1+2、现在几点。

Agent> quit
再见！感谢使用 ConsoleAgent。
```

## 六、设计亮点与改进方向

**亮点**

1. 架构清晰：Agent 与 Skill 完全解耦，注册表 + 抽象基类使扩展成本极低，动态注册能力已通过测试验证。
2. 安全规范：计算器拒绝 `eval`，通过 AST 白名单杜绝任意代码执行；技能异常统一兜底。
3. 零依赖、离线可用：不调用外部 API，避免网络波动与密钥配置问题，课堂演示稳定。
4. 可测试性强：核心方法返回结构化结果，17 个单元测试覆盖正常、边界与异常场景。

**不足与改进方向**

1. 翻译依赖内置词典，未收录词只能保留原文；后续可接入机器翻译 API 或本地词向量模型，并保留离线模式作为降级方案。
2. 意图识别基于关键词与正则，对口语化、多意图复合句支持有限；后续可引入大模型意图分类或模糊匹配打分机制。
3. 计算器暂不支持幂运算、函数（如 sqrt）与变量；可在 AST 白名单中安全扩展。
4. 交互历史与日志未持久化；可增加会话记录与命令历史功能。

## 七、实验总结

本次实验实现了一个完整的控制台智能体 ConsoleAgent，涵盖中英互译、四则运算、查看时间、英文大小写转换和问候五项功能，并支持 `help` / `quit` 会话控制。通过「Agent 负责调度、Skill 负责执行」的分层结构，程序具备良好的可扩展性与可维护性；借助 `SkillRegistry` 与 `BaseSkill` 抽象接口，新增功能无需修改核心调度代码。同时，使用 AST 白名单求值替代 `eval`、以单元测试覆盖边界情况，体现了基本的安全意识与工程规范。该实现仅依赖 Python 标准库，可直接运行并通过 `python -m unittest` 验证，达到了课程设计要求。
