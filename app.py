import os
from fastapi import FastAPI, Response

app = FastAPI()
version = os.environ["VERSION"]


@app.get("/")
def index():
    return Response(version, media_type="text/plain")
