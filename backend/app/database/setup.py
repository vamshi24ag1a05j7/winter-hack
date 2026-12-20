
from app.database.dynamodb import dynamodb
from app.config import settings


def create_table():

    existing_tables = (
        dynamodb.meta.client.list_tables()["TableNames"]
    )

    if settings.DYNAMODB_TABLE in existing_tables:
        print("BlanketRun table already exists.")
        return

    table = dynamodb.create_table(
        TableName=settings.DYNAMODB_TABLE,

        KeySchema=[
            {
                "AttributeName": "PK",
                "KeyType": "HASH"
            },
            {
                "AttributeName": "SK",
                "KeyType": "RANGE"
            }
        ],

        AttributeDefinitions=[
            {
                "AttributeName": "PK",
                "AttributeType": "S"
            },
            {
                "AttributeName": "SK",
                "AttributeType": "S"
            }
        ],

        BillingMode="PAY_PER_REQUEST"
    )

    table.wait_until_exists()

    print("BlanketRun table created successfully.")


if __name__ == "__main__":
    create_table()
