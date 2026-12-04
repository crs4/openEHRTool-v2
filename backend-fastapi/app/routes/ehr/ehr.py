from fastapi import APIRouter, HTTPException, Request, Depends, Query
from uuid import UUID
from app.utils import get_logger
from app.utils import insertlogline
from app.utils import get_exception_status_code
from app.utils import select_backend
from app.utils import is_ferroehr
from app.utils import get_url_base_tags
from fastapi.responses import JSONResponse
from app.backend_ehrbase.ehr.ehr import (
    get_ehr_by_ehrid_ehrbase,
    get_ehr_by_sid_sns_ehrbase,
    post_ehr_by_ehrid_ehrbase,
    post_ehr_by_sid_sns_ehrbase,
    post_ehr_by_ehrstatus_ehrbase,
    put_ehrstatus_ehrbase,
    get_ehrstatus_ehrbase,
    get_ehrstatus_versioned_ehrbase,
    post_directory_ehrbase,
    put_directory_ehrbase,
    get_directory_ehrbase,
    delete_directory_ehrbase,
    get_ehrstatus_tags_ehrbase,
    put_ehrstatus_tags_ehrbase,
    delete_ehrstatus_tag_ehrbase,
)
from app.backend_ferroehr.ehr.ehr import (
    get_ehr_by_ehrid_ferroehr,
    get_ehr_by_sid_sns_ferroehr,
    post_ehr_by_ehrid_ferroehr,
    post_ehr_by_sid_sns_ferroehr,
    post_ehr_by_ehrstatus_ferroehr,
    put_ehrstatus_ferroehr,
    get_ehrstatus_ferroehr,
    get_ehrstatus_versioned_ferroehr,
    post_directory_ferroehr,
    put_directory_ferroehr,
    get_directory_ferroehr,
    delete_directory_ferroehr,
    get_ehr_tags_ferroehr,
    get_ehrstatus_tags_ferroehr,
    put_ehrstatus_tags_ferroehr,
    delete_ehrstatus_tag_ferroehr,
)
import redis
from app.dependencies.redis_dependency import get_redis_client
from app.dependencies.session_dependency import require_session as get_session_dep
from typing import Optional
import json
from app.models.ehr.ehr import (
    VersionedObjectId,
    EhrStatusPost,
    EhrStatusGetPut,
    DirectoryPost,
    DirectoryPut,
    get_ehr_enum_value,
)
from datetime import datetime

router = APIRouter()


@router.get("/{ehrid}")
async def get_ehr_by_ehrid(
    request: Request,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_ehrid")
    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, get_ehr_by_ehrid_ehrbase, get_ehr_by_ehrid_ferroehr
        )(request, auth, url_base, ehrid)
        insertlogline(
            redis_client, "Get EHR by ehrid: ehr " + ehrid + " retrieved successfully"
        )
        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_ehr_by_ehrid: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Get EHR by ehrid: ehr " + ehrid + " could not be retrieved",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during get_ehr_by_ehrid: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehr_by_ehrid"
            )


@router.get("/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}")
async def get_ehr_by_sid_sns(
    request: Request,
    subjectid: str,
    subjectnamespace: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehr_by_sid_sns")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, get_ehr_by_sid_sns_ehrbase, get_ehr_by_sid_sns_ferroehr
        )(request, auth, url_base, subjectid, subjectnamespace)
        insertlogline(
            redis_client,
            f"Get EHR by subjectid={subjectid} and subjectnamespace={subjectnamespace}: ehr "
            + response["ehrid"]
            + " retrieved successfully",
        )
        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_ehr_by_sid_sns: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get EHR by subjectid={subjectid} and subjectnamespace={subjectnamespace}: ehr could not be retrieved",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(
                f"An exception occurred during get_ehr_by_subjectid_subjectnamespace: {e}"
            )
            raise HTTPException(
                status_code=500,
                detail="Server error during get_ehr_by_subjectid_subjectnamespace",
            )


@router.post("/ehrstatus")
async def post_ehr_by_ehrstatus(
    request: Request,
    data: EhrStatusPost,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrstatus")
    try:
        ehrstatus = data.ehrstatus
        print(ehrstatus)
        logger.debug(f"ehrstatus={ehrstatus}")
        ehrstatusjson = json.loads(ehrstatus)
        ehrstatus = json.dumps(ehrstatusjson)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, post_ehr_by_ehrstatus_ehrbase, post_ehr_by_ehrstatus_ferroehr
        )(request, auth, url_base, ehrstatus)
        ehrid = response["ehrid"]
        insertlogline(
            redis_client,
            "Post EHR by ehrstatus: ehr " + str(ehrid) + " posted successfully",
        )

        # Insert ehrid into redis list for fast retrieval
        redis_client.rpush("key_ehrs", ehrid)
        logger.debug("Data inserted into Redis")

        responsetext = "Successfully posted ehrstatus. ehrid=" + str(response["ehrid"])
        return JSONResponse(content={"ehr": responsetext}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_ehr_by_ehrstatus: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, "Post EHR by ehrstatus: EHRStatus could not be inserted"
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during post_ehr_by_ehrstatus: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_ehr_by_ehrstatus"
            )


@router.get("/{ehrid}/ehrstatus")
async def get_ehrstatus(
    request: Request,
    ehrid: UUID,
    data: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus")
    option = 0
    try:
        if data == "" or data == None:
            option = 1
        elif "::" in data:  # determine if data is a valid versionedId
            try:
                VersionedObjectId(data)
                option = 3
            except ValueError:
                pass
        else:  # determine if data is a valid date
            try:
                datetime.fromisoformat(data)
                option = 2
            except ValueError:
                pass

        if option == 0:
            raise HTTPException(status_code=400)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid data")
    try:
        logger.debug(f"data={data}")
        logger.debug(f"option={option}")
        logger.debug(f"ehrid={ehrid}")
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, get_ehrstatus_ehrbase, get_ehrstatus_ferroehr
        )(request, auth, url_base, ehrid, data, option)
        if option == 1:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus: ehrstatus for ehrid="
                + ehrid
                + " retrieved successfully",
            )
        elif option == 2:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus: ehrstatus for ehrid="
                + ehrid
                + " and date="
                + data
                + " retrieved successfully",
            )
        else:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus: ehrstatus for ehrid="
                + ehrid
                + " and versionedId="
                + data
                + " retrieved successfully",
            )
        return JSONResponse(
            content={"ehrstatus": response["ehrstatus"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_ehrstatus: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if option == 1:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus: ehrstatus for ehrid="
                    + ehrid
                    + " could not be retrieved",
                )
            elif option == 2:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus: ehrstatus for ehrid="
                    + ehrid
                    + " and date="
                    + data
                    + " could not be retrieved",
                )
            elif option == 3:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus: ehrstatus for ehrid="
                    + ehrid
                    + " and versionedId="
                    + data
                    + " could not be retrieved",
                )
            else:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus: It could not be retrieved",
                )

            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during get_ehrstatus: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehrstatus"
            )


@router.put("/ehrstatus")
async def put_ehrstatus(
    request: Request,
    data: EhrStatusGetPut,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus")
    try:
        ehrstatus = data.ehrstatus
        ehrid = str(data.ehrid)
        ehrstatusVersionedId = str(data.ehrstatusVersionedId)
        logger.debug(f"ehrstatus={ehrstatus}")
        logger.debug(f"ehrid={ehrid}")
        logger.debug(f"ehrstatusVersionedId={ehrstatusVersionedId}")
        ehrstatusjson = json.loads(ehrstatus)
        ehrstatus = json.dumps(ehrstatusjson)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, put_ehrstatus_ehrbase, put_ehrstatus_ferroehr
        )(request, auth, url_base, ehrstatus, ehrid, ehrstatusVersionedId)
        insertlogline(
            redis_client,
            "Put EHR ehrstatus: ehrid="
            + ehrid
            + " ehrstatusVersionedId="
            + str(ehrstatusVersionedId)
            + " posted successfully",
        )
        responsetext = (
            "Successfully modified ehrstatus for EHR with ehrid="
            + ehrid
            + " ehrstatusVersionedId="
            + ehrstatusVersionedId
        )
        return JSONResponse(content={"ehr": responsetext}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_ehrstatus: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client, "Put EHR ehrstatus: EHRStatus could not be updated"
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during put_ehrstatus: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_ehrstatus"
            )


@router.post("/")
async def post_ehr_by_ehrid_without(
    request: Request,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrid without")
    try:
        ehrid = ""
        url_base = session["url_base"]
        response = await select_backend(
            session, post_ehr_by_ehrid_ehrbase, post_ehr_by_ehrid_ferroehr
        )(request, auth, url_base, ehrid)
        ehrid = response["ehrid"]
        insertlogline(
            redis_client, "Post EHR by ehrid: ehr " + ehrid + " posted successfully"
        )

        # Insert ehrid into redis list for fast retrieval
        redis_client.rpush("key_ehrs", ehrid)
        logger.debug("Data inserted into Redis")

        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_ehr_by_ehrid_without: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Post EHR by ehrid without ehrid: ehr could not be created",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during post_ehr_by_ehrid_without: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_ehr_by_ehrid_without"
            )


@router.post("/{ehrid}")
async def post_ehr_by_ehrid_with(
    request: Request,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_ehrid_with")
    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, post_ehr_by_ehrid_ehrbase, post_ehr_by_ehrid_ferroehr
        )(request, auth, url_base, ehrid)
        ehrid = response["ehrid"]
        insertlogline(
            redis_client, "Post EHR by ehrid: ehr " + ehrid + " posted successfully"
        )
        # Insert ehrid into redis list for fast retrieval
        redis_client.rpush("key_ehrs", ehrid)
        logger.debug("Data inserted into Redis")

        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_ehr_by_ehrid_with: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Post EHR by ehrid: ehr " + ehrid + " could not be created",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during post_ehr_by_ehrid_with: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_ehr_by_ehrid_with"
            )


@router.post("/{ehrid}/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}")
async def post_ehr_by_sid_sns_with(
    request: Request,
    subjectid: str,
    subjectnamespace: str,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_sid_sns_with")
    try:
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, post_ehr_by_sid_sns_ehrbase, post_ehr_by_sid_sns_ferroehr
        )(request, auth, url_base, ehrid, subjectid, subjectnamespace)
        ehrid = response["ehrid"]
        insertlogline(
            redis_client,
            "Post EHR by subjectid and subjectnamespace: ehr "
            + ehrid
            + " subjectid="
            + subjectid
            + " and subjectnamespace="
            + subjectnamespace
            + " posted successfully",
        )

        # Insert ehrid into redis list for fast retrieval
        redis_client.rpush("key_ehrs", ehrid)
        logger.debug("Data inserted into Redis")

        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_ehr_by_sid_sns_with: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post EHR by subjectid and subjectnamespace: EHR with ehrid={ehrid} subjectid={subjectid} and subjectnamespace={subjectnamespace} could not created",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during post_ehr_by_sid_sns_with: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_ehr_by_sid_sns_with"
            )


@router.post("/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}")
async def post_ehr_by_sid_sns_without(
    request: Request,
    subjectid: str,
    subjectnamespace: str,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_ehr_by_sid_sns_without")
    try:
        ehrid = ""
        url_base = session["url_base"]
        response = await select_backend(
            session, post_ehr_by_sid_sns_ehrbase, post_ehr_by_sid_sns_ferroehr
        )(request, auth, url_base, ehrid, subjectid, subjectnamespace)
        ehrid = response["ehrid"]
        insertlogline(
            redis_client,
            "Post EHR by subjectid and subjectnamespace: ehr "
            + ehrid
            + " subjectid="
            + subjectid
            + " and subjectnamespace="
            + subjectnamespace
            + " posted successfully",
        )

        # Insert ehrid into redis list for fast retrieval
        redis_client.rpush("key_ehrs", ehrid)
        logger.debug("Data inserted into Redis")

        return JSONResponse(content={"ehr": response["ehr"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_ehr_by_sid_sns_without: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Post EHR by subjectid and subjectnamespace: EHR with subjectid={subjectid} and subjectnamespace={subjectnamespace} could not be created",
            )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during post_ehr_by_sid_sns_without: {e}")
            raise HTTPException(
                status_code=500,
                detail="Server error during post_ehr_by_sid_sns_without",
            )


@router.get("/{ehrid}/vehrstatus")
async def get_ehrstatus_versioned(
    request: Request,
    ehrid: UUID,
    data: Optional[str] = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_versioned")
    option = 0
    try:
        if data == "":
            option = 5
        elif data == "versionedinfo":
            option = 1
        elif data == "versionedhistory":
            option = 2
        elif "::" in data:  # determine if data is a valid versionedId
            try:
                VersionedObjectId(data)
                option = 4
            except ValueError:
                pass
        else:  # determine if data is a valid date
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
        logger.debug(f"data={data}")
        logger.debug(f"option={option}")
        logger.debug(f"ehrid={ehrid}")
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, get_ehrstatus_versioned_ehrbase, get_ehrstatus_versioned_ferroehr
        )(request, auth, url_base, ehrid, data, option)
        if option == 1:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus versioned: info for ehrid="
                + ehrid
                + " retrieved successfully",
            )
        elif option == 2:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus versioned: history for ehrid="
                + ehrid
                + " retrieved successfully",
            )
        elif option == 3:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus versioned: ehrstatus for ehrid="
                + ehrid
                + " and date="
                + data
                + " retrieved successfully",
            )
        else:
            insertlogline(
                redis_client,
                "Get EHR ehrstatus versioned: ehrstatus for ehrid="
                + ehrid
                + " and versionedId="
                + data
                + " retrieved successfully",
            )
        return JSONResponse(
            content={"ehrstatus": response["ehrstatus"]}, status_code=200
        )
    except Exception as e:
        logger.error(f"An exception occurred during get_ehrstatus_versioned: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if option == 1:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus versioned: info for ehrid="
                    + ehrid
                    + " could not be retrieved",
                )
            elif option == 2:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus versioned: history for ehrid="
                    + ehrid
                    + " could not be retrieved",
                )
            elif option == 3:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus versioned: ehrstatus for ehrid="
                    + ehrid
                    + " and date="
                    + data
                    + " could not be retrieved",
                )
            elif option == 4:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus versioned: ehrstatus for ehrid="
                    + ehrid
                    + " and versionedId="
                    + data
                    + " could not be retrieved",
                )
            else:
                insertlogline(
                    redis_client,
                    "Get EHR ehrstatus versioned: It could not be retrieved",
                )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during get_ehrstatus_versioned: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehrstatus_versioned"
            )


@router.post("/{ehrid}/directory")
async def post_directory(
    request: Request,
    folder: DirectoryPost,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside post_directory")
    try:
        ehrid = str(ehrid)
        logger.debug(f"ehrid={ehrid}")
        folder = folder.directory
        logger.debug(f"folder={folder}")
        folderjson = json.loads(folder)
        folder = json.dumps(folderjson)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, post_directory_ehrbase, post_directory_ferroehr
        )(request, auth, url_base, ehrid, folder)
        insertlogline(
            redis_client,
            "Post EHR directory folder: Directory folder for ehr "
            + ehrid
            + " posted successfully",
        )

        return JSONResponse(content={"folder": response["json"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during post_directory: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Post EHR directory folder: Directory folder for ehr "
                + ehrid
                + " could not be inserted",
            )
            return JSONResponse(
                content={"folder": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during post_directory: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during post_directory"
            )


@router.put("/{ehrid}/directory")
async def put_directory(
    request: Request,
    data: DirectoryPut,
    ehrid: UUID,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_directory")
    try:
        ehrid = str(ehrid)
        logger.debug(f"ehrid={ehrid}")
        folder = data.directory
        logger.debug(f"folder={folder}")
        versionedid = str(data.directoryVersionedId)
        logger.debug(f"versionedid={versionedid}")
        folderjson = json.loads(folder)
        folder = json.dumps(folderjson)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    try:
        url_base = session["url_base"]
        response = await select_backend(
            session, put_directory_ehrbase, put_directory_ferroehr
        )(request, auth, url_base, ehrid, folder, versionedid)
        insertlogline(
            redis_client,
            "Put EHR directory folder: Directory folder for ehr "
            + ehrid
            + " updated successfully",
        )

        return JSONResponse(content={"folder": response["json"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during put_directory: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                "Put EHR directory folder: Directory folder for ehr"
                + ehrid
                + " could not be updated",
            )
            return JSONResponse(
                content={"folder": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during put_directory: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_directory"
            )


@router.get("/{ehrid}/directory")
async def get_directory(
    request: Request,
    ehrid: UUID,
    data: Optional[str] = Query(None),
    path: Optional[str] = Query(None),
    format: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus")
    option = 0
    logger.debug(f"dddddddata={data}")
    logger.debug(f"ddddddformat={format}")
    format = get_ehr_enum_value(format)
    try:
        if data == "" or data == None:
            option = 1
        elif "::" in data:  # determine if data is a valid versionedId
            try:
                VersionedObjectId(data)
                option = 3
            except ValueError:
                pass
        else:  # determine if data is a valid date
            try:
                datetime.fromisoformat(data)
                option = 2
            except ValueError:
                pass

        if option == 0:
            raise HTTPException(status_code=400)
    except Exception as e:
        raise HTTPException(status_code=400, detail="Invalid data")
    try:
        logger.debug(f"data={data}")
        logger.debug(f"option={option}")
        logger.debug(f"ehrid={ehrid}")
        logger.debug(f"path={path}")
        logger.debug(f"format={format}")
        ehrid = str(ehrid)
        url_base = session["url_base"]
        response = await select_backend(
            session, get_directory_ehrbase, get_directory_ferroehr
        )(request, auth, url_base, ehrid, data, path, option, format)
        if option == 1:
            insertlogline(
                redis_client,
                "Get EHR directory: Directory folder for ehrid="
                + ehrid
                + " retrieved successfully",
            )
        elif option == 2:
            insertlogline(
                redis_client,
                "Get EHR directory: Directory folder for ehrid="
                + ehrid
                + " and date="
                + data
                + " retrieved successfully",
            )
        else:
            insertlogline(
                redis_client,
                "Get EHR directory: Directory folder for ehrid="
                + ehrid
                + " and versionedId="
                + data
                + " retrieved successfully",
            )
        if format == "json":
            return JSONResponse(content={"folder": response["json"]}, status_code=200)
        elif format == "xml":
            return JSONResponse(content={"folder": response["xml"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_directory: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            if option == 1:
                insertlogline(
                    redis_client,
                    f"Get EHR directory: Directory folder for ehr {ehrid} could not be retrieved",
                )
            elif option == 2:
                insertlogline(
                    redis_client,
                    f"Get EHR directory: Directory folder for ehr {ehrid} and date {data} could not be retrieved",
                )
            elif option == 3:
                insertlogline(
                    redis_client,
                    f"Get EHR directory: Directory folder for ehr {ehrid} and versionedId {data} could not be retrieved",
                )
            else:
                insertlogline(
                    redis_client,
                    "Get EHR directory: Directory folder could not be retrieved",
                )
            return JSONResponse(content={"ehr": e.__dict__}, status_code=get_exception_status_code(e))
        else:
            print(f"An exception occurred during get_directory: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_directory"
            )


@router.delete("/{ehrid}/directory")
async def delete_directory(
    request: Request,
    ehrid: UUID,
    directoryversionedId: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_directory")
    try:
        directoryversionedId = directoryversionedId.replace("%3A", ":")
        VersionedObjectId(directoryversionedId)
    except Exception as e:
        logger.error(f"Invalid directoryversionedId: {directoryversionedId}")
        raise HTTPException(status_code=400, detail="Invalid directoryversionedId")
    try:
        logger.debug(f"data={directoryversionedId}")
        logger.debug(f"ehrid={ehrid}")
        ehrid = str(ehrid)
        version = str(directoryversionedId)
        url_base = session["url_base"]
        response = await select_backend(
            session, delete_directory_ehrbase, delete_directory_ferroehr
        )(request, auth, url_base, ehrid, version)
        insertlogline(
            redis_client,
            "Delete EHR directory: Directory folderfor ehrid="
            + ehrid
            + " versionedId="
            + str(directoryversionedId)
            + " deleted successfully",
        )

        return JSONResponse(content={"folder": response["json"]}, status_code=200)
    except Exception as e:
        logger.error(f"An exception occurred during get_directory: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete EHR directory: Directory folder for ehr {ehrid} versionedId {directoryversionedId} could not be deleted",
            )
            return JSONResponse(
                content={"folder": e.__dict__}, status_code=get_exception_status_code(e)
            )
        else:
            print(f"An exception occurred during delete_directory: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_directory"
            )


# ---------------------------------------------------------------------------
# EHR tags and ehr_status item tags. FerroEHR tags an EHR directly; EHRbase
# has no EHR-level endpoint, its Item Tag API targets COMPOSITION and
# EHR_STATUS, so only the ehr_status routes are dispatched to both backends.
# ---------------------------------------------------------------------------
def _require_ferroehr_tags(session: dict):
    if not is_ferroehr(session):
        raise HTTPException(
            status_code=400,
            detail=(
                "EHR-level tags are only supported on FerroEHR; on EHRbase "
                "tags belong to a composition or an ehr_status"
            ),
        )


@router.get("/{ehrid}/tags")
async def get_ehr_tags(
    request: Request,
    ehrid: UUID,
    tag_key: str = Query(None),
    tag_value: str = Query(None),
    tag_target_path: str = Query(None),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehr_tags")
    _require_ferroehr_tags(session)
    ehrid = str(ehrid)

    try:
        url_base = session["url_base"]
        response = await get_ehr_tags_ferroehr(
            request,
            auth,
            url_base,
            ehrid,
            tag_key or "",
            tag_value or "",
            tag_target_path or "",
        )
        insertlogline(
            redis_client,
            f"Get EHR tags: tags of EHR {ehrid} retrieved successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_ehr_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get EHR tags: tags of EHR {ehrid} could not be retrieved",
            )
            return JSONResponse(
                content={"tags": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_ehr_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehr_tags"
            )


@router.get("/{ehrid}/ehrstatus/tags")
async def get_ehrstatus_tags(
    request: Request,
    ehrid: UUID,
    statusid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside get_ehrstatus_tags")
    ehrid = str(ehrid)

    try:
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, get_ehrstatus_tags_ehrbase, get_ehrstatus_tags_ferroehr
        )(request, auth, tags_base, ehrid, statusid)
        insertlogline(
            redis_client,
            f"Get ehr_status tags: tags of ehr_status {statusid} retrieved successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during get_ehrstatus_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Get ehr_status tags: tags of ehr_status {statusid} could not be retrieved",
            )
            return JSONResponse(
                content={"tags": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during get_ehrstatus_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during get_ehrstatus_tags"
            )


@router.put("/{ehrid}/ehrstatus/tags")
async def put_ehrstatus_tags(
    request: Request,
    ehrid: UUID,
    statusid: str = Query(...),
    data: dict = None,
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside put_ehrstatus_tags")
    ehrid = str(ehrid)
    tags = (data or {}).get("tags", "")
    if not tags:
        raise HTTPException(status_code=400, detail="tags body is required")

    try:
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, put_ehrstatus_tags_ehrbase, put_ehrstatus_tags_ferroehr
        )(request, auth, tags_base, ehrid, statusid, tags)
        insertlogline(
            redis_client,
            f"Replace ehr_status tags: tags of ehr_status {statusid} replaced successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during put_ehrstatus_tags: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Replace ehr_status tags: tags of ehr_status {statusid} could not be replaced",
            )
            return JSONResponse(
                content={"tags": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during put_ehrstatus_tags: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during put_ehrstatus_tags"
            )


@router.delete("/{ehrid}/ehrstatus/tags/{tagkey}")
async def delete_ehrstatus_tag(
    request: Request,
    ehrid: UUID,
    tagkey: str,
    statusid: str = Query(...),
    redis_client: redis.StrictRedis = Depends(get_redis_client),
    session: dict = Depends(get_session_dep),
):
    auth = session["auth"]
    logger = get_logger(request)
    logger.debug("inside delete_ehrstatus_tag")
    ehrid = str(ehrid)

    try:
        tags_base = (
            session["url_base"] if is_ferroehr(session) else get_url_base_tags(session)
        )
        response = await select_backend(
            session, delete_ehrstatus_tag_ehrbase, delete_ehrstatus_tag_ferroehr
        )(request, auth, tags_base, ehrid, statusid, tagkey)
        insertlogline(
            redis_client,
            f"Delete ehr_status tag: tag {tagkey} of ehr_status {statusid} deleted successfully",
        )
        return {"tags": response["tags"]}
    except Exception as e:
        logger.error(f"An exception occurred during delete_ehrstatus_tag: {e}")
        if 400 <= get_exception_status_code(e) < 500:
            insertlogline(
                redis_client,
                f"Delete ehr_status tag: tag {tagkey} of ehr_status {statusid} could not be deleted",
            )
            return JSONResponse(
                content={"tags": e.__dict__},
                status_code=get_exception_status_code(e),
            )
        else:
            print(f"An exception occurred during delete_ehrstatus_tag: {e}")
            raise HTTPException(
                status_code=500, detail="Server error during delete_ehrstatus_tag"
            )
