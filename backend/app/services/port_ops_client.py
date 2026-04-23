from __future__ import annotations

from urllib.parse import quote

import requests

from app.config import get_settings


class PortOpsClientError(Exception):
    def __init__(self, detail: str, *, status_code: int | None = None, payload: dict | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.payload = payload or {}


class PortOpsClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.port_ops_service_url.rstrip("/")

    def health(self) -> dict:
        return self._request("GET", "/health")

    def list_service_types(self) -> list[dict]:
        return self._request("GET", "/api/service-types")

    def get_service_type_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/service-types/by-name/{quote(name)}")

    def create_service_type(self, payload: dict) -> dict:
        return self._request("POST", "/api/service-types", json=payload)

    def list_branches(self) -> list[dict]:
        return self._request("GET", "/api/branches")

    def get_branch_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/branches/by-name/{quote(name)}")

    def create_branch(self, payload: dict) -> dict:
        return self._request("POST", "/api/branches", json=payload)

    def list_tariffs(self) -> list[dict]:
        return self._request("GET", "/api/tariffs")

    def get_tariff_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/tariffs/by-name/{quote(name)}")

    def create_tariff(self, payload: dict) -> dict:
        return self._request("POST", "/api/tariffs", json=payload)

    def list_employees(self) -> list[dict]:
        return self._request("GET", "/api/employees")

    def list_employees_by_branch(self, branch_name: str) -> list[dict]:
        return self._request("GET", f"/api/employees/by-branch/{quote(branch_name)}")

    def count_employees_by_branch(self, branch_name: str) -> dict:
        return self._request("GET", f"/api/employees/count/by-branch/{quote(branch_name)}")

    def get_employee_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/employees/by-name/{quote(name)}")

    def create_employee(self, payload: dict) -> dict:
        return self._request("POST", "/api/employees", json=payload)

    def list_vessels(self) -> list[dict]:
        return self._request("GET", "/api/vessels")

    def get_vessel_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/vessels/by-name/{quote(name)}")

    def create_vessel(self, payload: dict) -> dict:
        return self._request("POST", "/api/vessels", json=payload)

    def list_services(self) -> list[dict]:
        return self._request("GET", "/api/services")

    def get_service_by_name(self, name: str) -> dict:
        return self._request("GET", f"/api/services/by-name/{quote(name)}")

    def create_service(self, payload: dict) -> dict:
        return self._request("POST", "/api/services", json=payload)

    def transition_service(self, name: str, payload: dict) -> dict:
        return self._request("POST", f"/api/services/by-name/{quote(name)}/transition", json=payload)

    def list_service_statuses(self) -> list[str]:
        return self._request("GET", "/api/service-statuses")

    def get_service_workflow(self) -> dict:
        return self._request("GET", "/api/service-workflow")

    def _request(self, method: str, path: str, **kwargs):
        response = requests.request(method, f"{self.base_url}{path}", timeout=20, **kwargs)
        if not response.ok:
            payload = {}
            try:
                payload = response.json()
            except ValueError:
                payload = {}
            detail = payload.get("detail") if isinstance(payload, dict) else None
            if isinstance(payload, dict) and payload.get("allowedStatuses"):
                allowed = ", ".join(str(item) for item in payload["allowedStatuses"])
                detail = f"{detail}. Допустимые статусы: {allowed}"
            raise PortOpsClientError(
                detail or f"Ошибка доменного сервиса ({response.status_code})",
                status_code=response.status_code,
                payload=payload if isinstance(payload, dict) else {},
            )
        return response.json()
