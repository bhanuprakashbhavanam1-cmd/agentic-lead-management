import json
from collections.abc import AsyncGenerator, Generator

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.providers.base import AIProviderError, BaseAIProvider
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app


class MockSuccessAIProvider(BaseAIProvider):
    provider_name = "mock-openai"
    model_name = "mock-gpt-4o-mini"

    def __init__(self, payload: dict | None = None, fail: bool = False, bad_json_once: bool = False):
        self.payload = payload or {
            "category": "hot",
            "score": 88,
            "confidence": 0.92,
            "requirement": "Custom enterprise software portal",
            "budget": "$45,000",
            "timeline": "Immediate",
            "decision_maker": True,
            "reason": "Strong budget and immediate delivery requirement.",
            "signals": ["Confirmed budget", "Urgent timeline"],
            "missing_information": [],
            "recommended_action": "Schedule consultation call",
            "human_review_required": False,
            "human_review_reason": None,
            "is_complaint": False,
            "requests_human": False,
            "contains_sensitive_or_legal": False,
        }
        self.fail = fail
        self.bad_json_once = bad_json_once
        self.calls = 0

    def generate_structured_json(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        if self.fail:
            raise AIProviderError("Simulated upstream LLM timeout")
        if self.bad_json_once and self.calls == 1:
            return "NOT VALID JSON {broken"
        return json.dumps(self.payload)

    def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        if self.fail:
            raise AIProviderError("Simulated upstream LLM timeout")
        return "Hi there, thanks for reaching out! Would tomorrow at 10 AM work for a scoping call?"


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest_asyncio.fixture()
async def async_client(db_session: Session) -> AsyncGenerator[httpx.AsyncClient, None]:
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
