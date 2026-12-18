from fastapi import APIRouter

from app.api.v1 import (
    activity,
    analytics,
    appointments,
    approvals,
    auth,
    automation,
    conversations,
    followups,
    integrations,
    leads,
    messages,
    notifications,
    settings,
    team,
    users,
    webhooks,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(team.router)
api_router.include_router(leads.router)
api_router.include_router(conversations.router)
api_router.include_router(messages.router)
api_router.include_router(approvals.router)
api_router.include_router(appointments.router)
api_router.include_router(notifications.router)
api_router.include_router(integrations.router)
api_router.include_router(analytics.router)
api_router.include_router(automation.router)
api_router.include_router(activity.router)
api_router.include_router(settings.router)
api_router.include_router(followups.router)
api_router.include_router(webhooks.router)
