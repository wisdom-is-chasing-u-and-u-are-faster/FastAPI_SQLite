from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer
from jose import jwt
from typing import List

from app import schemas, crud, models
from app.database import SessionLocal
from app.core import security
from app.core.security import decrypt_ssn

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/healthcare/login")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, security.SECRET_KEY, algorithms=[security.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except Exception:
        raise credentials_exception

    db_user = crud.get_user_by_username(db, username=username)
    if db_user is None:
        raise credentials_exception
    return db_user


@router.post("/register", response_model=schemas.HealthcareUserOut)
def register_healthcare_user(user: schemas.HealthcareUserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user_by_username(db, user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    created = crud.create_healthcare_user(db, user)

    # Decrypt SSN for return response
    decrypted = decrypt_ssn(created.encrypted_ssn)
    return schemas.HealthcareUserOut(
        id=created.id,
        username=created.username,
        role=created.role,
        name=created.name,
        dob=created.dob,
        email=created.email,
        phone=created.phone,
        ssn=decrypted
    )


@router.post("/login")
def login_healthcare(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user_by_username(db, user.username)
    if not db_user or not security.verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid credentials")

    token = security.create_access_token({"sub": db_user.username})
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": db_user.role,
        "username": db_user.username
    }


@router.get("/profile", response_model=schemas.HealthcareUserOut)
def get_profile(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Decrypt SSN
    decrypted_ssn = decrypt_ssn(current_user.encrypted_ssn)

    # Log read audit event (HIPAA Audit Log compliance REQ-F-011)
    crud.create_audit_log(
        db,
        current_user.id,
        "read_profile",
        f"Patient profile accessed for user_id={current_user.id}"
    )

    return schemas.HealthcareUserOut(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        name=current_user.name,
        dob=current_user.dob,
        email=current_user.email,
        phone=current_user.phone,
        ssn=decrypted_ssn
    )


@router.put("/profile", response_model=schemas.HealthcareUserOut)
def update_profile(
    profile_data: schemas.ProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if profile_data.email is not None:
        current_user.email = profile_data.email
    if profile_data.phone is not None:
        current_user.phone = profile_data.phone

    db.commit()
    db.refresh(current_user)

    # Log write audit event (HIPAA Audit Log compliance REQ-F-011)
    crud.create_audit_log(
        db,
        current_user.id,
        "write_profile",
        f"Patient profile updated (email/phone) for user_id={current_user.id}"
    )

    dec_ssn = decrypt_ssn(current_user.encrypted_ssn)
    return schemas.HealthcareUserOut(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        name=current_user.name,
        dob=current_user.dob,
        email=current_user.email,
        phone=current_user.phone,
        ssn=dec_ssn
    )


@router.get("/slots", response_model=List[schemas.AppointmentSlotOut])
def get_slots(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return crud.get_available_slots(db, current_user.id)


@router.post("/slots/{id}/lock", response_model=schemas.AppointmentSlotOut)
def lock_slot(id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    locked = crud.lock_appointment_slot(db, id, current_user.id)
    if not locked:
        raise HTTPException(status_code=400, detail="Slot is not available or already locked")
    return locked


@router.post("/slots/{id}/book", response_model=schemas.AppointmentSlotOut)
def book_slot(id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    booked = crud.book_appointment_slot(db, id, current_user.id)
    if not booked:
        raise HTTPException(status_code=400, detail="Appointment slot double-booked or lock expired")
    return booked


@router.post("/slots/{id}/cancel", response_model=schemas.AppointmentSlotOut)
def cancel_slot(id: int, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    cancelled = crud.cancel_appointment(db, id, current_user.id)
    if not cancelled:
        raise HTTPException(status_code=400, detail="Action forbidden or appointment cannot be cancelled")
    return cancelled


@router.get("/claims", response_model=List[schemas.BillingClaimOut])
def get_claims(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Restrict to billing_admin role (REQ-F-014)
    if current_user.role != "billing_admin":
        raise HTTPException(status_code=403, detail="Access denied. Billing Administrators only.")
    return crud.get_billing_claims(db)


@router.get("/audit_logs", response_model=List[schemas.AuditLogOut])
def get_audit_logs(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Only billing_admin or clinicians can query audit logs
    if current_user.role not in ["billing_admin", "clinician"]:
        raise HTTPException(status_code=403, detail="Access denied")
    return crud.get_audit_logs(db)
