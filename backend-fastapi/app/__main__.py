import uvicorn

if __name__ == "__main__":
    # factory=True: uvicorn (and --reload) builds the app itself via create_app;
    # calling create_app() here too would read config and connect Redis twice.
    uvicorn.run(
        "app.app_factory:create_app",
        host="0.0.0.0",
        port=5000,
        lifespan="on",
        reload=True,
        factory=True,
    )
