from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.llm import LLMService
from app.schemas import PlannerEntity, PlannerOutput
from app.services.port_ops_client import PortOpsClient


TOOL_CATALOG = """
service_types.list
service_types.get
service_types.create
branches.list
branches.get
branches.create
services.list
services.get
services.create
services.transition
services.workflow
tariffs.list
tariffs.get
tariffs.create
employees.list
employees.list_by_branch
employees.count_by_branch
employees.get
employees.create
vessels.list
vessels.get
vessels.create
service_statuses.list
""".strip()

TOOL_ONLY_KEYWORDS = [
    "услуг",
    "портале",
    "тариф",
    "сотрудник",
    "филиал",
    "судно",
    "сервис",
    "заявк",
    "статус",
    "переход",
    "workflow",
    "флоу",
]

DOCUMENT_KEYWORDS = [
    "документ",
    "регламент",
    "инструкция",
    "правила",
    "положение",
    "pdf",
    "docx",
    "текст",
]

OUT_OF_DOMAIN_KEYWORDS = [
    "путин",
    "котят",
    "погода",
    "футбол",
    "рецепт",
    "анекдот",
    "президент",
    "политик",
]


@dataclass
class ToolExecution:
    tool_name: str
    operation: str
    arguments: dict[str, Any]
    data: Any
    trace: list[str]
    resolver_candidates: list[str]


@dataclass
class ToolSummary:
    answer: str
    llm_used: bool
    llm_input_preview: list[str]


def plan_route(question: str, *, collection_available: bool, allow_tools: bool, allow_rag: bool) -> tuple[PlannerOutput, str]:
    heuristic = _heuristic_route(question, collection_available, allow_tools, allow_rag)
    if heuristic is not None:
        return heuristic, "heuristic"

    if not allow_tools and allow_rag:
        return _planner(route="rag_only", intent="document_query", reason="Инструменты отключены"), "policy"
    if allow_tools and not allow_rag:
        return _planner(route="tool_only", intent="tool_query", reason="RAG отключён"), "policy"

    try:
        raw = LLMService().run_planner(question, TOOL_CATALOG, collection_available)
        return _parse_planner_output(raw), "llm"
    except Exception:
        if collection_available and allow_rag:
            return _planner(
                route="rag_only",
                intent="document_query",
                confidence=0.35,
                fallback_policy="rag_only",
                reason="Planner недоступен, выполнен безопасный переход в RAG",
            ), "fallback"
        return _planner(
            route="clarify",
            intent="clarify",
            confidence=0.2,
            fallback_policy="clarify",
            reason="Planner недоступен, маршрут не определён",
        ), "fallback"


def execute_tool_chain(plan: PlannerOutput) -> ToolExecution:
    client = PortOpsClient()
    trace = [f"intent={plan.intent}", f"route={plan.route}"]
    resolver_candidates: list[str] = []
    resolved_arguments, resolver_candidates = _resolve_arguments(client, plan)
    trace.append(f"resolved_arguments={resolved_arguments}")
    tool_name, operation = _resolve_operation(plan.intent, resolved_arguments)
    trace.append(f"tool={tool_name}.{operation}")

    match (tool_name, operation):
        case ("service_types", "list"):
            data = client.list_service_types()
        case ("service_types", "get"):
            data = client.get_service_type_by_name(resolved_arguments["name"])
        case ("service_types", "create"):
            data = client.create_service_type(
                {"name": resolved_arguments["name"], "description": resolved_arguments.get("description")}
            )
        case ("branches", "list"):
            data = client.list_branches()
        case ("branches", "get"):
            data = client.get_branch_by_name(resolved_arguments["name"])
        case ("branches", "create"):
            data = client.create_branch(
                {
                    "shortName": resolved_arguments["short_name"],
                    "fullName": resolved_arguments["full_name"],
                }
            )
        case ("services", "list"):
            data = client.list_services()
        case ("services", "get"):
            data = client.get_service_by_name(resolved_arguments["name"])
        case ("services", "create"):
            data = client.create_service(
                {
                    "name": resolved_arguments["name"],
                    "serviceTypeName": resolved_arguments["service_type_name"],
                    "tariffName": resolved_arguments.get("tariff_name"),
                    "employeeName": resolved_arguments.get("employee_name"),
                    "vesselName": resolved_arguments.get("vessel_name"),
                    "description": resolved_arguments.get("description"),
                }
            )
        case ("services", "transition"):
            data = client.transition_service(
                resolved_arguments["name"],
                {"targetStatus": resolved_arguments["target_status"]},
            )
        case ("services", "workflow"):
            data = client.get_service_workflow()
        case ("tariffs", "list"):
            data = client.list_tariffs()
        case ("tariffs", "get"):
            data = client.get_tariff_by_name(resolved_arguments["name"])
        case ("tariffs", "create"):
            data = client.create_tariff(
                {
                    "name": resolved_arguments["name"],
                    "price": resolved_arguments["price"],
                    "currency": resolved_arguments.get("currency", "RUB"),
                    "serviceTypeName": resolved_arguments["service_type_name"],
                    "description": resolved_arguments.get("description"),
                }
            )
        case ("employees", "list"):
            data = client.list_employees()
        case ("employees", "list_by_branch"):
            data = client.list_employees_by_branch(resolved_arguments["branch_name"])
        case ("employees", "count_by_branch"):
            data = client.list_employees()
        case ("employees", "get"):
            data = client.get_employee_by_name(resolved_arguments["name"])
        case ("employees", "create"):
            data = client.create_employee(
                {
                    "fullName": resolved_arguments["full_name"],
                    "position": resolved_arguments["position"],
                    "email": resolved_arguments.get("email"),
                    "branchName": resolved_arguments["branch_name"],
                }
            )
        case ("vessels", "list"):
            data = client.list_vessels()
        case ("vessels", "get"):
            data = client.get_vessel_by_name(resolved_arguments["name"])
        case ("vessels", "create"):
            data = client.create_vessel(
                {
                    "name": resolved_arguments["name"],
                    "imo": resolved_arguments.get("imo"),
                    "flag": resolved_arguments.get("flag"),
                }
            )
        case ("service_statuses", "list"):
            data = client.list_service_statuses()
        case _:
            raise ValueError(f"Неподдерживаемое действие инструмента: {tool_name}.{operation}")

    return ToolExecution(
        tool_name=tool_name,
        operation=operation,
        arguments=resolved_arguments,
        data=data,
        trace=trace,
        resolver_candidates=resolver_candidates,
    )


def build_tool_summary(question: str, tool_execution: ToolExecution) -> ToolSummary:
    deterministic = _format_tool_result_deterministically(question, tool_execution)
    if deterministic is not None:
        return ToolSummary(
            answer=deterministic,
            llm_used=False,
            llm_input_preview=[
                "LLM не вызывалась: ответ собран детерминированно по результату инструмента.",
                f"Инструмент: {tool_execution.tool_name}.{tool_execution.operation}",
            ],
        )

    payload = {
        "tool_name": tool_execution.tool_name,
        "operation": tool_execution.operation,
        "arguments": tool_execution.arguments,
        "data": tool_execution.data,
    }
    answer = LLMService().summarize_tool_result(
        question,
        payload,
    )
    return ToolSummary(
        answer=answer,
        llm_used=True,
        llm_input_preview=[
            f"Вопрос пользователя: {question}",
            f"Инструмент: {tool_execution.tool_name}.{tool_execution.operation}",
            f"Результат инструмента: {json.dumps(payload, ensure_ascii=False)[:1800]}",
        ],
    )


def summarize_tool_result(question: str, tool_execution: ToolExecution) -> str:
    return build_tool_summary(question, tool_execution).answer


def _format_tool_result_deterministically(question: str, tool_execution: ToolExecution) -> str | None:
    question_lower = question.lower()
    data = tool_execution.data

    if tool_execution.tool_name == "vessels":
        return _format_vessel_result(question_lower, tool_execution.operation, data)
    if tool_execution.tool_name == "employees":
        return _format_employee_result(question_lower, tool_execution.operation, data)
    if tool_execution.tool_name == "tariffs":
        return _format_tariff_result(question_lower, tool_execution.operation, data)
    if tool_execution.tool_name == "branches":
        return _format_branch_result(question_lower, tool_execution.operation, data)
    if tool_execution.tool_name == "service_types":
        return _format_service_type_result(tool_execution.operation, data)
    if tool_execution.tool_name == "service_statuses":
        return _format_status_list(data)
    if tool_execution.tool_name == "services":
        return _format_service_result(question_lower, tool_execution.operation, data)
    return None


def _format_vessel_result(question_lower: str, operation: str, data: Any) -> str | None:
    if operation == "list" and isinstance(data, list):
        if not data:
            return "В портальном сервисе пока нет зарегистрированных судов."
        names = ", ".join(item.get("name", "без названия") for item in data[:10])
        suffix = "." if len(data) <= 10 else " и другие."
        return f"В сервисе доступны следующие суда: {names}{suffix}"

    if operation in {"get", "create"} and isinstance(data, dict):
        name = data.get("name", "судно")
        imo = data.get("imo") or data.get("IMO")
        flag = data.get("flag")
        parts = [f"Судно {name}"]

        if "флаг" in question_lower:
            return f"Флаг судна {name}: {flag or 'не указан'}."
        if "imo" in question_lower:
            return f"IMO судна {name}: {imo or 'не указан'}."
        if "вес" in question_lower or "масс" in question_lower:
            return (
                f"В данных портального сервиса для судна {name} вес не хранится. "
                "Сейчас доступны поля названия, IMO и флага."
            )

        if imo:
            parts.append(f"IMO: {imo}")
        if flag:
            parts.append(f"флаг: {flag}")
        return ", ".join(parts) + "."

    return None


def _format_employee_result(question_lower: str, operation: str, data: Any) -> str | None:
    if operation == "count_by_branch" and isinstance(data, dict):
        short_name = data.get("branchShortName") or data.get("branch_name") or "филиале"
        full_name = data.get("branchFullName")
        count = data.get("employeeCount")
        label = f"{short_name}"
        if full_name:
            label = f"{short_name} ({full_name})"
        return f"В филиале {label} работает {count} сотрудник(ов)."

    if operation == "count_by_branch" and isinstance(data, list):
        branch_name = next((item.get("branchShortName") for item in data if item.get("branchShortName")), None) or "филиале"
        if "филиал" in question_lower:
            branch_match = re.search(r"филиал[еау]?\s+([A-Za-zА-Яа-я0-9\-]+(?:\s+[A-Za-zА-Яа-я0-9\-]+)*)", question_lower, re.IGNORECASE)
            if branch_match:
                branch_name = branch_match.group(1).strip()
        filtered = [
            item for item in data
            if branch_name.lower() in str(item.get("branchShortName", "")).lower()
            or branch_name.lower() in str(item.get("branchFullName", "")).lower()
        ]
        return f"В филиале {branch_name} работает {len(filtered)} сотрудник(ов)."

    if operation == "list_by_branch" and isinstance(data, list):
        if not data:
            return "По указанному филиалу сотрудники не найдены."
        branch = data[0].get("branchShortName") or data[0].get("branchFullName") or "указанном филиале"
        names = ", ".join(item.get("fullName", "без имени") for item in data[:10])
        suffix = "." if len(data) <= 10 else " и другие."
        return f"Сотрудники филиала {branch}: {names}{suffix}"

    if operation == "list" and isinstance(data, list):
        if not data:
            return "В портальном сервисе пока нет сотрудников."
        names = ", ".join(item.get("fullName", "без имени") for item in data[:10])
        suffix = "." if len(data) <= 10 else " и другие."
        return f"В сервисе зарегистрированы сотрудники: {names}{suffix}"

    if operation in {"get", "create"} and isinstance(data, dict):
        full_name = data.get("fullName", "сотрудник")
        position = data.get("position") or "должность не указана"
        branch = data.get("branchShortName") or data.get("branchFullName")
        if "филиал" in question_lower and branch:
            return f"Сотрудник {full_name} закреплён за филиалом {branch}."
        answer = f"Сотрудник {full_name}, должность: {position}"
        if branch:
            answer += f", филиал: {branch}"
        if data.get("email"):
            answer += f", email: {data['email']}"
        return answer + "."

    return None


def _format_tariff_result(question_lower: str, operation: str, data: Any) -> str | None:
    if operation == "list" and isinstance(data, list):
        if not data:
            return "В портальном сервисе пока нет тарифов."
        items = []
        for item in data[:10]:
            items.append(f"{item.get('name', 'без названия')} ({item.get('price')} {item.get('currency', '')})")
        suffix = "." if len(data) <= 10 else " и другие."
        return f"В сервисе доступны тарифы: {', '.join(items)}{suffix}"

    if operation in {"get", "create"} and isinstance(data, dict):
        name = data.get("name", "тариф")
        price = data.get("price")
        currency = data.get("currency", "")
        service_type_name = data.get("serviceTypeName")
        if "цена" in question_lower or "стоим" in question_lower:
            return f"Тариф {name}: {price} {currency}."
        answer = f"Тариф {name}: {price} {currency}"
        if service_type_name:
            answer += f", тип услуги: {service_type_name}"
        if data.get("description"):
            answer += f", описание: {data['description']}"
        return answer + "."

    return None


def _format_branch_result(question_lower: str, operation: str, data: Any) -> str | None:
    if operation == "list" and isinstance(data, list):
        if not data:
            return "В сервисе пока нет филиалов."
        items = [f"{item.get('shortName')} ({item.get('fullName')})" for item in data[:10]]
        suffix = "." if len(data) <= 10 else " и другие."
        return f"В сервисе доступны филиалы: {', '.join(items)}{suffix}"

    if operation in {"get", "create"} and isinstance(data, dict):
        short_name = data.get("shortName", "филиал")
        full_name = data.get("fullName")
        if "полное" in question_lower and full_name:
            return f"Полное наименование филиала {short_name}: {full_name}."
        return f"Филиал {short_name}: {full_name or 'полное наименование не указано'}."

    return None


def _format_service_type_result(operation: str, data: Any) -> str | None:
    if operation == "list" and isinstance(data, list):
        if not data:
            return "В сервисе пока нет типов услуг."
        names = ", ".join(item.get("name", "без названия") for item in data[:12])
        suffix = "." if len(data) <= 12 else " и другие."
        return f"На портале доступны следующие типы услуг: {names}{suffix}"

    if operation in {"get", "create"} and isinstance(data, dict):
        name = data.get("name", "тип услуги")
        description = data.get("description")
        if description:
            return f"Тип услуги {name}: {description}."
        return f"Тип услуги {name} найден."

    return None


def _format_status_list(data: Any) -> str | None:
    if not isinstance(data, list):
        return None
    if not data:
        return "Статусы услуг не найдены."
    return f"Для услуг доступны следующие статусы: {', '.join(str(item) for item in data)}."


def _format_service_result(question_lower: str, operation: str, data: Any) -> str | None:
    if operation == "list" and isinstance(data, list):
        if not data:
            return "В портальном сервисе пока нет услуг."
        names = ", ".join(item.get("name", "без названия") for item in data[:10])
        suffix = "." if len(data) <= 10 else " и другие."
        return f"В сервисе зарегистрированы услуги: {names}{suffix}"

    if operation == "workflow" and isinstance(data, dict):
        transitions = data.get("transitions") or []
        statuses = data.get("statuses") or []
        if not transitions and not statuses:
            return "Для услуг пока не настроен workflow."

        lines: list[str] = []
        if statuses:
            lines.append(f"Статусы услуг: {', '.join(str(item) for item in statuses)}.")
        if transitions:
            lines.append("Основной флоу переходов по услугам:")
            for item in transitions:
                current = item.get("from") or "Неизвестно"
                allowed = item.get("to") or []
                if allowed:
                    lines.append(f"- {current} -> {', '.join(str(state) for state in allowed)}")
                else:
                    lines.append(f"- {current} -> переходов нет")
        return "\n".join(lines)

    if operation in {"get", "create", "transition"} and isinstance(data, dict):
        name = data.get("name", "услуга")
        number = data.get("number")
        status = data.get("status")
        service_type_name = data.get("serviceTypeName")
        if operation == "create":
            prefix = "Услуга создана"
        elif operation == "transition":
            prefix = "Статус услуги обновлён"
        else:
            prefix = "Услуга"
        if "статус" in question_lower and status:
            return f"Статус услуги {name}: {status}."
        if "тип" in question_lower and service_type_name:
            return f"Тип услуги {name}: {service_type_name}."

        parts = [f"{prefix} {name}"]
        if number:
            parts.append(f"номер: {number}")
        if service_type_name:
            parts.append(f"тип: {service_type_name}")
        if status:
            parts.append(f"статус: {status}")
        if data.get("tariffName"):
            parts.append(f"тариф: {data['tariffName']}")
        if data.get("employeeName"):
            parts.append(f"сотрудник: {data['employeeName']}")
        if data.get("vesselName"):
            parts.append(f"судно: {data['vesselName']}")
        return ", ".join(parts) + "."

    return None


def build_clarification_options(plan: PlannerOutput) -> list[str]:
    if plan.route != "clarify":
        return []
    options = []
    if plan.intent == "document_query":
        options.append("Уточните коллекцию документов или выберите её слева.")
    if "branch_name" in plan.arguments:
        options.append(f"Уточните филиал: {plan.arguments['branch_name']}")
    if "name" in plan.arguments:
        options.append(f"Уточните сущность: {plan.arguments['name']}")
    if not options:
        options.append("Уточните, нужен ответ по документам, по данным портального сервиса или сразу по обоим источникам.")
    return options


def _parse_planner_output(raw: str) -> PlannerOutput:
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return _planner(route="clarify", intent="clarify", confidence=0.25, fallback_policy="clarify", reason="Planner вернул не-JSON")

    try:
        payload = json.loads(match.group(0))
        payload.setdefault("entities", [])
        payload["entities"] = [PlannerEntity(**entity) for entity in payload.get("entities", [])]
        return PlannerOutput.model_validate(payload)
    except Exception:
        return _planner(route="clarify", intent="clarify", confidence=0.25, fallback_policy="clarify", reason="Не удалось разобрать ответ planner")


def _heuristic_route(question: str, collection_available: bool, allow_tools: bool, allow_rag: bool) -> PlannerOutput | None:
    q = question.lower().strip()

    if any(keyword in q for keyword in OUT_OF_DOMAIN_KEYWORDS):
        return _planner(
            route="reject_out_of_domain",
            intent="out_of_domain",
            confidence=0.99,
            fallback_policy="reject",
            reason="Запрос вне домена портовых услуг",
        )

    if ("создай услуг" in q or "создать услуг" in q) and allow_tools:
        extracted = _extract_service_creation_args(question)
        return _planner(
            route="tool_only",
            intent="create_service",
            confidence=0.95,
            fallback_policy="clarify",
            reason="Явный запрос на создание услуги",
            arguments={
                "name": extracted.get("name") or "Новая услуга",
                "service_type_name": extracted.get("service_type_name") or "Швартовка",
                "tariff_name": extracted.get("tariff_name"),
                "employee_name": extracted.get("employee_name"),
                "vessel_name": extracted.get("vessel_name"),
            },
        )

    if any(phrase in q for phrase in ["список переходов", "переходы по услуг", "флоу услуг", "workflow услуг", "состояния услуг"]):
        return _planner(
            route="tool_only" if allow_tools else "clarify",
            intent="list_service_workflow",
            confidence=0.97,
            fallback_policy="clarify",
            reason="Запрос о workflow услуг",
        )

    if _looks_like_service_transition(q):
        transition_args = _extract_service_transition_args(question)
        return _planner(
            route="tool_only" if allow_tools else "clarify",
            intent="transition_service",
            confidence=0.95,
            fallback_policy="clarify",
            reason="Явный запрос на смену статуса услуги",
            arguments=transition_args,
        )

    if ("сколько сотрудников" in q or "сотрудники" in q) and "филиал" in q:
        branch_name = _extract_branch_name(question)
        return _planner(
            route="tool_only" if allow_tools else "clarify",
            intent="count_employees_by_branch" if "сколько сотрудников" in q else "list_employees_by_branch",
            confidence=0.96,
            fallback_policy="clarify",
            reason="Запрос по сотрудникам филиала",
            arguments={"branch_name": branch_name} if branch_name else {},
        )

    vessel_name = _extract_vessel_name(question)
    if vessel_name and any(token in q for token in ["дай", "найди", "покажи", "какой", "какая", "какое", "какой у", "сколько", "imo", "флаг", "весит"]):
        return _planner(
            route="tool_only" if allow_tools else "clarify",
            intent="get_vessel",
            confidence=0.94,
            fallback_policy="clarify",
            reason="Запрос конкретного судна",
            arguments={"name": vessel_name},
        )

    if "какие типы услуг" in q:
        return _planner(route="tool_only", intent="list_service_types", confidence=0.98, fallback_policy="clarify", reason="Справочник типов услуг")
    if "какие филиалы" in q:
        return _planner(route="tool_only", intent="list_branches", confidence=0.98, fallback_policy="clarify", reason="Справочник филиалов")
    if "какие тариф" in q or "основные тариф" in q:
        return _planner(route="tool_only", intent="list_tariffs", confidence=0.98, fallback_policy="clarify", reason="Справочник тарифов")
    if "какие статусы" in q:
        return _planner(route="tool_only", intent="list_service_statuses", confidence=0.98, fallback_policy="clarify", reason="Справочник статусов")

    has_tool_signal = any(keyword in q for keyword in TOOL_ONLY_KEYWORDS)
    has_doc_signal = any(keyword in q for keyword in DOCUMENT_KEYWORDS)

    if collection_available and allow_rag and (
        q.startswith("что ")
        or q.startswith("как ")
        or "какие документы" in q
        or "что нужно" in q
        or "срок" in q
        or "оформлен" in q
    ):
        return _planner(
            route="rag_only",
            intent="document_query",
            confidence=0.72,
            fallback_policy="clarify",
            reason="Похоже на вопрос по содержанию документов",
        )

    if has_tool_signal and has_doc_signal and allow_tools and allow_rag and collection_available:
        return _planner(
            route="tool_plus_rag",
            intent="mixed_domain_query",
            confidence=0.74,
            fallback_policy="rag_only",
            reason="Вопрос пересекает данные сервиса и документы",
        )

    if has_doc_signal and allow_rag:
        return _planner(
            route="rag_only" if collection_available else "clarify",
            intent="document_query",
            confidence=0.8,
            fallback_policy="clarify",
            reason="Запрос похож на вопрос по документам",
        )

    if has_tool_signal and allow_tools:
        return _planner(
            route="clarify",
            intent="clarify",
            confidence=0.42,
            fallback_policy="clarify",
            reason="Запрос относится к данным портального сервиса, но намерение нужно уточнить",
        )

    return None


def _resolve_arguments(client: PortOpsClient, plan: PlannerOutput) -> tuple[dict[str, Any], list[str]]:
    args = dict(plan.arguments)
    candidates: list[str] = []

    if "branch_name" in args and args["branch_name"]:
        match, candidates = _resolve_branch_name(client, args["branch_name"])
        if match:
            args["branch_name"] = match

    if plan.intent in {"get_vessel"} and args.get("name"):
        match, candidates = _resolve_name_from_list(client.list_vessels(), args["name"], ("name",))
        if match:
            args["name"] = match

    if plan.intent in {"create_service"}:
        if args.get("service_type_name"):
            match, service_type_candidates = _resolve_name_from_list(
                client.list_service_types(),
                args["service_type_name"],
                ("name",),
            )
            candidates.extend(service_type_candidates)
            if match:
                args["service_type_name"] = match

        if args.get("vessel_name"):
            match, vessel_candidates = _resolve_name_from_list(
                client.list_vessels(),
                args["vessel_name"],
                ("name",),
            )
            candidates.extend(vessel_candidates)
            if match:
                args["vessel_name"] = match

        if args.get("tariff_name"):
            match, tariff_candidates = _resolve_name_from_list(
                client.list_tariffs(),
                args["tariff_name"],
                ("name",),
            )
            candidates.extend(tariff_candidates)
            if match:
                args["tariff_name"] = match

        if args.get("employee_name"):
            match, employee_candidates = _resolve_name_from_list(
                client.list_employees(),
                args["employee_name"],
                ("fullName",),
            )
            candidates.extend(employee_candidates)
            if match:
                args["employee_name"] = match

    if plan.intent in {"get_service", "transition_service"} and args.get("name"):
        match, candidates = _resolve_name_from_list(client.list_services(), args["name"], ("name",))
        if match:
            args["name"] = match
        if plan.intent == "transition_service" and args.get("target_status"):
            args["target_status"] = _resolve_service_status_name(client, str(args["target_status"]))

    if plan.intent in {"get_employee"} and args.get("name"):
        match, candidates = _resolve_name_from_list(client.list_employees(), args["name"], ("fullName",))
        if match:
            args["name"] = match

    return args, candidates


def _resolve_operation(intent: str, arguments: dict[str, Any]) -> tuple[str, str]:
    mapping = {
        "list_service_types": ("service_types", "list"),
        "get_service_type": ("service_types", "get"),
        "create_service_type": ("service_types", "create"),
        "list_branches": ("branches", "list"),
        "get_branch": ("branches", "get"),
        "create_branch": ("branches", "create"),
        "list_services": ("services", "list"),
        "get_service": ("services", "get"),
        "create_service": ("services", "create"),
        "transition_service": ("services", "transition"),
        "list_service_workflow": ("services", "workflow"),
        "list_tariffs": ("tariffs", "list"),
        "get_tariff": ("tariffs", "get"),
        "create_tariff": ("tariffs", "create"),
        "list_employees": ("employees", "list"),
        "list_employees_by_branch": ("employees", "list_by_branch"),
        "count_employees_by_branch": ("employees", "count_by_branch"),
        "get_employee": ("employees", "get"),
        "create_employee": ("employees", "create"),
        "list_vessels": ("vessels", "list"),
        "get_vessel": ("vessels", "get"),
        "create_vessel": ("vessels", "create"),
        "list_service_statuses": ("service_statuses", "list"),
    }
    result = mapping.get(intent)
    if result is None:
        raise ValueError(f"Невозможно определить операцию для intent={intent}")
    return result
def _resolve_branch_name(client: PortOpsClient, requested_name: str) -> tuple[str | None, list[str]]:
    branches = client.list_branches()
    normalized = requested_name.strip().lower()
    candidates = []
    exact_match = None
    for branch in branches:
        short_name = str(branch.get("shortName", "")).strip()
        full_name = str(branch.get("fullName", "")).strip()
        labels = [short_name, full_name]
        if normalized in {label.lower() for label in labels if label}:
            exact_match = short_name or full_name
        if any(normalized in label.lower() for label in labels if label):
            candidates.append(short_name or full_name)
    return exact_match or (candidates[0] if len(candidates) == 1 else None), candidates


def _resolve_name_from_list(items: list[dict], requested_name: str, keys: tuple[str, ...]) -> tuple[str | None, list[str]]:
    normalized = requested_name.strip().lower()
    candidates: list[str] = []
    exact_match = None
    for item in items:
        for key in keys:
            value = str(item.get(key, "")).strip()
            if not value:
                continue
            value_normalized = value.lower()
            if value_normalized == normalized:
                exact_match = value
            if (
                normalized in value_normalized
                or value_normalized in normalized
                or _looks_like_near_match(normalized, value_normalized)
            ):
                candidates.append(value)
    return exact_match or (candidates[0] if len(candidates) == 1 else None), candidates


def _resolve_service_status_name(client: PortOpsClient, requested_status: str) -> str:
    normalized = _normalize_lookup_value(requested_status)
    for status in client.list_service_statuses():
        if normalized == _normalize_lookup_value(str(status)):
            return str(status)
    return requested_status.strip()


def _normalize_lookup_value(value: str) -> str:
    return re.sub(r"[\s\-_]+", "", value.strip().lower())


def _looks_like_near_match(left: str, right: str) -> bool:
    if not left or not right:
        return False
    if abs(len(left) - len(right)) > 1:
        return False
    if left[: max(1, min(len(left), len(right)) - 1)] == right[: max(1, min(len(left), len(right)) - 1)]:
        return True
    mismatches = sum(1 for a, b in zip(left, right) if a != b)
    mismatches += abs(len(left) - len(right))
    return mismatches <= 1


def _extract_branch_name(question: str) -> str | None:
    match = re.search(r"филиал[еау]?\s+([A-Za-zА-Яа-я0-9\-]+(?:\s+[A-Za-zА-Яа-я0-9\-]+)*)", question, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _extract_named_entity(question: str, keyword: str) -> str | None:
    match = re.search(rf"{keyword}\s+([A-Za-zА-Яа-я0-9\-_]+)", question, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _extract_vessel_name(question: str) -> str | None:
    for pattern in [
        r"судн[аоуые]?\s+([A-Za-zА-Яа-я0-9\-_]+)",
        r"у\s+судн[аоуые]?\s+([A-Za-zА-Яа-я0-9\-_]+)",
    ]:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def _extract_after_keyword(question: str, keyword: str) -> str | None:
    match = re.search(rf"{keyword}[аиуыо]?\s+([A-Za-zА-Яа-я0-9\-_]+)", question, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _looks_like_service_transition(question_lower: str) -> bool:
    return (
        ("переведи услуг" in question_lower or "перевести услуг" in question_lower or "смени статус услуг" in question_lower)
        and (" в " in question_lower or "состояни" in question_lower or "статус" in question_lower)
    )


def _extract_service_transition_args(question: str) -> dict[str, str]:
    name_patterns = [
        r"услуг[ауиы]?\s+([A-Za-zА-Яа-я0-9\-_]+)",
        r"заявк[ауиы]?\s+([A-Za-zА-Яа-я0-9\-_]+)",
    ]
    service_name = ""
    for pattern in name_patterns:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            service_name = match.group(1).strip()
            break

    target_status = ""
    for pattern in [
        r"в\s+статус\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)",
        r"в\s+состояни[ея]\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)",
        r"на\s+статус\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)",
    ]:
        match = re.search(pattern, question, re.IGNORECASE)
        if match:
            target_status = match.group(1).strip()
            break

    return {"name": service_name, "target_status": target_status}


def _extract_service_creation_args(question: str) -> dict[str, str | None]:
    result: dict[str, str | None] = {
        "name": None,
        "service_type_name": None,
        "tariff_name": None,
        "employee_name": None,
        "vessel_name": None,
    }

    patterns = {
        "name": [
            r"услуг[ауиы]?\s+([A-Za-zА-Яа-я0-9\-_]+)",
            r"созда[йт][а-я]*\s+([A-Za-zА-Яа-я0-9\-_]+)\s+как\s+услуг",
        ],
        "service_type_name": [
            r"тип[а-я]*\s+услуг[аиы]?\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)",
            r"типа\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)",
        ],
        "tariff_name": [r"тариф[а-я]*\s+([A-Za-zА-Яа-я0-9\-_]+)"],
        "employee_name": [r"сотрудник[а-я]*\s+([A-Za-zА-Яа-яёЁ0-9\-_]+(?:\s+[A-Za-zА-Яа-яёЁ0-9\-_]+)*)"],
        "vessel_name": [r"судн[ао]?\s+([A-Za-zА-Яа-я0-9\-_]+)"],
    }
    for key, regexes in patterns.items():
        for regex in regexes:
            match = re.search(regex, question, re.IGNORECASE)
            if match:
                result[key] = _sanitize_extracted_phrase(match.group(1).strip(), key)
                break
    return result


def _sanitize_extracted_phrase(value: str, field_name: str) -> str:
    cleaned = value.strip(" .,:;")
    if field_name == "service_type_name":
        cleaned = re.split(r"\s+(для|с|по|тариф|сотрудник|ответственн|судн[ао]?|описани[ея])\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    if field_name == "employee_name":
        cleaned = re.split(r"\s+(для|судн[ао]?|тариф|описани[ея])\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    return cleaned.strip(" .,:;")


def _planner(
    *,
    route: str,
    intent: str,
    confidence: float = 0.5,
    fallback_policy: str = "clarify",
    reason: str | None = None,
    arguments: dict[str, Any] | None = None,
) -> PlannerOutput:
    return PlannerOutput(
        route=route,
        intent=intent,
        entities=[],
        arguments=arguments or {},
        confidence=confidence,
        fallback_policy=fallback_policy,
        reason=reason,
    )
