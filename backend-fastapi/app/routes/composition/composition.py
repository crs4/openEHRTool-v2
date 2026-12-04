from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import is_ferroehr
from app.utils import get_url_base_tags
from app.backend_redis.myredis import remove_item_from_redis_list
from fastapi.responses import JSONResponse

from app.backend_ehrbase.composition.composition import (
    get_composition_ehrbase,
    post_composition_ehrbase,
    put_composition_ehrbase,
    get_compositionv_ehrbase,
    delete_composition_ehrbase,
    get_example_composition_ehrbase,
    post_batch_composition_ehrbase,
    get_composition_tags_ehrbase,
    put_composition_tags_ehrbase,
    delete_composition_tag_ehrbase,
)
from app.backend_ferroehr.composition.composition import (
    get_composition_ferroehr,
    post_composition_ferroehr,
    put_composition_ferroehr,
    get_compositionv_ferroehr,
    delete_composition_ferroehr,
    get_example_composition_ferroehr,
    get_example_composition_adl2_ferroehr,
    get_composition_tags_ferroehr,
    put_composition_tags_ferroehr,
    delete_composition_tag_ferroehr,
    post_batch_composition_ferroehr,
)
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
from app.models.composition.composition import (
    get_composition_enum_value,
    CompositionPost,
    CompositionPostBatch,
)
from app.models.template.template import get_adl_enum_value
from app.models import VersionedObjectId
from datetime import datetime
from lxml import etree

router = APIRouter()


@router.post("/")
async def post_composition(
    request: Request,
    data: CompositionPost,
    ehrid: UUID = Query(None),
    templateid: str = Query(None),
    format: str = Query(None),
    check: Optional[bool] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_composition")
    composition = data.composition
    logger.debug(f"composition: {composition}")
    format = get_composition_enum_value(format)
    if format == "xml":
        try:
            xml_bytes = composition.encode("utf-8")
            root = etree.fromstring(xml_bytes)
            composition = etree.tostring(root)
        except Exception as e:
            logger.error(f"unable to read composition: {e}")
            raise HTTPException(status_code=400, detail="Unable to read composition")
    else:
        try:
            compositionjson = json.loads(composition)
            composition = json.dumps(compositionjson)
        except Exception as e:
            logger.error(f"unable to read composition: {e}")
            raise HTTPException(status_code=400, detail="Unable to read composition")
    try:
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        ehrid = str(ehrid)
        response = await select_backend(
            session, post_composition_ehrbase, post_composition_ferroehr
        )(
            request,
            auth,
            url_base,
            url_base_ecis,
            ehrid,
            templateid,
            composition,
            format,
            ehrbase_version,
            check,
        )
        compositionid = response["compositionid"]
        insertlogline(
            redis_client,
            f"Post composition: composition= {compositionid},for templateid={templateid} and ehrid={ehrid}, posted successfully",
        )
        # update redis composition list
        new_element = compositionid + " # " + ehrid
        redis_client.rpush("key_compositions", new_element)

        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during post_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post composition: composition, for templateid={templateid} and ehrid={ehrid}, could not be inserted successfully",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_composition"
            )


@router.put("/{compositionvid}")
async def put_composition(
    request: Request,
    compositionvid: str,
    data: CompositionPost,
    ehrid: UUID = Query(None),
    templateid: str = Query(None),
    format: str = Query(None),
    check: Optional[bool] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_composition")
    composition = data.composition
    logger.debug(f"composition: {composition}")
    format = get_composition_enum_value(format)
    compositionvid = compositionvid.replace("%3A", ":")
    try:
        VersionedObjectId(compositionvid)
    except Exception as e:
        raise HTTPException(
            status_code=400, detail="Invalid composition versioned id format"
        )

    if format == "xml":
        try:
            xml_bytes = composition.encode("utf-8")
            root = etree.fromstring(xml_bytes)
            composition = etree.tostring(root)
        except Exception as e:
            logger.error(f"unable to read composition: {e}")
            raise HTTPException(status_code=400, detail="Unable to read composition")
    else:
        try:
            compositionjson = json.loads(composition)
            composition = json.dumps(compositionjson)
        except Exception as e:
            logger.error(f"unable to read composition: {e}")
            raise HTTPException(status_code=400, detail="Unable to read composition")
    try:
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        ehrid = str(ehrid)
        response = await select_backend(
            session, put_composition_ehrbase, put_composition_ferroehr
        )(
            request,
            auth,
            url_base,
            url_base_ecis,
            ehrid,
            templateid,
            composition,
            format,
            ehrbase_version,
            check,
            compositionvid,
        )
        insertlogline(
            redis_client,
            f"Post composition: composition= {compositionvid},for templateid={templateid} and ehrid={ehrid}, updated successfully",
        )
        # update redis composition list
        new_element = response["compositionvid"] + " # " + ehrid
        redis_client.rpush("key_compositions", new_element)

        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during put_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Put composition: composition, for templateid={templateid} and ehrid={ehrid}, could not be updated successfully",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            raise HTTPException(
                status_code=500, detail="Server error during put_composition"
            )


@router.get("/example")
async def get_example_composition(
    request: Request,
    templateid: str = Query(None),
    format: str = Query(None),
    adl: str = Query("adl1.4"),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_composition")

    # the ADL generation of the source template is the user's choice
    adl = get_adl_enum_value(adl)
    if adl == "adl2" and not is_ferroehr(session):
        raise HTTPException(
            status_code=400, detail="ADL2.0 example compositions are only supported on FerroEHR"
        )

    try:
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        format = get_composition_enum_value(format)
        if adl == "adl2":
            response = await get_example_composition_adl2_ferroehr(
                request, auth, url_base, templateid, format
            )
        else:
            response = await select_backend(
                session, get_example_composition_ehrbase, get_example_composition_ferroehr
            )(
                request,
                auth,
                url_base,
                url_base_ecis,
                templateid,
                format,
                ehrbase_version,
            )
        insertlogline(
            redis_client,
            f"Get example composition: example composition for templateid={templateid}   retrieved successfully in format={format}",
        )
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_example_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get example composition: example composition for templateid={templateid} and format={format} could not be retrieved",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_examaple_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_example_composition"
            )


@router.get("/{compositionid}/tags")
async def get_composition_tags(
    request: Request,
    compositionid: UUID,
    ehrid: UUID = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_composition_tags")
    compositionid = str(compositionid)
    ehrid = str(ehrid)

    try:
        # FerroEHR serves tags under the openEHR tree, EHRbase under the
        # experimental Item Tag root: each backend gets its own base
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, get_composition_tags_ehrbase, get_composition_tags_ferroehr
        )(request, auth, tags_base, ehrid, compositionid)
        insertlogline(
            redis_client,
            f"Get composition tags: tags of composition {compositionid} retrieved successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_composition_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get composition tags: tags of composition {compositionid} could not be retrieved",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_composition_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_composition_tags"
            )


@router.put("/{compositionid}/tags")
async def put_composition_tags(
    request: Request,
    compositionid: UUID,
    data: dict = None,
    ehrid: UUID = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_composition_tags")
    compositionid = str(compositionid)
    ehrid = str(ehrid)
    tags = (data or {}).get("tags", "")
    if not tags:
        raise HTTPException(status_code=400, detail="tags body is required")

    try:
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, put_composition_tags_ehrbase, put_composition_tags_ferroehr
        )(request, auth, tags_base, ehrid, compositionid, tags)
        insertlogline(
            redis_client,
            f"Update composition tags: tags of composition {compositionid} replaced successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during put_composition_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Update composition tags: tags of composition {compositionid} could not be replaced",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_composition_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_composition_tags"
            )


@router.delete("/{compositionid}/tags/{tagkey}")
async def delete_composition_tag(
    request: Request,
    compositionid: UUID,
    tagkey: str,
    ehrid: UUID = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_composition_tag")
    compositionid = str(compositionid)
    ehrid = str(ehrid)

    try:
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, delete_composition_tag_ehrbase, delete_composition_tag_ferroehr
        )(request, auth, tags_base, ehrid, compositionid, tagkey)
        insertlogline(
            redis_client,
            f"Delete composition tag: key {tagkey} of composition {compositionid} deleted successfully",
        )
        return {"tags": response.get("tags", {"status": "success"})}
    except Exception as e:
        logger.error(f"An exception occurred during delete_composition_tag: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete composition tag: key {tagkey} of composition {compositionid} could not be deleted",
            )
            return JSONResponse(
                content={"tags": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_composition_tag: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_composition_tag"
            )


@router.get("/{compositionid}")
async def get_composition(
    request: Request,
    compositionid: str,
    ehrid: UUID = Query(None),
    format: str = Query(None),
    templateid: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_composition")
    try:
        compositionid = compositionid.replace("%3A", ":")
        if ":" in compositionid:
            VersionedObjectId(compositionid)
        else:
            UUID(compositionid)
    except Exception as e:
        logger.error(f"Invalid compositionid: {compositionid}")
        raise HTTPException(status_code=400, detail="Invalid compositionid")

    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        format = get_composition_enum_value(format)
        response = await select_backend(
            session, get_composition_ehrbase, get_composition_ferroehr
        )(
            request,
            auth,
            url_base,
            url_base_ecis,
            compositionid,
            ehrid,
            format,
            ehrbase_version,
            templateid or "",
        )
        insertlogline(
            redis_client,
            f"Get composition: composition compid={compositionid} ehrid={ehrid} and format={format} retrieved successfully",
        )
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get composition: composition compid={compositionid} ehrid={ehrid} and format={format} could not be retrieved",
            )
            # A 404 means the sidebar entry is stale (the composition was
            # removed outside the tool, e.g. the server was reset): dropping it
            # keeps the sidebar from offering an id that can never be read.
            if get_exception_status_code(e) == 404 and redis_client:
                remove_item_from_redis_list(
                    redis_client, "key_compositions", ehrid, compositionid
                )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_composition"
            )


@router.get("/versioned/{compositionid}")
async def get_compositionv(
    request: Request,
    compositionid: UUID,
    ehrid: UUID = Query(None),
    data: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_compositionv")
    option = 0
    try:
        compositionid = str(compositionid)
        ehrid = str(ehrid)
        url_base = session["url_base"]
        if data == "":
            option = 5
        elif data == "versionedinfo":
            option = 1
        elif data == "versionedhistory":
            option = 2
        elif "::" in data:
            try:
                VersionedObjectId(data)
                option = 4
            except ValueError:
                pass
        else:
            try:
                datetime.fromisoformat(data)
                option = 3
            except ValueError:
                pass
        if option == 0:
            raise HTTPException(status_code=400)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid data")

    try:
        response = await select_backend(
            session, get_compositionv_ehrbase, get_compositionv_ferroehr
        )(
            request,
            auth,
            url_base,
            compositionid,
            ehrid,
            option,
            data,
        )
        if option == 1:
            insertlogline(
                redis_client,
                f"Get versioned composition: versioned composition info for compid={compositionid} ehrid={ehrid} retrieved successfully",
            )
        elif option == 2:
            insertlogline(
                redis_client,
                f"Get versioned composition: versioned composition history for compid={compositionid} ehrid={ehrid} retrieved successfully",
            )
        elif option == 3:
            insertlogline(
                redis_client,
                f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} at time={data} retrieved successfully",
            )
        elif option == 4:
            insertlogline(
                redis_client,
                f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} and version={data} retrieved successfully",
            )
        elif option == 5:
            insertlogline(
                redis_client,
                f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} retrieved successfully",
            )
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_compositionv: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if option == 1:
                insertlogline(
                    redis_client,
                    f"Get versioned composition: versioned composition info for compid={compositionid} ehrid={ehrid} could not be retrieved",
                )
            elif option == 2:
                insertlogline(
                    redis_client,
                    f"Get versioned composition: versioned composition history for compid={compositionid} ehrid={ehrid} could not be retrieved",
                )
            elif option == 3:
                insertlogline(
                    redis_client,
                    f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} at time={data} could not be retrieved",
                )
            elif option == 4:
                insertlogline(
                    redis_client,
                    f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} and version={data} could not be retrieved",
                )
            elif option == 5:
                insertlogline(
                    redis_client,
                    f"Get versioned composition: versioned composition for compid={compositionid} ehrid={ehrid} could not be retrieved",
                )

            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during get_compositionv: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_compositionv"
            )


@router.delete("/{compositionvid}")
async def delete_composition(
    request: Request,
    compositionvid: str,
    ehrid: UUID = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_composition")
    try:
        compositionvid = compositionvid.replace("%3A", ":")
        VersionedObjectId(compositionvid)
    except Exception as e:
        logger.error(f"Invalid compositionvid: {compositionvid}")
        raise HTTPException(status_code=400, detail="Invalid compositionvid")

    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, delete_composition_ehrbase, delete_composition_ferroehr
        )(
            request,
            auth,
            url_base,
            compositionvid,
            ehrid,
        )
        insertlogline(
            redis_client,
            f"Delete composition: composition compvid={compositionvid} ehrid={ehrid} deleted successfully",
        )
        # The sidebar list is a Redis cache: without this the deleted
        # composition keeps being offered (and then 404s on retrieval).
        if redis_client:
            removed = remove_item_from_redis_list(
                redis_client, "key_compositions", ehrid, compositionvid
            )
            if removed:
                logger.debug(
                    f"Removed composition {compositionvid} from ehr {ehrid} from Redis"
                )
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during delete_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete composition: composition compvid={compositionvid} ehrid={ehrid} could not be deleted",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during deleted_composition"
            )


@router.post("/batch")
async def post_batch_composition(
    request: Request,
    data: CompositionPostBatch,
    ehrid: Optional[str] = Query(None),
    templateid: str = Query(...),
    format: str = Query(...),
    check: bool = Query(...),
    method: str = Query(...),
    onthefly: bool = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_batch_composition")
    compositions = data.compositions
    logger.debug(f"#composition: {len(compositions)}")
    format = get_composition_enum_value(format)
    # check all compositions
    if format == "xml":
        for i, composition in enumerate(compositions):
            try:
                xml_bytes = composition.encode("utf-8")
                root = etree.fromstring(xml_bytes)
            except Exception as e:
                logger.error(f"unable to read composition {i}: {e}")
                raise HTTPException(
                    status_code=400, detail=f"Unable to read composition {i}"
                )
    else:
        for i, composition in enumerate(compositions):
            try:
                compositionjson = json.loads(composition)
            except Exception as e:
                logger.error(f"unable to read composition {i}: {e}")
                raise HTTPException(
                    status_code=400, detail=f"Unable to read composition {i}"
                )
    if ehrid is not None:
        try:
            ehrid = str(ehrid)
            UUID(ehrid)
        except Exception as e:
            logger.error(f"Invalid ehrid: {ehrid}")
            raise HTTPException(status_code=400, detail="Invalid ehrid")

    try:
        url_base = session["url_base"]
        url_base_ecis = session["url_base_ecis"]
        ehrbase_version = session["ehrbase_version"]
        response = await select_backend(
            session, post_batch_composition_ehrbase, post_batch_composition_ferroehr
        )(
            request,
            auth,
            url_base,
            url_base_ecis,
            ehrid,
            templateid,
            compositions,
            format,
            ehrbase_version,
            check,
            method,
            onthefly,
            redis_client,
        )
        if method == "sameehrid":
            ehrid = response["ehrid"]
            compositionids = response["compositionids"]
            insertlogline(
                redis_client,
                f"Post batch composition same ehrid: compositions= {compositionids},for templateid={templateid} and ehrid={ehrid}, posted successfully",
            )

            # update redis composition list
            for compositionid in compositionids:
                new_element = compositionid + " # " + ehrid
                redis_client.rpush("key_compositions", new_element)
        else:
            ehrids = response["ehrids"]
            compositionids = response["compositionids"]
            insertlogline(
                redis_client,
                f"Post batch composition different ehrid: compositions= {compositionids},for templateid={templateid} and ehrids={ehrids}, posted successfully",
            )
            # update redis composition list
            for compositionid, ehrid in zip(compositionids, ehrids):
                new_element = compositionid + " # " + ehrid
                redis_client.rpush("key_compositions", new_element)
        return JSONResponse(
            content={"composition": response["composition"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during post_batch_composition: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post batch composition: some composition, for templateid={templateid} and ehrid={ehrid}, could not be inserted successfully",
            )
            return JSONResponse(
                content={"composition": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_batch_composition: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_batch_composition"
            )
