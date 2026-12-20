
import os
from uuid import uuid4

import pytest


# Configure the isolated test environment
# BEFORE importing any application modules.

os.environ["APP_ENV"] = "local"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_ACCESS_KEY_ID"] = "local"
os.environ["AWS_SECRET_ACCESS_KEY"] = "local"
os.environ["DYNAMODB_ENDPOINT_URL"] = (
    "http://localhost:8001"
)
os.environ["DYNAMODB_TABLE"] = "BlanketRunTest"


from fastapi.testclient import TestClient

from app.config import settings
from app.database.dynamodb import table
from app.database.setup import create_table
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():

    # Prevent accidental modification of demo data.

    assert settings.APP_ENV == "local"

    assert settings.DYNAMODB_TABLE == "BlanketRunTest"

    assert table.name == "BlanketRunTest"

    assert settings.DYNAMODB_ENDPOINT_URL == (
        "http://localhost:8001"
    )

    create_table()

    yield


def clear_test_table():

    assert table.name == "BlanketRunTest"

    options = {
        "ProjectionExpression": "PK, SK"
    }

    with table.batch_writer() as batch:

        while True:

            response = table.scan(**options)

            for item in response.get("Items", []):

                batch.delete_item(
                    Key={
                        "PK": item["PK"],
                        "SK": item["SK"]
                    }
                )

            last_key = response.get(
                "LastEvaluatedKey"
            )

            if not last_key:
                break

            options["ExclusiveStartKey"] = last_key


@pytest.fixture(autouse=True)
def clean_database(setup_test_database):

    clear_test_table()

    yield

    clear_test_table()


@pytest.fixture
def client():

    with TestClient(app) as test_client:

        yield test_client


def assert_created(response):

    assert response.status_code == 201, (
        response.text
    )

    return response.json()


@pytest.fixture
def create_point(client):

    def factory():

        return assert_created(

            client.post(
                "/api/collection-points",
                json={
                    "name": f"Test Hub {uuid4().hex[:8]}",
                    "address": "Kukatpally, Hyderabad",
                    "contact": "Test Coordinator"
                }
            )

        )

    return factory


@pytest.fixture
def create_donation(client):

    def factory(
        point_id,
        quantity=30,
        item_type="Blanket"
    ):

        return assert_created(

            client.post(
                "/api/inventory/donations",
                json={
                    "collectionPointId": point_id,
                    "itemType": item_type,
                    "quantity": quantity
                }
            )

        )

    return factory


@pytest.fixture
def create_shelter(client):

    def factory(
        quantity=30,
        item_type="Blanket",
        priority="Critical"
    ):

        return assert_created(

            client.post(
                "/api/shelters",
                json={
                    "name": (
                        f"Test Shelter {uuid4().hex[:8]}"
                    ),
                    "address": "Madhapur, Hyderabad",
                    "contact": "Test Coordinator",
                    "itemType": item_type,
                    "requestedQuantity": quantity,
                    "priority": priority
                }
            )

        )

    return factory


@pytest.fixture
def create_volunteer(client):

    def factory(
        capacity=30,
        status="Available"
    ):

        return assert_created(

            client.post(
                "/api/volunteers",
                json={
                    "name": (
                        f"Test Volunteer {uuid4().hex[:8]}"
                    ),
                    "phone": "9000000001",
                    "location": "Kukatpally, Hyderabad",
                    "vehicleType": "Car",
                    "capacity": capacity,
                    "status": status
                }
            )

        )

    return factory


@pytest.fixture
def create_claim(client):

    def factory(
        point,
        shelter,
        volunteer,
        quantity=30,
        item_type="Blanket"
    ):

        return client.post(

            "/api/deliveries/claim",

            json={
                "collectionPointId": point["id"],
                "shelterRequestId": shelter["id"],
                "volunteerId": volunteer["id"],
                "itemType": item_type,
                "quantity": quantity
            }

        )

    return factory


@pytest.fixture
def delivery_setup(
    create_point,
    create_donation,
    create_shelter,
    create_volunteer
):

    point = create_point()

    create_donation(
        point["id"],
        quantity=30
    )

    shelter = create_shelter(
        quantity=30
    )

    volunteer = create_volunteer(
        capacity=30
    )

    return {
        "point": point,
        "shelter": shelter,
        "volunteer": volunteer
    }
