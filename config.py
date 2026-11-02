import os

from dotenv import load_dotenv


load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY is missing from the .env file."
        )

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:@127.0.0.1:3306/classroom_finder",
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Maximum uploaded file size: 20 MB
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024

    APP_TIMEZONE = os.getenv(
        "APP_TIMEZONE",
        "Asia/Dhaka",
    )
    VAPID_PUBLIC_KEY = os.getenv("VAPID_PUBLIC_KEY")
    VAPID_PRIVATE_KEY = os.getenv("VAPID_PRIVATE_KEY")
    VAPID_SUBJECT = os.getenv("VAPID_SUBJECT")