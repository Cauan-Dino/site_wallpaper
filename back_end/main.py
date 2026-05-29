from fastapi import FastAPI,HTTPException,Depends
from routers.usuario import usuario_path 
from fastapi.staticfiles import StaticFiles
from routers.wallpapers import wallpaper_router
from auth_router import auth_router

app = FastAPI()
# Isso faz com que a pasta "static" fique acessível via URL
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.include_router(auth_router)
app.include_router(usuario_path)
app.include_router(wallpaper_router)
