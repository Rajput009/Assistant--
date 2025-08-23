# Testing the MediCore Backend

This document provides instructions on how to run the automated tests for the MediCore backend services.

## Running the Tests

The tests are designed to be run in a containerized environment using Docker Compose. This ensures a consistent testing environment and allows for true integration testing of the services.

### Prerequisites

-   Docker
-   Docker Compose

### Steps

1.  **Start the test environment:**

    From the `Medicore-assistant/Me` directory, run the following command to start the services required for the tests:

    ```bash
    docker-compose -f tests/docker-compose.test.yml up -d
    ```

    This will start the following services:
    -   `postgres`: A PostgreSQL database for the gateway's cache.
    -   `mongo`: a MongoDB database for the patient flow service.
    -   `gateway`: The gateway service.
    -   `patient_flow`: The patient flow service.
    -   `auth`: The auth service.
    -   `fhir-server`: A dummy FHIR server.

2.  **Run the tests:**

    Once the services are running, you can run the tests using `pytest`. From the `Medicore-assistant/Me/backend` directory, run:

    ```bash
    poetry install
    poetry run pytest
    ```

    This will run all the tests in the `tests` directory.

3.  **Stop the test environment:**

    After running the tests, you can stop the services with:

    ```bash
    docker-compose -f tests/docker-compose.test.yml down
    ```
