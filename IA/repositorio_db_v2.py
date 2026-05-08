import psycopg2
from psycopg2.extras import RealDictCursor
from models_V2 import ItemCatalogo, SugerenciaCantidad
from motor_prompt_V2 import RepositorioBase


class RepositorioPostgresV2(RepositorioBase):
    def __init__(self, db_config: dict):
        self.config = db_config

    def _get_connection(self):
        return psycopg2.connect(**self.config, cursor_factory=RealDictCursor)

    def buscar_items(
        self,
        nombres_categorias=None,
        palabras_clave=None,
        precio_max=None,
        presupuesto_max=None,
        rango_edad=None,
        incluir_servicios=True,
        embedding_prompt=None,
        limite=50,
        **_,
    ):
        palabras_clave = palabras_clave or []
        nombres_categorias = nombres_categorias or []
        if precio_max is None:
            precio_max = presupuesto_max

        items = []
        conn = self._get_connection()
        cur = conn.cursor()

        sql_prod = """
            SELECT p.id, p.nombre, p.precio, p.descripcion, p.calificacion,
                   n.nombre_comercial as nombre_negocio,
                   ARRAY_REMOVE(ARRAY_AGG(DISTINCT c.nombre_categoria), NULL) as cats
            FROM productos p
            JOIN negocios n ON p.id_negocio = n.id
            LEFT JOIN producto_categoria pc ON p.id = pc.id_producto
            LEFT JOIN categorias c ON pc.id_categoria = c.id
            WHERE p.esta_activo = TRUE
            GROUP BY p.id, n.nombre_comercial
            ORDER BY COALESCE(p.calificacion, 0) DESC, p.fecha_registro DESC
            LIMIT %s
        """

        sql_serv = """
            SELECT s.id, s.nombre, s.precio_base as precio, s.descripcion,
                   s.calificacion, s.duracion_minutos,
                   n.nombre_comercial as nombre_negocio,
                   ARRAY_REMOVE(ARRAY_AGG(DISTINCT c.nombre_categoria), NULL) as cats
            FROM servicios s
            JOIN negocios n ON s.id_negocio = n.id
            LEFT JOIN servicio_categoria sc ON s.id = sc.id_servicio
            LEFT JOIN categorias c ON sc.id_categoria = c.id
            WHERE s.esta_activo = TRUE
            GROUP BY s.id, n.nombre_comercial
            ORDER BY COALESCE(s.calificacion, 0) DESC, s.fecha_registro DESC
            LIMIT %s
        """

        try:
            cur.execute(sql_prod, (limite,))
            for row in cur.fetchall():
                items.append(
                    ItemCatalogo(
                        item_id=f"P-{row['id']}",
                        tipo="producto",
                        nombre=row["nombre"],
                        descripcion=row.get("descripcion") or "",
                        precio=float(row["precio"]),
                        calificacion=float(row.get("calificacion") or 0.0),
                        esta_activo=True,
                        categorias=row.get("cats") or [],
                        ids_categorias=[],
                        nombre_negocio=row["nombre_negocio"],
                        descuento_porcentaje=None,
                    )
                )

            if incluir_servicios:
                cur.execute(sql_serv, (limite,))
                for row in cur.fetchall():
                    items.append(
                        ItemCatalogo(
                            item_id=f"S-{row['id']}",
                            tipo="servicio",
                            nombre=row["nombre"],
                            descripcion=row.get("descripcion") or "",
                            precio=float(row["precio"]),
                            calificacion=float(row.get("calificacion") or 0.0),
                            esta_activo=True,
                            categorias=row.get("cats") or [],
                            ids_categorias=[],
                            nombre_negocio=row["nombre_negocio"],
                            descuento_porcentaje=None,
                            duracion_minutos=row.get("duracion_minutos"),
                        )
                    )

            return self._filtrar_items(items, nombres_categorias, palabras_clave, precio_max, limite)
        finally:
            cur.close()
            conn.close()

    def _filtrar_items(self, items, nombres_categorias, palabras_clave, precio_max, limite):
        cats_lower = [categoria.lower() for categoria in nombres_categorias]
        kws_lower = [palabra.lower() for palabra in palabras_clave]
        filtrados = []

        for item in items:
            if precio_max and item.precio_final > precio_max:
                continue

            categorias_texto = " ".join(item.categorias).lower()
            texto = item.texto_busqueda

            en_categoria = not cats_lower or any(
                categoria in categorias_texto or categoria in texto for categoria in cats_lower
            )
            tiene_palabra = not kws_lower or any(palabra in texto for palabra in kws_lower)

            if en_categoria or tiene_palabra:
                filtrados.append(item)

        return filtrados[:limite]

    def guardar_sugerencia(self, s: SugerenciaCantidad) -> bool:
        return True
