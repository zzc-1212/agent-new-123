# -*- coding: utf-8 -*-
"""
agent.py —— 智能体层（Agent Layer / 控制核心）

职责：
    1. 提供控制台交互循环（输入 -> 理解 -> 调度 -> 输出）
    2. 处理会话级控制命令：help / quit
    3. 根据用户意图从 SkillRegistry 中选择并调用相应技能
    4. 对未识别输入给出引导，不直接崩溃

本文件不实现任何具体业务能力，所有功能均由 skill.py 中的技能提供，
体现了「Agent 负责调度，Skill 负责执行」的分层设计。

运行方式：
    python agent.py                  # 进入交互模式
    python agent.py -c "计算 1+2"    # 单次执行（便于测试/演示）
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from skill import BaseSkill, SkillRegistry, SkillResult, create_default_registry

BANNER = "=" * 56
WELCOME = (
    f"{BANNER}\n"
    "  欢迎使用 ConsoleAgent —— 基于 Agent + Skill 架构的控制台智能体\n"
    f"{BANNER}\n"
    "  输入 help 查看全部指令，输入 quit 退出程序。"
)


class ConsoleAgent:
    """控制台智能体：负责对话控制与技能调度。"""

    def __init__(self, registry: Optional[SkillRegistry] = None) -> None:
        self.registry = registry if registry is not None else create_default_registry()
        self.running = True

    def help_text(self) -> str:
        """根据已注册技能动态生成帮助信息，新增技能后无需手动改帮助文档。"""
        lines = [
            "可用指令说明：",
            "  help                 查看本帮助信息",
            "  quit                 退出程序",
            "",
            "已注册技能：",
        ]
        for index, skill in enumerate(self.registry.skills, start=1):
            lines.append(f"  {index}. [{skill.name}] {skill.description}")
            for example in skill.examples:
                lines.append(f"       示例：{example}")
        lines.append("")
        lines.append("提示：输入内容后按回车执行；支持中英文指令。")
        return "\n".join(lines)

    def handle(self, user_input: str) -> SkillResult:
        """处理单条用户输入，返回统一的 SkillResult。"""
        text = user_input.strip()
        if not text:
            return SkillResult(False, "输入为空，请输入指令；输入 help 查看说明。")

        lowered = text.lower()
        if lowered in ("help", "?", "帮助"):
            return SkillResult(True, self.help_text())
        if lowered in ("quit", "exit", "q", "退出"):
            self.running = False
            return SkillResult(True, "再见！感谢使用 ConsoleAgent。")

        result = self.registry.dispatch(text)
        if result is not None:
            return result

        return SkillResult(
            False,
            f"抱歉，我暂时无法理解「{text}」。\n"
            "输入 help 查看我支持的全部功能，例如：翻译：你好、计算 1+2、现在几点。",
        )

    def register_skill(self, skill: BaseSkill) -> None:
        """支持在运行时动态扩展新技能。"""
        self.registry.register(skill)

    def run(self) -> None:
        """启动控制台交互循环。"""
        print(WELCOME)
        while self.running:
            try:
                user_input = input("\nAgent> ")
            except (EOFError, KeyboardInterrupt):
                print("\n再见！感谢使用 ConsoleAgent。")
                break
            result = self.handle(user_input)
            print(result.message)


def _configure_utf8() -> None:
    """尽量保证 Windows 控制台下中文输出不乱码。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (AttributeError, ValueError, OSError):
                pass


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ConsoleAgent 控制台智能体")
    parser.add_argument("-c", "--command", help="单次执行一条指令后退出")
    parser.add_argument("--list-skills", action="store_true", help="列出已注册技能")
    args = parser.parse_args(argv)

    _configure_utf8()
    agent = ConsoleAgent()

    if args.list_skills:
        for skill in agent.registry.skills:
            print(f"[{skill.name}] {skill.description}")
        return 0
    if args.command is not None:
        print(agent.handle(args.command).message)
        return 0
    agent.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
