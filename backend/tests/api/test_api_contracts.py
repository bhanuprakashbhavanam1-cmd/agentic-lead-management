import httpx
import pytest


async def _register_and_get_headers(
    client: httpx.AsyncClient, email: str = "admin@leadpilot.io"
) -> tuple[dict[str, str], dict]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Rivera",
            "email": email,
            "password": "StrongPassword123!",
            "workspace_name": "LeadPilot Solutions",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data


@pytest.mark.asyncio
async def test_auth_refresh_rotation_and_rbac(async_client: httpx.AsyncClient):
    headers, reg_data = await _register_and_get_headers(async_client)
    refresh_1 = reg_data["refresh_token"]

    me_res = await async_client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["role"] == "admin"

    # Refresh token rotation
    ref_res = await async_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert ref_res.status_code == 200
    assert ref_res.json()["refresh_token"] != refresh_1

    # Old refresh token must be rejected
    reuse_res = await async_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse_res.status_code == 401

    # Invite a Sales Agent and verify RBAC blocks admin-only action
    inv_res = await async_client.post(
        "/api/v1/team",
        headers=headers,
        json={
            "full_name": "Agent One",
            "email": "agent@leadpilot.io",
            "role": "sales_agent",
            "password": "AgentPassword123!",
        },
    )
    assert inv_res.status_code == 201

    login_agent = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "agent@leadpilot.io", "password": "AgentPassword123!"},
    )
    assert login_agent.status_code == 200
    agent_headers = {"Authorization": f"Bearer {login_agent.json()['access_token']}"}

    forbidden = await async_client.post(
        "/api/v1/team",
        headers=agent_headers,
        json={
            "full_name": "Unauthorized",
            "email": "unauth@leadpilot.io",
            "role": "admin",
            "password": "Password123!",
        },
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_lead_crud_opt_out_and_analytics_empty_and_populated(
    async_client: httpx.AsyncClient,
):
    headers, _ = await _register_and_get_headers(async_client)

    empty_ov = await async_client.get("/api/v1/analytics/overview", headers=headers)
    assert empty_ov.status_code == 200
    assert empty_ov.json()["total_leads"] == 0

    create_res = await async_client.post(
        "/api/v1/leads",
        headers=headers,
        json={
            "name": "Maya Lin",
            "email": "maya@vervehealth.io",
            "phone": "+1 415 890 3321",
            "company": "Verve Health",
            "location": "San Francisco, CA",
            "source": "Website",
            "requirement": "Custom cloud analytics dashboard and API integration",
            "budget": "$45,000",
            "timeline": "Immediate",
            "run_qualification_async": False,
        },
    )
    assert create_res.status_code == 201, create_res.text
    lead = create_res.json()["lead"]
    lead_id = lead["id"]

    list_res = await async_client.get(
        "/api/v1/leads?page=1&page_size=10&source=Website", headers=headers
    )
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

    patch_opt_out = await async_client.patch(
        f"/api/v1/leads/{lead_id}",
        headers=headers,
        json={"opted_out": True},
    )
    assert patch_opt_out.status_code == 200
    assert patch_opt_out.json()["opted_out"] is True

    convs_res = await async_client.get(
        f"/api/v1/leads/{lead_id}/conversations", headers=headers
    )
    convs = convs_res.json()
    assert len(convs) == 1
    conv_id = convs[0]["id"]

    blocked_msg = await async_client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=headers,
        json={"content": "Following up", "dispatch_external": False},
    )
    assert blocked_msg.status_code == 403

    blocked_draft = await async_client.post(
        f"/api/v1/conversations/{conv_id}/draft", headers=headers
    )
    assert blocked_draft.status_code == 403

    ov_after = await async_client.get("/api/v1/analytics/overview", headers=headers)
    assert ov_after.status_code == 200
    assert ov_after.json()["total_leads"] == 1


@pytest.mark.asyncio
async def test_website_webhook_secret_validation(
    async_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    from app.core.config import get_settings

    settings = get_settings()
    # Unconfigured webhook must fail closed with 503
    monkeypatch.setattr(settings, "website_webhook_secret", None)
    unconfigured = await async_client.post(
        "/api/v1/webhooks/website",
        json={
            "name": "Test Lead",
            "email": "lead@example.com",
            "requirement": "Need SaaS MVP",
        },
    )
    assert unconfigured.status_code == 503

    # Configured secret: wrong secret -> 401, valid secret -> 202
    monkeypatch.setattr(settings, "website_webhook_secret", "expected-secret")
    bad = await async_client.post(
        "/api/v1/webhooks/website",
        headers={"X-Website-Secret": "wrong-secret"},
        json={
            "name": "Test Lead",
            "email": "lead@example.com",
            "requirement": "Need SaaS MVP",
        },
    )
    assert bad.status_code == 401

    ok = await async_client.post(
        "/api/v1/webhooks/website",
        headers={"X-Website-Secret": "expected-secret"},
        json={
            "event_id": "web-api-test-1",
            "name": "Valid Lead",
            "email": "valid@example.com",
            "requirement": "Need SaaS MVP portal",
        },
    )
    assert ok.status_code == 202
    assert ok.json()["status"] == "ingested"
