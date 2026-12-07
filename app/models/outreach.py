
from typing import Literal

from pydantic import BaseModel, Field

OutreachChannel = Literal["email", "linkedin_dm", "follow_up_email"]
OutreachStatus = Literal["pending_approval", "approved", "rejected"]


class SenderProfile(BaseModel):
    name: str
    company: str
    value_proposition: str
    email: str | None = None
    offer: str | None = None


class OutreachMessage(BaseModel):
    # id/status/rejection_reason are managed by the system.
    id: str | None = None
    status: OutreachStatus = "pending_approval"
    rejection_reason: str | None = None
    channel: OutreachChannel
    subject: str | None = None
    body: str
    call_to_action: str = ""
    personalization_hooks: list[str] = Field(default_factory=list)


class OutreachPackage(BaseModel):
    target_role: str = ""
    target_contact_name: str | None = None
    primary_email: OutreachMessage
    linkedin_message: OutreachMessage
    follow_up_email: OutreachMessage
    personalization_notes: str = ""


class OutreachEdit(BaseModel):
    subject: str | None = None
    body: str | None = Field(default=None, min_length=1)


class RejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class DraftMessage(BaseModel):
    subject: str | None = None
    body: str = ""
