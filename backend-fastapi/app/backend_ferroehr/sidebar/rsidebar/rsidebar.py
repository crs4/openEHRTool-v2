from fastapi import Request
from url_normalize import url_normalize
import json
import redis
from app.backend_redis.myredis import get_redis_status
from app.utils import get_logger
from app.backend_ferroehr import (
    parse_json_response,
    shared_http_client,
    fetch_get_data,
    fetch_post_data,
)


async def get_sidebar_ehrs_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    redis_client: redis.StrictRedis | None,
):
    logger = get_logger(request)
    logger.debug("Inside get_sidebar_ehrs_ferroehr")
    async with shared_http_client(request) as client:
        if redis_client:
            redistatus = get_redis_status(redis_client)
            if (
                redistatus == "ok"
                and redis_client.exists("key_ehrs")
                and redis_client.llen("key_ehrs") > 0
            ):
                # Retrieve data from Redis
                logger.debug("Retrieving data from Redis")
                ehrs = redis_client.lrange("key_ehrs", 0, -1)
                if len(ehrs) != 0:
                    return ehrs
                logger.debug("No EHRs found in Redis")
        logger.debug("Retrieving data from FerroEHR server")

        # Retrieve data from FerroEHR server: the same AQL works on both
        # platforms
        ehrs = []
        myurl = url_normalize(url_base + "query/aql")
        data = {}
        aqltext = "select e/ehr_id/value FROM EHR e"
        data["q"] = aqltext
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=json.dumps(data)
        )

        if 199 < response.status_code < 210:
            ehrs_rows = parse_json_response(response)["rows"]
            ehrs = [t[0] for t in ehrs_rows]

            if redis_client and get_redis_status(redis_client) == "ok":
                redis_client.delete("key_ehrs")
                redis_client.lpush("key_ehrs", *ehrs)
        else:
            ehrs = ["Unavailable"]
        return ehrs


async def get_sidebar_templates_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    redis_client: redis.StrictRedis | None,
):
    logger = get_logger(request)
    logger.debug("inside get_sidebar_templates_ferroehr")
    async with shared_http_client(request) as client:
        logger.debug("Retrieving data from FerroEHR server")
        templates = []
        myurl = url_normalize(url_base + "definition/template/adl1.4")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(
            client=client, url=myurl, headers=headers
        )
        if 199 < response.status_code < 210:
            templates = parse_json_response(response)
            if redis_client and get_redis_status(redis_client) == "ok":
                redis_client.delete("key_templates")
                for t in templates:
                    redis_client.lpush("key_templates", json.dumps(t))
        else:
            return ["Unavailable"]
        return templates


async def get_sidebar_compositions_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    redis_client: redis.StrictRedis | None,
):
    logger = get_logger(request)
    logger.debug("Inside get_sidebar_compositions_ferroehr")
    async with shared_http_client(request) as client:
        if redis_client:
            redistatus = get_redis_status(redis_client)
            if (
                redistatus == "ok"
                and redis_client.exists("key_compositions")
                and redis_client.llen("key_compositions") > 0
            ):
                # retrieve data from redis
                logger.debug("Retrieving data from Redis")
                compositions = redis_client.lrange("key_compositions", 0, -1)
                if len(compositions) != 0:
                    return compositions
                logger.debug("No compositions found in Redis")
        logger.debug("Retrieving data from FerroEHR server")
        compositions = []
        myurl = url_normalize(url_base + "query/aql")
        data = {}
        aqltext = "SELECT c/uid/value,e/ehr_id/value FROM EHR e CONTAINS COMPOSITION c"
        data["q"] = aqltext
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_post_data(
            client=client, url=myurl, headers=headers, data=json.dumps(data)
        )
        compositions = {}
        if 199 < response.status_code < 210:
            comp_rows = parse_json_response(response)["rows"]
            compositions = [str(c[0]) + " # " + str(c[1]) for c in comp_rows]
            if redis_client and get_redis_status(redis_client) == "ok":
                redis_client.delete("key_compositions")
                redis_client.lpush("key_compositions", *compositions)
        else:
            compositions = ["Unavailable"]
        return compositions


# FerroEHR's AQL reads the demographic roots only: PERSON, ORGANISATION and
# ROLE. It refuses AGENT and GROUP ("a demographic root is PERSON,
# ORGANISATION or ROLE") and exposes no list endpoint for them, so a party of
# those two kinds is reachable by id but cannot be listed.
PARTY_AQL_ROOTS = (("person", "PERSON"), ("organisation", "ORGANISATION"), ("role", "ROLE"))


async def get_sidebar_parties_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    redis_client: redis.StrictRedis | None,
):
    logger = get_logger(request)
    logger.debug("inside get_sidebar_parties_ferroehr")
    async with shared_http_client(request) as client:
        if redis_client:
            redistatus = get_redis_status(redis_client)
            if (
                redistatus == "ok"
                and redis_client.exists("key_parties")
                and redis_client.llen("key_parties") > 0
            ):
                # retrieve data from redis
                logger.debug("Retrieving data from Redis")
                parties = redis_client.lrange("key_parties", 0, -1)
                if len(parties) != 0:
                    return parties
                logger.debug("No parties found in Redis")
        logger.debug("Retrieving data from FerroEHR server")

        # one AQL per queryable party kind: the kind is what the popup shows
        # next to the id, so it has to come from the query that found it
        parties = []
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        for partytype, root in PARTY_AQL_ROOTS:
            myurl = url_normalize(url_base + "query/aql")
            data = {"q": f"SELECT p/uid/value FROM {root} p"}
            response = await fetch_post_data(
                client=client, url=myurl, headers=headers, data=json.dumps(data)
            )
            if not 199 < response.status_code < 210:
                return ["Unavailable"]
            rows = parse_json_response(response)["rows"]
            parties.extend(f"{row[0]} # {partytype}" for row in rows)

        if redis_client and get_redis_status(redis_client) == "ok":
            redis_client.delete("key_parties")
            if parties:
                # rpush, not lpush: the cache is read back with lrange and the
                # popup should list people, organisations and roles in the
                # order the queries returned them, newest party last (a create
                # appends with rpush as well)
                redis_client.rpush("key_parties", *parties)
        return parties


async def get_sidebar_queries_ferroehr(
    request: Request,
    auth: str,
    url_base: str,
    redis_client: redis.StrictRedis | None,
):
    logger = get_logger(request)
    logger.debug("inside get_sidebar_queries_ferroehr")
    async with shared_http_client(request) as client:
        if redis_client:
            redistatus = get_redis_status(redis_client)
            if (
                redistatus == "ok"
                and redis_client.exists("key_queries")
                and redis_client.llen("key_queries") > 0
            ):
                # retrieve data from redis
                queries = redis_client.lrange("key_queries", 0, -1)
                queries = [json.loads(q) for q in queries]
                if len(queries) != 0:
                    return queries
                logger.debug("No queries found in Redis")
        logger.debug("Retrieving data from FerroEHR server")
        queries = []
        # GET /definition/query (no name) lists every stored query
        myurl = url_normalize(url_base + "definition/query")
        headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        response = await fetch_get_data(client=client, url=myurl, headers=headers)
        if 199 < response.status_code < 210:
            payload = parse_json_response(response)
            # accept both the bare JSON array and the {"versions": [...]} wrapper
            queries = payload.get("versions", []) if isinstance(payload, dict) else payload
            if len(queries) == 0:
                queries = ["Unavailable"]
                return queries
            if redis_client and get_redis_status(redis_client) == "ok":
                redis_client.delete("key_queries")
                for q in queries:
                    redis_client.lpush("key_queries", json.dumps(q))
        else:
            return ["Unavailable"]
        return queries
