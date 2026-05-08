import type { Product } from "../data/mock-data";

export interface ContextAnalysis {
  eventType: string;
  numberOfPeople: number | null;
  theme: string;
  relevantCategories: string[];
  budget: { min: number; max: number } | null;
  latencyMs?: number;
  source: "backend" | "fallback";
}

interface IASubcatalogItem {
  id: string;
  nombre: string;
  negocio?: string;
  tipo: "producto" | "servicio";
  cantidad?: number;
  razon?: string;
  precio_unitario?: number;
  precio_total?: number;
  calificacion?: number;
}

interface IASubcatalogo {
  nombre: string;
  presupuesto?: number;
  items: IASubcatalogItem[];
}

export interface IARecommendationResponse {
  prompt_original: string;
  evento: string | null;
  personas: number | null;
  presupuesto_total: number;
  latencia_ms: number;
  subcatalogos: IASubcatalogo[];
}

export interface ContextualRecommendationResult {
  analysis: ContextAnalysis;
  recommendations: Product[];
  raw: IARecommendationResponse;
}

const API_HOST = typeof window !== "undefined" ? window.location.hostname : "localhost";
const API_BASE_URL = import.meta.env.VITE_API_URL || `http://${API_HOST}:3000`;

const fallbackImage =
  "https://images.unsplash.com/photo-1511795409834-ef04bbd61622?auto=format&fit=crop&w=1080&q=80";

function normalizeProductId(id: string) {
  return id.replace(/^[PS]-/i, "");
}

function mapItemToProduct(item: IASubcatalogItem, subcatalogo: IASubcatalogo): Product {
  const unitPrice = Number(item.precio_unitario ?? item.precio_total ?? 0);
  const totalPrice = Number(item.precio_total ?? unitPrice);
  const quantity = Number(item.cantidad ?? 1);

  return {
    id: normalizeProductId(String(item.id)),
    name: item.nombre,
    description: item.razon || `Recomendado para ${subcatalogo.nombre}`,
    price: unitPrice || totalPrice,
    image: fallbackImage,
    images: [fallbackImage],
    category: subcatalogo.nombre,
    rating: Number(item.calificacion ?? 0),
    reviewCount: quantity,
    stock: item.tipo === "producto" ? Math.max(quantity, 1) : 1,
    sellerId: item.negocio || "ia",
    sellerName: item.negocio || "Proveedor sugerido",
    reviews: [],
    type: item.tipo,
    status: "Aprobado",
  };
}

function buildAnalysis(response: IARecommendationResponse): ContextAnalysis {
  const categories = response.subcatalogos.map((subcatalogo) => subcatalogo.nombre);
  const budgetMax = Number(response.presupuesto_total ?? 0);

  return {
    eventType: response.evento || "evento",
    numberOfPeople: response.personas ?? null,
    theme: "",
    relevantCategories: categories,
    budget: budgetMax > 0 ? { min: 0, max: budgetMax } : null,
    latencyMs: response.latencia_ms,
    source: "backend",
  };
}

class IAService {
  async getContextualRecommendations(prompt: string): Promise<ContextualRecommendationResult> {
    const response = await fetch(`${API_BASE_URL}/ia/sugerir`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ prompt }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data?.details || data?.error || "No se pudo consultar la IA");
    }

    const raw = data as IARecommendationResponse;
    const recommendations = raw.subcatalogos.flatMap((subcatalogo) =>
      subcatalogo.items.map((item) => mapItemToProduct(item, subcatalogo))
    );

    return {
      analysis: buildAnalysis(raw),
      recommendations,
      raw,
    };
  }
}

export const iaService = new IAService();
