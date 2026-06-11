import clamd
from fastapi import HTTPException
import os

cd = clamd.ClamdNetworkSocket(host="clamav", port=3310)

def verificar_virus_path(caminho_arquivo: str):
    try:
        resultado = cd.scan(caminho_arquivo)
    except Exception:
        raise HTTPException(
            status_code=500, 
            detail="Antivírus indisponível"
            )

    if not resultado:
        raise HTTPException(
            status_code=500, 
            detail="Falha ao verificar vírus"
            )

    status, virus = list(resultado.values())[0]

    if status == "FOUND":
        os.remove(caminho_arquivo)
        raise HTTPException(
            status_code=400, 
            detail=f"Arquivo infectado: {virus}"
            )