# -*- coding: utf-8 -*-
"""test_agent.py —— 智能体与技能模块的单元测试（unittest，无需安装依赖）。"""

import unittest

from agent import ConsoleAgent
from skill import (
    BaseSkill,
    CalculatorSkill,
    CaseSkill,
    GreetingSkill,
    SkillResult,
    TimeSkill,
    TranslationSkill,
    create_default_registry,
    safe_calculate,
)


class TestTranslationSkill(unittest.TestCase):
    def setUp(self):
        self.skill = TranslationSkill()

    def test_zh_to_en_phrase(self):
        res = self.skill.handle("翻译：你好世界")
        self.assertIsNotNone(res)
        self.assertTrue(res.success)
        self.assertIn("hello world", res.message.lower())

    def test_en_to_zh_phrase(self):
        res = self.skill.handle("translate: good morning")
        self.assertIsNotNone(res)
        self.assertTrue(res.success)
        self.assertIn("早上好", res.message)

    def test_ask_direction(self):
        res = self.skill.handle("计算机的英文怎么说")
        self.assertIsNotNone(res)
        self.assertIn("computer", res.message.lower())

        res2 = self.skill.handle("final exam 的中文是什么")
        self.assertIsNotNone(res2)
        self.assertIn("期末考试", res2.message)

    def test_unknown_word_kept(self):
        res = self.skill.handle("翻译：你好 量子纠纠缠")
        self.assertIsNotNone(res)
        self.assertTrue(res.success)
        self.assertIn("未收录", res.message)


class TestCalculatorSkill(unittest.TestCase):
    def setUp(self):
        self.skill = CalculatorSkill()

    def test_basic_arithmetic(self):
        self.assertEqual(safe_calculate("1+2*3"), 7.0)
        self.assertEqual(safe_calculate("10/4"), 2.5)
        self.assertAlmostEqual(safe_calculate("(1+2)*3.5"), 10.5)

    def test_chinese_operators_and_numbers(self):
        res = self.skill.handle("三加五")
        self.assertIsNotNone(res)
        self.assertIn("= 8", res.message)

        res2 = self.skill.handle("计算 十二除以四")
        self.assertIsNotNone(res2)
        self.assertIn("= 3", res2.message)

    def test_division_by_zero(self):
        res = self.skill.handle("10 / 0")
        self.assertIsNotNone(res)
        self.assertFalse(res.success)
        self.assertIn("除数不能为 0", res.message)

    def test_unsafe_expression_rejected(self):
        with self.assertRaises((SyntaxError, ValueError)):
            safe_calculate("__import__('os').system('echo hacked')")
        self.assertIsNone(self.skill.handle("2026-12-22"))  # 日期不误判为减法


class TestCaseSkill(unittest.TestCase):
    def setUp(self):
        self.skill = CaseSkill()

    def test_upper_and_lower(self):
        res = self.skill.handle("转大写 hello world")
        self.assertEqual(res.data["result"], "HELLO WORLD")
        res2 = self.skill.handle("小写：PYTHON")
        self.assertEqual(res2.data["result"], "python")

    def test_title_and_swap(self):
        res = self.skill.handle("首字母大写 hello python")
        self.assertEqual(res.data["result"], "Hello Python")
        res2 = self.skill.handle("大小写互换 AbC")
        self.assertEqual(res2.data["result"], "aBc")

    def test_target_text_not_stripped(self):
        res = self.skill.handle("转大写 upper case")
        self.assertEqual(res.data["result"], "UPPER CASE")


class TestGreetingAndTime(unittest.TestCase):
    def test_greeting(self):
        skill = GreetingSkill()
        for text in ("你好", "hello!", "早上好", "hi~"):
            res = skill.handle(text)
            self.assertIsNotNone(res)
            self.assertTrue(res.success)
            self.assertIn("help", res.message)

    def test_time(self):
        res = TimeSkill().handle("现在几点")
        self.assertIsNotNone(res)
        self.assertTrue(res.success)
        self.assertIn("当前时间", res.message)


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.agent = ConsoleAgent()

    def test_registry_contains_five_skills(self):
        names = {s.name for s in self.agent.registry.skills}
        self.assertEqual(names, {"translate", "greeting", "time", "calculator", "case"})

    def test_help_and_quit(self):
        res = self.agent.handle("help")
        self.assertTrue(res.success)
        for keyword in ("quit", "中英互译", "四则运算", "当前日期和时间", "大小写转换", "问候"):
            self.assertIn(keyword, res.message)
        quit_res = self.agent.handle("quit")
        self.assertTrue(quit_res.success)
        self.assertFalse(self.agent.running)

    def test_dispatch_all_functions(self):
        cases = {
            "翻译：你好": True,
            "计算 6 * 7": True,
            "当前时间": True,
            "转小写 HELLO": True,
            "你好": True,
            "随便说一句奇怪的话": False,
            "   ": False,
        }
        for user_input, expected in cases.items():
            with self.subTest(user_input=user_input):
                self.assertEqual(self.agent.handle(user_input).success, expected)

    def test_dynamic_skill_registration(self):
        class EchoSkill(BaseSkill):
            name = "echo"
            description = "回显测试技能"
            priority = 1

            def match(self, text):
                return {"text": text} if text.startswith("echo ") else None

            def execute(self, params):
                return SkillResult(True, params["text"][5:])

        self.agent.register_skill(EchoSkill())
        self.assertEqual(self.agent.handle("echo hi").message, "hi")


if __name__ == "__main__":
    unittest.main(verbosity=2)
