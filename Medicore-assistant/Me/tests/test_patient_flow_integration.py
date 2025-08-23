import pytest
import requests
import time
import subprocess
import os
from pymongo import MongoClient

# Fixture to manage docker-compose services
@pytest.fixture(scope="module")
def services():
    # Get the directory of the current test file
    test_dir = os.path.dirname(os.path.abspath(__file__))
    docker_compose_file = os.path.join(test_dir, "docker-compose.test.yml")

    # Start services
    try:
        subprocess.run(["docker-compose", "-f", docker_compose_file, "up", "-d"], check=True)
        # Give services time to start
        time.sleep(15)
        yield
    finally:
        # Stop services
        subprocess.run(["docker-compose", "-f", docker_compose_file, "down"], check=True)


def test_patient_flow_health(services):
    response = requests.get("http://localhost:8091/health")
    assert response.status_code == 200
    assert response.json()["service"] == "patient-flow"

def test_enqueue_and_list_queue(services):
    # Connect to mongo
    client = MongoClient("mongodb://localhost:27018")
    db = client.medicore

    # Clear the queue
    db.triage_queue.delete_many({})

    # Enqueue a patient
    response = requests.post("http://localhost:8091/queue", json={"patient_id": "p1", "acuity": 5, "dept": "ED"})
    assert response.status_code == 200
    assert response.json() == {"ok": True}

    # Check that the patient is in the queue
    items = list(db.triage_queue.find({}))
    assert len(items) == 1
    assert items[0]["patient_id"] == "p1"

    # List the queue
    response = requests.get("http://localhost:8091/queue")
    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["patient_id"] == "p1"

    client.close()
