from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GeneralSettingsPatch(BaseModel):
    companyName: str | None = None
    tagline: str | None = None
    businessEmail: str | None = None
    timezone: str | None = None
    dateFormat: Literal["MMM dd, yyyy", "dd/MM/yyyy", "yyyy-MM-dd"] | None = None


class AISettingsPatch(BaseModel):
    qualificationEnabled: bool | None = None
    confidenceThreshold: int | None = Field(default=None, ge=0, le=100)
    modelDisplay: str | None = None
    autoDraftResponses: bool | None = None
    requireReviewBelowThreshold: bool | None = None
    requireReviewForComplaints: bool | None = None
    requireReviewForCustomPricing: bool | None = None


class ScoringSettingsPatch(BaseModel):
    budgetWeight: int | None = Field(default=None, ge=0, le=100)
    urgencyWeight: int | None = Field(default=None, ge=0, le=100)
    buyingIntentWeight: int | None = Field(default=None, ge=0, le=100)
    decisionMakerWeight: int | None = Field(default=None, ge=0, le=100)
    businessFitWeight: int | None = Field(default=None, ge=0, le=100)


class FollowUpPoliciesPatch(BaseModel):
    hotLeadPolicy: str | None = None
    warmLeadPolicy: str | None = None
    coldLeadPolicy: str | None = None
    maxTouchesPerWeek: int | None = Field(default=None, ge=1, le=20)


class TemplatesPatch(BaseModel):
    welcome: str | None = None
    hotResponse: str | None = None
    warmResponse: str | None = None
    coldNurture: str | None = None
    meetingInvite: str | None = None


class PrivacySettingsPatch(BaseModel):
    maskPiiInDiagnostics: bool | None = None
    dataRetentionDays: int | None = Field(default=None, ge=1)
    optOutRespectEnabled: bool | None = None
    sensitiveKeywords: str | None = None


class SchedulingSettingsPatch(BaseModel):
    workspaceTimezone: str | None = None
    selectedCalendarId: str | None = None
    selectedCalendarName: str | None = None
    defaultDurationMinutes: int | None = Field(default=None, ge=10, le=240)
    minDurationMinutes: int | None = Field(default=None, ge=10, le=240)
    maxDurationMinutes: int | None = Field(default=None, ge=15, le=480)
    bufferBeforeMinutes: int | None = Field(default=None, ge=0, le=120)
    bufferAfterMinutes: int | None = Field(default=None, ge=0, le=120)
    minAdvanceNoticeMinutes: int | None = Field(default=None, ge=0, le=10080)
    maxAdvanceBookingDays: int | None = Field(default=None, ge=1, le=365)
    workingDays: list[str] | None = None
    workingHoursStart: str | None = None
    workingHoursEnd: str | None = None
    allowWeekendBooking: bool | None = None
    maxSlotsToDisplay: int | None = Field(default=None, ge=1, le=24)
    autoSendClarification: bool | None = None
    approvalExpiryHours: int | None = Field(default=None, ge=1, le=168)
    internalTeamAttendees: list[str] | None = None


class WorkspaceSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    general: GeneralSettingsPatch | None = None
    ai: AISettingsPatch | None = None
    scoring: ScoringSettingsPatch | None = None
    followUpPolicies: FollowUpPoliciesPatch | None = None
    templates: TemplatesPatch | None = None
    privacy: PrivacySettingsPatch | None = None
    scheduling: SchedulingSettingsPatch | None = None
