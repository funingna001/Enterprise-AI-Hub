import unittest
from dataclasses import replace
from unittest.mock import Mock

from pydantic import ValidationError

from agentcore import Tool, ToolArguments, ToolRegistry, create_example_registry


class ProbeArguments(ToolArguments):
    count: int


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.execute = Mock(return_value={"ok": True})
        self.tool = Tool("probe", "记录测试调用。", ProbeArguments, self.execute)
        self.registry = ToolRegistry()
        self.registry.register(self.tool)

    def test_read_only_example(self):
        registry = create_example_registry()
        for text, expected in [("任务十", 3), ("", 0), ("A😀", 2)]:
            with self.subTest(text=text):
                self.assertEqual(registry.invoke("text_length", {"text": text}), {"length": expected})

    def test_descriptions_follow_each_registered_model(self):
        registry = create_example_registry()
        registry.register(self.tool)
        example, probe = registry.describe()
        self.assertEqual(example["name"], "text_length")
        self.assertEqual(example["parameters"]["required"], ["text"])
        self.assertEqual(example["parameters"]["properties"]["text"]["type"], "string")
        self.assertFalse(example["parameters"]["additionalProperties"])
        self.assertEqual(probe, {"name": "probe", "description": self.tool.description,
                                 "parameters": ProbeArguments.model_json_schema()})
        self.assertEqual(registry.invoke("probe", {"count": 1}), {"ok": True})
        self.execute.assert_called_once_with(ProbeArguments(count=1))

    def test_unknown_tool(self):
        with self.assertRaisesRegex(LookupError, "未知工具: missing"):
            self.registry.invoke("missing", {"count": 1})
        self.execute.assert_not_called()

    def test_duplicate_registration_preserves_original(self):
        replacement = Mock()
        with self.assertRaisesRegex(ValueError, "工具已注册: probe"):
            self.registry.register(replace(self.tool, execute=replacement))
        self.execute.assert_not_called()
        self.registry.invoke("probe", {"count": 1})
        self.execute.assert_called_once_with(ProbeArguments(count=1))
        replacement.assert_not_called()

    def test_invalid_fields_never_reach_handler(self):
        cases = [
            ({}, "count", "missing"),
            ({"count": "1"}, "count", "int_type"),
            ({"count": True}, "count", "int_type"),
            ({"count": 1, "actor_id": 8}, "actor_id", "extra_forbidden"),
        ]
        for arguments, field, code in cases:
            with self.subTest(arguments=arguments), self.assertRaises(ValidationError) as error:
                self.registry.invoke("probe", arguments)
            detail = error.exception.errors()[0]
            self.assertEqual((detail["loc"], detail["type"]), ((field,), code))
        self.execute.assert_not_called()

    def test_arguments_must_be_an_object(self):
        with self.assertRaisesRegex(TypeError, "工具参数必须是对象"):
            self.registry.invoke("probe", [1])
        self.execute.assert_not_called()

    def test_invalid_definitions_do_not_enter_registry(self):
        for changes, error in [
            ({"name": " "}, ValueError),
            ({"name": "other", "description": ""}, ValueError),
            ({"name": "other", "parameters": dict}, TypeError),
            ({"name": "other", "execute": None}, TypeError),
        ]:
            with self.subTest(changes=changes), self.assertRaises(error):
                self.registry.register(replace(self.tool, **changes))
        self.assertEqual([item["name"] for item in self.registry.describe()], ["probe"])
        self.execute.assert_not_called()
