from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app import models, schemas
from app.core.security import hash_password, encrypt_ssn


# Existing User CRUD
def create_user(db: Session, user: schemas.UserCreate):
    hashed_pw = hash_password(user.password)
    db_user = models.User(username=user.username, hashed_password=hashed_pw)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()


def get_users(db: Session):
    return db.query(models.User).all()


# Healthcare User CRUD
def create_healthcare_user(db: Session, user: schemas.HealthcareUserCreate):
    hashed_pw = hash_password(user.password)
    enc_ssn = encrypt_ssn(user.ssn)
    db_user = models.User(
        username=user.username,
        hashed_password=hashed_pw,
        role=user.role,
        name=user.name,
        dob=user.dob,
        email=user.email,
        phone=user.phone,
        encrypted_ssn=enc_ssn
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    # Audit log
    create_audit_log(db, db_user.id, "register", f"User {user.username} registered with role {user.role}")

    return db_user


# Audit Log Helpers
def create_audit_log(db: Session, actor_id: int, action: str, details: str):
    log = models.AuditLog(
        actor_id=actor_id,
        action=action,
        details=details,
        timestamp=datetime.now()
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_audit_logs(db: Session):
    return db.query(models.AuditLog).order_by(models.AuditLog.timestamp.desc()).all()


# Appointment Slot Helpers
def create_appointment_slot(db: Session, provider_name: str, start_time: datetime, end_time: datetime):
    slot = models.AppointmentSlot(
        provider_name=provider_name,
        start_time=start_time,
        end_time=end_time,
        status="available"
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def get_available_slots(db: Session, user_id: int):
    now = datetime.now()
    # Retrieve slots that are available, OR locked but the lock has expired, OR locked by the current user
    all_slots = db.query(models.AppointmentSlot).all()
    available_slots = []
    for slot in all_slots:
        if slot.status == "available":
            available_slots.append(slot)
        elif slot.status == "locked":
            if slot.locked_until and slot.locked_until < now:
                # Lock expired, treat as available
                available_slots.append(slot)
            elif slot.locked_by == user_id:
                # Locked by current user, treat as available to them
                available_slots.append(slot)
    return available_slots


def lock_appointment_slot(db: Session, slot_id: int, user_id: int):
    now = datetime.now()
    slot = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.id == slot_id).first()
    if not slot:
        return None

    # Check if slot is bookable (either available, or locked but lock expired)
    is_bookable = (
        slot.status == "available" or
        (slot.status == "locked" and slot.locked_until and slot.locked_until < now)
    )

    if not is_bookable:
        return None

    slot.status = "locked"
    slot.locked_until = now + timedelta(minutes=5)
    slot.locked_by = user_id
    db.commit()
    db.refresh(slot)

    # Audit log
    create_audit_log(db, user_id, "lock_slot", f"Temporary lock placed on slot {slot_id}")

    return slot


def book_appointment_slot(db: Session, slot_id: int, user_id: int):
    now = datetime.now()
    slot = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.id == slot_id).first()
    if not slot:
        return None

    # Slot can be booked if locked by this user and lock is active, OR if it's available
    can_book = (
        (slot.status == "locked" and slot.locked_by == user_id and slot.locked_until and slot.locked_until >= now) or
        slot.status == "available"
    )

    if not can_book:
        return None

    slot.status = "booked"
    slot.patient_id = user_id
    slot.locked_until = None
    slot.locked_by = None
    db.commit()

    # Create Billing Claim automatically
    claim = models.BillingClaim(
        appointment_id=slot_id,
        patient_id=user_id,
        amount="150.00",
        status="pending",
        created_at=now
    )
    db.add(claim)
    db.commit()
    db.refresh(slot)

    # Audit log
    create_audit_log(db, user_id, "book_slot", f"Booked slot {slot_id} with auto-generated claim {claim.id}")

    return slot


def cancel_appointment(db: Session, slot_id: int, user_id: int):
    slot = db.query(models.AppointmentSlot).filter(models.AppointmentSlot.id == slot_id).first()
    if not slot or slot.status != "booked":
        return None

    # Retrieve user to check role
    user = db.query(models.User).filter(models.User.id == user_id).first()

    # Only clinician or the patient who booked can cancel
    if user.role != "clinician" and slot.patient_id != user_id:
        return None

    slot.status = "available"
    slot.patient_id = None
    slot.locked_until = None
    slot.locked_by = None
    db.commit()
    db.refresh(slot)

    # Audit log
    create_audit_log(db, user_id, "cancel_slot", f"Cancelled appointment slot {slot_id}")

    return slot


# Billing Claims CRUD
def get_billing_claims(db: Session):
    return db.query(models.BillingClaim).all()
