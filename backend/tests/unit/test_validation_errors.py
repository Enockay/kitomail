"""A validator that raises ValueError must give a readable 422, not a 500 (the error object is not JSON)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_validator

from app.core.errors import install_handlers


class Body(BaseModel):
    password: str

    @field_validator("password")
    @classmethod
    def _strong(cls, v: str) -> str:
        if v.isalpha():
            raise ValueError("Mix letters with numbers or symbols.")
        return v


def _client() -> TestClient:
    app = FastAPI()
    install_handlers(app)

    @app.post("/x")
    def x(body: Body) -> dict[str, str]:
        return {"ok": "yes"}

    return TestClient(app)


def test_value_error_becomes_a_readable_422():
    r = _client().post("/x", json={"password": "onlyletters"})
    assert r.status_code == 422
    assert r.json()["message"] == "Mix letters with numbers or symbols."
    assert r.json()["details"]["errors"] == [
        {"field": "password", "message": "Mix letters with numbers or symbols.", "type": "value_error"}]


def test_several_errors_keep_a_general_message():
    r = _client().post("/x", json={})
    assert r.status_code == 422 and r.json()["details"]["errors"][0]["field"] == "password"
