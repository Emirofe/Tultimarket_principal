import math
import time
import requests
import os
from typing import Optional
from datetime import datetime

# Asumiendo que estos son tus archivos de modelos y extractor
from models_V2 import ItemSugerido, RespuestaPrompt
from repositorio_db_v2 import RepositorioPostgresV2
from motor_prompt_V2 import MotorPromptV2, REGLAS_CANTIDAD

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": os.getenv("DB_NAME", "senora_chela"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "hola"),
    "port": int(os.getenv("DB_PORT", "5432")),
}

class MotorReal(MotorPromptV2):
    def __init__(self, repositorio):
        super().__init__(repositorio)

    def _generar_vector_usuario(self, prompt: str) -> Optional[list[float]]:
        """Llama a Ollama para obtener el embedding del prompt."""
        url = "http://localhost:11434/api/embeddings"
        try:
            response = requests.post(url, json={
                "model": "nomic-embed-text", 
                "prompt": prompt
            }, timeout=5)
            response.raise_for_status()
            return response.json()["embedding"]
        except Exception as e:
            print(f"   [!] Error en Ollama: {e}")
            return None

    def procesar_prompt_real(self, prompt: str) -> Optional[RespuestaPrompt]:
        t0 = time.time()
        
        # 1. Extraer entidades (Personas, tipo de evento, etc.)
        entidades = self.extractor.extraer(prompt)
        personas = entidades.personas_efectivas
        
        # 2. Obtener el vector del prompt
        vector = self._generar_vector_usuario(prompt)
        
        # 3. Búsqueda Vectorial en Postgres
        candidatos = self.repo.buscar_items(
            nombres_categorias=[], 
            palabras_clave=[],
            precio_max=entidades.presupuesto_max,
            incluir_servicios=True,
            embedding_prompt=vector, 
            limite=20
        )

        if not candidatos:
            print("   [!] No se encontraron productos similares en la base de datos.")
            return None

        # 4. Scoring y Cálculo de Cantidades
        items_sugeridos = []
        for item in candidatos:

            score = self._score_relevancia(item, entidades)
            cantidad, razon = self._calcular_cantidad(item, personas)
            precio_total = round(item.precio_final * cantidad, 2)
            
            items_sugeridos.append(ItemSugerido(
                item_id=item.item_id,
                tipo=item.tipo,
                nombre=item.nombre,
                categoria_principal=item.categorias[0] if item.categorias else "General",
                precio_unitario=item.precio,
                precio_final=item.precio_final,
                cantidad_sugerida=cantidad,
                precio_total=precio_total,
                razon_cantidad=razon,
                score_relevancia=round(score, 4),
                etiqueta=self._generar_etiqueta(item, entidades, score),
                nombre_negocio=item.nombre_negocio,
                calificacion=item.calificacion,
                descuento_porcentaje=item.descuento_porcentaje or 0.0,
                duracion_minutos=getattr(item, 'duracion_minutos', None) 
            ))

        # 5. Agrupar por subcatálogos y armar respuesta
        subcatalogos = self._agrupar_subcatalogos(items_sugeridos)
        presupuesto_total = round(sum(sc.presupuesto_seccion for sc in subcatalogos), 2)
        
        return RespuestaPrompt(
            prompt_original=prompt,
            subcatalogos=subcatalogos,
            presupuesto_total_estimado=presupuesto_total,
            total_items=len(items_sugeridos),
            personas=personas,
            tipo_evento=entidades.tipo_evento,
            tematica=entidades.tematica,
            latencia_ms=round((time.time() - t0) * 1000, 2),
            generated_at=datetime.now().isoformat()
        )

# --- SCRIPT DE EJECUCIÓN ---

if __name__ == "__main__":
    repo = RepositorioPostgresV2(DB_CONFIG)
    motor = MotorReal(repo)

    prompt_input = "boda para 200 personas"
    res = motor.procesar_prompt_real(prompt_input)

    if res:
        print("\n" + "="*90)
        print(f" REPORTES DE EVENTO: {res.prompt_original.upper()}")
        print("="*90)
        print(f" PAX: {res.personas} | EVENTO: {res.tipo_evento} | LATENCIA: {res.latencia_ms}ms")
        print("-" * 90)

        for sub in res.subcatalogos:
            if not sub.items: continue
            
            print(f"\n >> {sub.nombre.upper():<30} | Subtotal: ${sub.presupuesto_seccion:,.2f}")
            print(f" {'Cant':<5} | {'Producto':<40} | {'P. Unit':<12} | {'Total':<12}")
            print("-" * 85)
            
            for it in sub.items:
                nombre = (it.nombre[:37] + '..') if len(it.nombre) > 40 else it.nombre
                print(f" {it.cantidad_sugerida:<5} | {nombre:<40} | ${it.precio_final:<11,.2f} | ${it.precio_total:<11,.2f}")
                print(f"       └─ Motivo: {it.razon_cantidad}")

        print("\n" + "="*90)
        print(f" PRESUPUESTO TOTAL ESTIMADO: ${res.presupuesto_total_estimado:,.2f} MXN")
        print("="*90)
