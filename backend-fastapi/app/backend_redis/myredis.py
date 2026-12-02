import json
import redis
import logging


def create_redis_client(redishostname, redisport):
    if redishostname is None or redisport is None:
        raise RuntimeError(
            "Redis configuration missing: set REDISSERVER_hostname and "
            "REDISSERVER_port (env vars) or the [REDISSERVER] section of the settings file"
        )
    try:
        port = int(redisport)
    except (TypeError, ValueError):
        raise RuntimeError(f"Invalid Redis port {redisport!r}: it must be an integer")
    try:
        print(f"Connecting to redis server at {redishostname}:{port}")
        logging.info(f"Connecting to redis server at {redishostname}:{port}")
        r = redis.StrictRedis(
            host=redishostname, port=port, db=0, decode_responses=True
        )
        r.ping()
        logging.info("Connected to Redis server successfully")
        return r
    except Exception as e:
        logging.error(f"Error connecting to Redis server: {e}")
        print(f"Error in create_redis_client: {e}")
        raise RuntimeError(
            f"Cannot connect to Redis server at {redishostname}:{port}: {e}"
        ) from e


def get_redis_status(redis_client):
    try:
        redis_client.ping()
        return "ok"
    except:
        return "error"


def _matches_list_item(item, value, version):
    """Exact match for sidebar list entries.

    Entries are either plain strings (ids, "id # id") or JSON objects with
    name/version fields. Substring matching would remove the wrong entry
    (e.g. value "myquery" would also match "othermyquery").
    """
    if item == value and not version:
        return True
    try:
        parsed = json.loads(item)
    except (ValueError, TypeError):
        parsed = None
    if isinstance(parsed, dict):
        fields = [str(field) for field in parsed.values()]
        if value in fields and (not version or version in fields):
            return True
        return False
    parts = [part.strip() for part in item.split("#")]
    if value in parts and (not version or version in parts):
        return True
    return version == "" and item == value


def remove_item_from_redis_list(redis_client, listname, value, version=""):
    items = redis_client.lrange(listname, 0, -1)
    for item in items:
        if _matches_list_item(item, value, version):
            redis_client.lrem(listname, 1, item)
            return 1
    return 0


def forget_redis_list(redis_client, *listnames):
    """Drop sidebar caches so the next read asks the openEHR server again.

    Used after a definition (template, archetype) is stored or deleted: the
    cached list is a copy of what the server holds, and patching a copy from a
    response that may name the artefact differently than the list endpoint does
    is how a stale entry survives. Dropping it costs one request on the next
    popup open.
    """
    if not redis_client:
        return 0
    if get_redis_status(redis_client) != "ok":
        return 0
    return redis_client.delete(*listnames)
