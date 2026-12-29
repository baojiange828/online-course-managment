from datetime import datetime

from sqlalchemy import BigInteger, Integer, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import DeclarativeBase


# SQLite only supports AUTOINCREMENT on INTEGER primary keys; MySQL uses BIGINT
BigIntType = BigInteger().with_variant(Integer, "sqlite")
MediumTextType = Text().with_variant(MEDIUMTEXT, "mysql")


def utc_or_local_now() -> datetime:
    """Return timezone-naive current datetime matching MySQL DATETIME / NOW()."""
    return datetime.now()


class Base(DeclarativeBase):
    pass
