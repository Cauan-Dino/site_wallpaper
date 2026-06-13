from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from auth_router import auth_router
from routers.wallpapers import wallpaper_router
from routers.usuario import usuario_path
from auth_google import router

app = FastAPI()
# Isso faz com que a pasta "static" fique acessível via URL
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.include_router(auth_router)
app.include_router(usuario_path)
app.include_router(wallpaper_router)
app.include_router(router)
