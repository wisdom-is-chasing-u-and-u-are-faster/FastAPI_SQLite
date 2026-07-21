from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str

    class Config:
        orm_mode = True
        from_attributes = True


class HealthcareUserCreate(BaseModel):
    username: str
    password: str
    role: Optional[str] = "patient"
    name: str
    dob: str
    email: str
    phone: str
    ssn: str


class HealthcareUserOut(BaseModel):
    id: int
    username: str
    role: str
    name: Optional[str] = None
    dob: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    ssn: Optional[str] = None

    class Config:
        orm_mode = True
        from_attributes = True


class AppointmentSlotOut(BaseModel):
    id: int
    provider_name: str
    start_time: datetime
    end_time: datetime
    patient_id: Optional[int] = None
    status: str
    locked_until: Optional[datetime] = None
    locked_by: Optional[int] = None

    class Config:
        orm_mode = True
        from_attributes = True


class BillingClaimOut(BaseModel):
    id: int
    appointment_id: int
    patient_id: int
    amount: str
    status: str
    created_at: datetime

    class Config:
        orm_mode = True
        from_attributes = True


class AuditLogOut(BaseModel):
    id: int
    actor_id: Optional[int] = None
    action: str
    details: Optional[str] = None
    timestamp: datetime

    class Config:
        orm_mode = True
        from_attributes = True


class ProfileUpdate(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
