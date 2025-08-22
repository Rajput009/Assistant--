import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

# Mock the MongoClient before the app is imported
@pytest.fixture(autouse=True)
def mock_mongo():
    with patch('backend.services.patient_flow.main.MongoClient') as mock_client_class:
        mock_client = MagicMock()
        mock_db = MagicMock()
        mock_collection = MagicMock()

        mock_client_class.return_value = mock_client
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection

        yield mock_collection

from backend.services.patient_flow.main import app
client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "patient-flow"

def test_list_beds():
    response = client.get("/beds")
    assert response.status_code == 200
    assert len(response.json()) == 4
    assert "ward" in response.json()[0]

def test_enqueue(mock_mongo):
    response = client.post("/queue", json={"patient_id": "p1", "acuity": 5, "dept": "ED"})
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    mock_mongo.insert_one.assert_called_once_with({"patient_id": "p1", "acuity": 5, "dept": "ED"})

def test_list_queue(mock_mongo):
    mock_mongo.find.return_value.limit.return_value = [{"patient_id": "p1"}, {"patient_id": "p2"}]

    response = client.get("/queue?limit=5")

    assert response.status_code == 200
    assert response.json() == {"items": [{"patient_id": "p1"}, {"patient_id": "p2"}]}
    mock_mongo.find.assert_called_once_with({}, {"_id": 0})
    mock_mongo.find.return_value.limit.assert_called_once_with(5)
