/**
 * Thin API client for the Aigronomist backend.
 * Reads the access token from the next-auth session on the client side.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { token?: string } = {},
): Promise<T> {
  const { token, ...init } = options;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new ApiError(res.status, text);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// --- Types ---

export interface Farm {
  id: string;
  name: string;
  org_id: string;
  created_at: string;
}

export interface Field {
  id: string;
  name: string;
  farm_id: string;
  area_ha: number | null;
  crop_type: string | null;
  planting_date: string | null;
  created_at: string;
  geojson: GeoJSONPolygon | null;
}

export interface GeoJSONPolygon {
  type: "Polygon";
  coordinates: number[][][];
}

export interface FieldGeoJSON {
  type: "Feature";
  id: string;
  geometry: GeoJSONPolygon | null;
  properties: {
    name: string;
    crop_type: string | null;
    planting_date: string | null;
    area_ha: number | null;
  };
}

// --- Farm API ---

export const farmsApi = {
  list: (token: string) =>
    request<Farm[]>("/farms", { token }),

  create: (token: string, name: string) =>
    request<Farm>("/farms", {
      method: "POST",
      body: JSON.stringify({ name }),
      token,
    }),
};

// --- Field API ---

export const fieldsApi = {
  list: (token: string, farmId: string) =>
    request<Field[]>(`/farms/${farmId}/fields`, { token }),

  create: (
    token: string,
    farmId: string,
    data: {
      name: string;
      geojson?: GeoJSONPolygon;
      crop_type?: string;
      planting_date?: string;
    },
  ) =>
    request<Field>(`/farms/${farmId}/fields`, {
      method: "POST",
      body: JSON.stringify(data),
      token,
    }),

  getGeoJSON: (token: string, fieldId: string) =>
    request<FieldGeoJSON>(`/fields/${fieldId}/geojson`, { token }),

  update: (
    token: string,
    fieldId: string,
    data: Partial<{ name: string; crop_type: string; planting_date: string }>,
  ) =>
    request<Field>(`/fields/${fieldId}`, {
      method: "PUT",
      body: JSON.stringify(data),
      token,
    }),

  delete: (token: string, fieldId: string) =>
    request<void>(`/fields/${fieldId}`, { method: "DELETE", token }),
};

// --- Dashboard data types ---

export interface NdviObservation {
  date: string;
  ndvi_mean: number | null;
  ndvi_std: number | null;
  ndwi_mean: number | null;
  cloud_cover_pct: number | null;
}

export interface WeatherEntry {
  date: string;
  temp_max: number | null;
  temp_min: number | null;
  rainfall_mm: number | null;
  eto_mm: number | null;
  gdd: number | null;
  is_forecast: boolean;
}

export interface YieldPrediction {
  id: string;
  field_id: string;
  predicted_at: string;
  predicted_yield_t_ha: number | null;
  confidence_low: number | null;
  confidence_high: number | null;
  features_json: Record<string, number> | null;
}

export interface Prescription {
  id: string;
  field_id: string;
  created_at: string;
  content_md: string;
  model_used: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
}

export interface SoilProfile {
  field_id: string;
  ph_h2o: number | null;
  organic_carbon_g_kg: number | null;
  clay_pct: number | null;
  sand_pct: number | null;
  silt_pct: number | null;
  field_capacity_vol_pct: number | null;
}

// --- Dashboard API ---

export const dashboardApi = {
  getNdvi: (token: string, fieldId: string) =>
    request<NdviObservation[]>(`/fields/${fieldId}/ndvi`, { token }),

  getWeather: (token: string, fieldId: string) =>
    request<WeatherEntry[]>(`/fields/${fieldId}/weather`, { token }),

  getPredictions: (token: string, fieldId: string) =>
    request<YieldPrediction[]>(`/fields/${fieldId}/prediction`, { token }),

  getPrescriptions: (token: string, fieldId: string) =>
    request<Prescription[]>(`/fields/${fieldId}/prescriptions`, { token }),

  getSoil: (token: string, fieldId: string) =>
    request<SoilProfile>(`/fields/${fieldId}/soil`, { token }),

  triggerRefresh: (token: string, fieldId: string) =>
    request<{ task_id: string; status: string }>(`/fields/${fieldId}/satellite/refresh`, {
      method: "POST",
      token,
    }),

  triggerPrediction: (token: string, fieldId: string) =>
    request<{ task_id: string; status: string }>(`/fields/${fieldId}/prediction/run`, {
      method: "POST",
      token,
    }),

  triggerPrescription: (token: string, fieldId: string) =>
    request<{ task_id: string; status: string }>(`/fields/${fieldId}/prescriptions/generate`, {
      method: "POST",
      token,
    }),
};
