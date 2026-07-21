from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    # patient, clinician, billing_admin
    role = Column(String, default="patient")
    name = Column(String, nullable=True)
    dob = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    encrypted_ssn = Column(String, nullable=True)


class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String, nullable=True)


class AppointmentSlot(Base):
    __tablename__ = "appointment_slots"
    id = Column(Integer, primary_key=True, index=True)
    provider_name = Column(String, index=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String, default="available")  # available, locked, booked
    locked_until = Column(DateTime, nullable=True)
    locked_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    patient = relationship("User", foreign_keys=[patient_id])
    locker = relationship("User", foreign_keys=[locked_by])


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String, nullable=False)
    details = Column(String, nullable=True)
    timestamp = Column(DateTime, nullable=False)

    actor = relationship("User")


class BillingClaim(Base):
    __tablename__ = "billing_claims"
    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey(
        "appointment_slots.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(String, nullable=False)
    status = Column(String, default="pending")  # pending, paid, denied
    created_at = Column(DateTime, nullable=False)

    appointment = relationship("AppointmentSlot")
    patient = relationship("User")
