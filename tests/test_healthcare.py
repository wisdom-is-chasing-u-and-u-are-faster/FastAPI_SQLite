import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta

from app.main import app
from app.database import Base, engine
from app.crud import create_appointment_slot

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db():
    # Base.metadata.create_all is called on app import, but let's clear and recreate tables for clean testing
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_patient_registration_login_profile_and_audits():
    # 1. Register new patient (REQ-F-001)
    patient_data = {
        "username": "patient1",
        "password": "password123",
        "role": "patient",
        "name": "Jane Doe",
        "dob": "1990-05-15",
        "email": "jane@example.com",
        "phone": "555-0199",
        "ssn": "123-45-6789"
    }
    response = client.post("/api/healthcare/register", json=patient_data)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "patient1"
    assert data["role"] == "patient"
    assert data["ssn"] == "123-45-6789"  # Decrypted response

    # 2. Log in (REQ-F-003)
    login_data = {
        "username": "patient1",
        "password": "password123"
    }
    response = client.post("/api/healthcare/login", json=login_data)
    assert response.status_code == 200
    token_data = response.json()
    assert "access_token" in token_data
    token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. View Profile & verify HIPAA Audit read logging (REQ-F-004 & REQ-F-011)
    response = client.get("/api/healthcare/profile", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Jane Doe"
    assert response.json()["ssn"] == "123-45-6789"

    # 4. Modify Profile (REQ-F-005 & REQ-F-011)
    update_data = {
        "email": "jane_updated@example.com",
        "phone": "555-9999"
    }
    response = client.put("/api/healthcare/profile", json=update_data, headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == "jane_updated@example.com"
    assert response.json()["phone"] == "555-9999"

    # 5. Verify immutable audit logs exist for read and write (REQ-F-011 & REQ-F-012)
    # Log in as admin to read audit logs
    admin_data = {
        "username": "admin1",
        "password": "adminpassword",
        "role": "billing_admin",
        "name": "Admin Joe",
        "dob": "1980-01-01",
        "email": "admin@example.com",
        "phone": "555-0000",
        "ssn": "000-00-0000"
    }
    client.post("/api/healthcare/register", json=admin_data)
    admin_login = {"username": "admin1", "password": "adminpassword"}
    admin_token = client.post("/api/healthcare/login", json=admin_login).json()["access_token"]

    response = client.get("/api/healthcare/audit_logs", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    logs = response.json()

    # Assert logs contain register, read_profile, and write_profile actions
    actions = [log["action"] for log in logs]
    assert "register" in actions
    assert "read_profile" in actions
    assert "write_profile" in actions


def test_slot_locking_and_booking_protection_and_claims():
    # Setup roles
    patient_data = {
        "username": "patient1",
        "password": "password123",
        "role": "patient",
        "name": "Jane Doe",
        "dob": "1990-05-15",
        "email": "jane@example.com",
        "phone": "555-0199",
        "ssn": "123-45-6789"
    }
    client.post("/api/healthcare/register", json=patient_data)
    patient_tok = client.post("/api/healthcare/login", json={"username": "patient1", "password": "password123"})
    patient_token = patient_tok.json()["access_token"]
    patient_headers = {"Authorization": f"Bearer {patient_token}"}

    patient2_data = {
        "username": "patient2",
        "password": "password123",
        "role": "patient",
        "name": "John Smith",
        "dob": "1985-08-20",
        "email": "john@example.com",
        "phone": "555-0200",
        "ssn": "987-65-4321"
    }
    client.post("/api/healthcare/register", json=patient2_data)
    patient2_tok = client.post("/api/healthcare/login", json={"username": "patient2", "password": "password123"})
    patient2_token = patient2_tok.json()["access_token"]
    patient2_headers = {"Authorization": f"Bearer {patient2_token}"}

    clinician_data = {
        "username": "doc1",
        "password": "docpassword",
        "role": "clinician",
        "name": "Dr. House",
        "dob": "1970-12-12",
        "email": "house@example.com",
        "phone": "555-9000",
        "ssn": "111-11-1111"
    }
    client.post("/api/healthcare/register", json=clinician_data)
    doc_tok = client.post("/api/healthcare/login", json={"username": "doc1", "password": "docpassword"})
    doc_token = doc_tok.json()["access_token"]
    doc_headers = {"Authorization": f"Bearer {doc_token}"}

    admin_data = {
        "username": "admin1",
        "password": "adminpassword",
        "role": "billing_admin",
        "name": "Admin Joe",
        "dob": "1980-01-01",
        "email": "admin@example.com",
        "phone": "555-0000",
        "ssn": "000-00-0000"
    }
    client.post("/api/healthcare/register", json=admin_data)
    admin_tok = client.post("/api/healthcare/login", json={"username": "admin1", "password": "adminpassword"})
    admin_token = admin_tok.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Create a dummy slot using the DB local helper
    from app.database import SessionLocal
    db = SessionLocal()
    slot1 = create_appointment_slot(
        db, "Dr. House",
        datetime.now() + timedelta(days=1),
        datetime.now() + timedelta(days=1, hours=1)
    )
    db.close()

    # 2. View slots (REQ-F-006)
    response = client.get("/api/healthcare/slots", headers=patient_headers)
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["provider_name"] == "Dr. House"

    # 3. Lock slot temporarily (REQ-F-009)
    response = client.post(f"/api/healthcare/slots/{slot1.id}/lock", headers=patient_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "locked"

    # Patient 2 tries to lock the same slot and fails
    response2 = client.post(f"/api/healthcare/slots/{slot1.id}/lock", headers=patient2_headers)
    assert response2.status_code == 400

    # Patient 2 tries to book the locked slot and fails
    response_book_fail = client.post(f"/api/healthcare/slots/{slot1.id}/book", headers=patient2_headers)
    assert response_book_fail.status_code == 400

    # 4. Patient 1 successfully books the locked slot (REQ-F-008 & REQ-F-007)
    response_book_success = client.post(f"/api/healthcare/slots/{slot1.id}/book", headers=patient_headers)
    assert response_book_success.status_code == 200
    assert response_book_success.json()["status"] == "booked"

    # 5. Verify Automatic Invoice/Claim Generation (REQ-F-013 & REQ-F-014)
    response_claims = client.get("/api/healthcare/claims", headers=admin_headers)
    assert response_claims.status_code == 200
    assert len(response_claims.json()) == 1
    assert response_claims.json()[0]["amount"] == "150.00"

    # Patient tries to view billing claims and is forbidden
    response_claims_fail = client.get("/api/healthcare/claims", headers=patient_headers)
    assert response_claims_fail.status_code == 403

    # 6. Clinician Cancels Appointment (REQ-F-010)
    response_cancel = client.post(f"/api/healthcare/slots/{slot1.id}/cancel", headers=doc_headers)
    assert response_cancel.status_code == 200
    assert response_cancel.json()["status"] == "available"
