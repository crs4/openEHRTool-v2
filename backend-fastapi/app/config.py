import os
import configparser

DEFAULT_HTTP_TIMEOUT_SECONDS = 20
# The frontend served by nginx behind Traefik has no port in its origin; the
# Vite dev server (frontend-vue/vite.config.js) listens on 5173, so its origin
# carries that port. Both must be listed: an origin that is not here is blocked
# by the browser, and the frontend then reports the backend as unreachable.
# 5173 is Vite's own default, chosen because the FerroEHR stacks publish their
# development identity issuer on 8180 and would take it first.
DEFAULT_CORS_ORIGINS = [
    "http://frontend.localhost",
    "http://frontend.localhost:5173",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


class Config:
    settingsfile = "configuration/openehrtool.cfg"


def get_secret_key():
    """Secret key for signing JWT tokens, taken from the SECRET_KEY env var.

    The server refuses to start without it: a hardcoded or predictable key
    would let anyone forge valid tokens.
    """
    secret_key = os.environ.get("SECRET_KEY", None)
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY environment variable is not set: refusing to start. "
            "Set a long random value (it signs the JWT auth tokens)."
        )
    return secret_key


def get_http_timeout_seconds():
    """Timeout, in seconds, for the requests sent to EHRBase."""
    raw = os.environ.get("HTTP_TIMEOUT_SECONDS", None)
    if raw is None:
        raw = read_server_option("http_timeout_seconds")
    if raw is None:
        return DEFAULT_HTTP_TIMEOUT_SECONDS
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(
            f"Invalid HTTP timeout value {raw!r}: it must be an integer number of seconds"
        )
    if value <= 0:
        raise RuntimeError(
            f"Invalid HTTP timeout value {raw!r}: it must be greater than zero"
        )
    return value


def get_cors_origins():
    """Origins allowed by CORS, comma separated in cfg or env."""
    raw = os.environ.get("CORS_ORIGINS", None)
    if raw is None:
        raw = read_server_option("cors_origins")
    if raw is None:
        return list(DEFAULT_CORS_ORIGINS)
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    if not origins:
        raise RuntimeError("CORS_ORIGINS is set but contains no valid origin")
    return origins


def read_server_option(option):
    """Optional [SERVER] option from the settings file, if present."""
    settingsfile = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), Config.settingsfile
    )
    if not os.path.exists(settingsfile):
        return None
    config = configparser.ConfigParser()
    config.read(settingsfile)
    return config.get("SERVER", option, fallback=None)


def get_config():
    settingsfile = Config.settingsfile
    # get vars from env
    env_varset = [
        os.environ.get("EHRBASESERVER_nodename", None),
        # os.environ.get("EHRBASESERVER_hostname", None),
        # os.environ.get("EHRBASESERVER_port", None),
        os.environ.get("REDISSERVER_hostname", None),
        os.environ.get("REDISSERVER_port", None),
    ]
    current_dir = os.path.dirname(os.path.abspath(__file__))
    settingsfile = os.path.join(current_dir, settingsfile)
    if os.path.exists(settingsfile):
        print(f"Reading settings from {settingsfile}")
        varset = readconfigfromfile(settingsfile)
        # build varset from environment variables
        # for i in [0, 1, 2, 3, 4]:
        for i in [0, 1, 2]:
            if env_varset[i] is None:
                env_varset[i] = varset[i]
    varset = tuple(env_varset)
    # nodename, hostname, port, redishostname, redisport = varset
    # return nodename, hostname, port, redishostname, redisport
    nodename, redishostname, redisport = varset
    return nodename, redishostname, redisport


def readconfigfromfile(filename):
    print("readconfigfromfile------------------------------")
    config = configparser.ConfigParser()
    config.read(filename)
    nodename = config.get("EHRBASESERVER", "nodename", fallback=None)
    # hostname = config["EHRBASESERVER"]["hostname"]
    # port = config["EHRBASESERVER"]["port"]
    redishostname = config.get("REDISSERVER", "hostname", fallback=None)
    redisport = config.get("REDISSERVER", "port", fallback=None)
    if redishostname is None or redisport is None:
        raise RuntimeError(
            f"Invalid settings file {filename}: [REDISSERVER] hostname and port are required"
        )
    # return nodename, hostname, port, redishostname, redisport
    return nodename, redishostname, redisport
