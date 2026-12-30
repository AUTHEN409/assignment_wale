import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export interface ServiceArea {
  id: string;
  name: string;
  city: string;
  state: string;
  country: string;
  pin_codes: string[];
  pin_prefix: string | null;
  center_latitude: string | null;
  center_longitude: string | null;
  radius_km: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface NearbyWriterItem {
  vendor_id: string;
  display_name: string;
  headline: string | null;
  service_city: string | null;
  service_areas: string[];
  accepts_in_person: boolean;
  accepts_remote: boolean;
  is_verified: boolean;
  availability_label: "AVAILABLE" | "LIMITED_AVAILABILITY" | "CURRENTLY_UNAVAILABLE";
  can_accept_new_orders: boolean;
  approx_distance_km: number | null;
  subjects: string[];
}

export interface NearbyWritersResponse {
  active_cities: string[];
  radius_km_used: number | null;
  total: number;
  items: NearbyWriterItem[];
}

export interface ServiceAddressValidationResult {
  eligible: boolean;
  service_area_name: string | null;
  city: string;
  state: string;
  pin_code: string;
  message: string;
}

const baseOpts = () => ({ baseUrl: env.apiBaseUrl });

export async function listActiveServiceAreas(): Promise<ServiceArea[]> {
  return apiRequest<ServiceArea[]>("/service-areas/active", baseOpts());
}

export async function validateServiceAddress(payload: {
  address?: string;
  area?: string;
  city: string;
  state: string;
  pin_code: string;
  country?: string;
}): Promise<ServiceAddressValidationResult> {
  return apiRequest<ServiceAddressValidationResult>("/service-areas/validate", {
    ...baseOpts(),
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function discoverNearbyWriters(params: {
  lat?: number;
  lng?: number;
  area?: string;
  pin_code?: string;
  limit?: number;
}): Promise<NearbyWritersResponse> {
  const qs = new URLSearchParams();
  if (params.lat !== undefined) qs.set("lat", String(params.lat));
  if (params.lng !== undefined) qs.set("lng", String(params.lng));
  if (params.area?.trim()) qs.set("area", params.area.trim());
  if (params.pin_code?.trim()) qs.set("pin_code", params.pin_code.trim());
  if (params.limit) qs.set("limit", String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<NearbyWritersResponse>(`/writers/nearby${suffix}`, baseOpts());
}

export async function adminListServiceAreas(): Promise<ServiceArea[]> {
  return apiRequest<ServiceArea[]>("/admin/service-areas", baseOpts());
}

export async function adminUpdateServiceArea(
  areaId: string,
  payload: { is_active?: boolean; pin_prefix?: string; radius_km?: number; reason: string }
): Promise<ServiceArea> {
  return apiRequest<ServiceArea>(`/admin/service-areas/${areaId}`, {
    ...baseOpts(),
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
