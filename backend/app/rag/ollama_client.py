from app.llm import LLMService


class OllamaService:
    """
    Совместимый shim для старых импортов.
    Новая архитектура использует app.llm.LLMService с ролями моделей и provider abstraction.
    """

    def __init__(self) -> None:
        self.service = LLMService()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.service.embed(texts)

    def answer_question(self, question: str, context_blocks: list[str]) -> str:
        return self.service.answer_from_context(question, context_blocks)

    def plan_tool(self, question: str, tool_catalog: str) -> str:
        return self.service.run_planner(question, tool_catalog, collection_available=True)

    def summarize_tool_result(self, question: str, tool_result: dict) -> str:
        return self.service.summarize_tool_result(question, tool_result)
