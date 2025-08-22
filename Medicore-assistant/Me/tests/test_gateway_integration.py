import pytest
import requests
import time
import subprocess
import os
import psycopg2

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
        time.sleep(10)
        yield
    finally:
        # Stop services
        subprocess.run(["docker-compose", "-f", docker_compose_file, "down"], check=True)


def get_auth_token():
    """Gets a token from the auth service."""
    # Use a dummy secret for the test token
    from backend.common.security import create_access_token
    with patch('backend.common.config.settings.jwt_secret', "test-secret"):
        return create_access_token("testuser", ["clinician"])

def test_gateway_health(services):
    response = requests.get("http://localhost:8088/health")
    assert response.status_code == 200
    assert response.json()["service"] == "gateway"

def test_get_patient_authenticated(services):
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get("http://localhost:8088/fhir/patient/123", headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == "123"

def test_cache_logic(services):
    # This is a more complex test that requires db access

    # 1. Clear the cache
    conn = psycopg2.connect(
        dbname="medicore_test",
        user="medicore_test",
        password="medicore_test_pw",
        host="localhost",
        port="5433"
    )
    cur = conn.cursor()
    cur.execute("DELETE FROM fhir_cache")
    conn.commit()

    # 2. Make a request to a new resource to populate the cache
    token = get_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    search_url = "http://localhost:8088/fhir/patient/search?name=new_patient"
    response = requests.get(search_url, headers=headers)
    assert response.status_code == 200

    # 3. Check that the item is in the cache
    cur.execute("SELECT * FROM fhir_cache WHERE key LIKE 'Patient::name=new_patient%'")
    rows = cur.fetchall()
    assert len(rows) == 1

    # 4. Make the same request again
    response = requests.get(search_url, headers=headers)
    assert response.status_code == 200

    # 5. The fhir server should not have been called again.
    # This is hard to verify without mocking the fhir server's logs,
    # but we can check that the cache was used by checking the 'fetched_at' time

    cur.execute("SELECT fetched_at FROM fhir_cache WHERE key LIKE 'Patient::name=new_patient%'")
    first_fetch_time = cur.fetchone()[0]

    time.sleep(1)

    response = requests.get(search_url, headers=headers)
    assert response.status_code == 200

    cur.execute("SELECT fetched_at FROM fhir_cache WHERE key LIKE 'Patient::name=new_patient%'")
    second_fetch_time = cur.fetchone()[0]

    # The time should be the same, as the cache was hit
    assert first_fetch_time == second_fetch_time

    cur.close()
    conn.close()
