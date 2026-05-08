from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from motor_prompt_V2 import MotorPromptV2
from repositorio_db_v2 import RepositorioPostgresV2
import os
import uvicorn

app = FastAPI(title="Bridge IA Marketplace - Producción")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": os.getenv("DB_NAME", "senora_chela"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "hola"),
    "port": int(os.getenv("DB_PORT", "5432")),
}

repositorio_real = RepositorioPostgresV2(DB_CONFIG)
motor = MotorPromptV2(repositorio_real)

class PromptRequest(BaseModel):
    prompt: str

@app.post("/procesar")
async def procesar(request: PromptRequest):
    try:
        resultado = motor.procesar_prompt(request.prompt)
        
        return {
            "prompt_original": resultado.prompt_original,
            "evento": resultado.tipo_evento,
            "personas": resultado.personas,
            "presupuesto_total": resultado.presupuesto_total_estimado,
            "latencia_ms": resultado.latencia_ms,
            "subcatalogos": [
                {
                    "nombre": sc.nombre,
                    "presupuesto": sc.presupuesto_seccion,
                    "items": [
                        {
                            "id": i.item_id,
                            "nombre": i.nombre,
                            "negocio": i.nombre_negocio,
                            "tipo": i.tipo,
                            "cantidad": i.cantidad_sugerida,
                            "razon": i.razon_cantidad,
                            "precio_unitario": i.precio_final,
                            "precio_total": i.precio_total,
                            "calificacion": i.calificacion
                        } for i in sc.items
                    ]
                } for sc in resultado.subcatalogos
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en el motor de IA: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
