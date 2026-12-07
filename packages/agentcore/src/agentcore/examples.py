from .registry import Tool, ToolArguments, ToolRegistry


class TextLengthArguments(ToolArguments):
    text: str


def text_length(arguments: TextLengthArguments) -> dict[str, int]:
    return {"length": len(arguments.text)}


def create_example_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(Tool("text_length", "按 Unicode 码点统计文本长度。", TextLengthArguments, text_length))
    return registry
