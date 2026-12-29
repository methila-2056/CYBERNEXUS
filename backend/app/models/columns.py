"""Column type helpers for cross-dialect portability.

PostgreSQL stores ids as BIGINT (matching the BIGSERIAL convention in the
schema design); SQLite requires the INTEGER rowid alias for autoincrement, so
the type degrades to INTEGER there. This keeps `create_all` and migrations
working identically on both backends.
"""

from sqlalchemy import BigInteger, Integer

BigIntegerPk = BigInteger().with_variant(Integer, "sqlite")
