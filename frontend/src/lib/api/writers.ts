import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type WriterSortOption =
  | "availability"
  | "recent"
  | "experience_desc"
  | "experience_asc"
  | "name_asc"
  | "name_desc";

export type WriterAvailabilityLabel =
  | "AVAILABLE"
  | "LIMITED_AVAILABILITY"
  | "CURRENTLY_UNAVAILABLE";

export interface PublicSubject {
  subject: string;
  category: string | null;
}

export interface PublicLanguage {
  language: string;
  proficiency: string;
}

export interface PublicEducation {
  qualification: string;
  degree_course: string;
  institution: string;
  field_of_study: string;
  start_year: number;
  completion_year: number | null;
  currently_studying: boolean;
}

export interface PublicPortfolioPreview {
  id: string;
  title: string;
  description: string | null;
  category: string | null;
  media_url: string | null;
}

export interface PublicSamplePreview {
  id: string;
  title: string;
  description: string | null;
  sample_type: "HANDWRITTEN" | "DIGITAL";
  language: string | null;
  subject: string | null;
  media_url: string | null;
  created_at: string;
}

export interface PublicAvailability {
  is_available: boolean;
  weekly_availability: Record<string, string>;
  preferred_working_hours: string | null;
  timezone: string | null;
  max_workload_preference: number | null;
}

export interface PublicWriterCard {
  vendor_id: string;
  display_name: string;
  photo_url: string | null;
  headline: string | null;
  bio_excerpt: string | null;
  education_summary: string | null;
  total_experience_years: number | null;
  subjects: PublicSubject[];
  languages: PublicLanguage[];
  work_preferences: string[];
  is_available: boolean;
  availability_label?: WriterAvailabilityLabel;
  can_accept_new_orders?: boolean;
  is_verified: boolean;
  verification_status: string;
  average_rating?: number | null;
  review_count?: number;
  portfolio_previews: PublicPortfolioPreview[];
  sample_previews: PublicSamplePreview[];
  joined_at: string;
}

export interface PublicWriterDetail {
  vendor_id: string;
  display_name: string;
  photo_url: string | null;
  headline: string | null;
  bio: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  total_experience_years: number | null;
  experience_description: string | null;
  work_history: string | null;
  is_verified: boolean;
  verification_status: string;
  availability_label?: WriterAvailabilityLabel;
  can_accept_new_orders?: boolean;
  average_rating?: number | null;
  review_count?: number;
  visible_sections: Record<string, boolean>;
  educations: PublicEducation[];
  subjects: PublicSubject[];
  languages: PublicLanguage[];
  work_preferences: string[];
  portfolio_items: PublicPortfolioPreview[];
  handwriting_samples: PublicSamplePreview[];
  digital_samples: PublicSamplePreview[];
  availability: PublicAvailability | null;
  joined_at: string;
}

export interface PublicWritersPage {
  items: PublicWriterCard[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface WriterFilterOptions {
  subjects: string[];
  languages: string[];
  work_types: string[];
  qualifications: string[];
  degrees: string[];
}

export interface WriterSearchQuery {
  search?: string;
  subject?: string;
  language?: string;
  work_type?: string;
  min_experience?: string;
  max_experience?: string;
  availability?: string;
  verified?: string;
  qualification?: string;
  degree_course?: string;
  sort?: WriterSortOption;
  page?: number;
  page_size?: number;
}

export interface VendorVisibilitySettings {
  is_publicly_visible: boolean;
  public_sections: Record<string, boolean>;
  portfolio_items: { id: string; title: string; visibility: "PRIVATE" | "PUBLIC" }[];
  samples: { id: string; title: string; sample_type: string; visibility: "PRIVATE" | "PUBLIC" }[];
}

export const SORT_OPTIONS: { value: WriterSortOption; label: string }[] = [
  { value: "recent", label: "Recently joined" },
  { value: "experience_desc", label: "Experience: highest first" },
  { value: "experience_asc", label: "Experience: lowest first" },
  { value: "name_asc", label: "Name: A-Z" },
  { value: "name_desc", label: "Name: Z-A" },
];

export const EXPERIENCE_RANGES: { label: string; min: string; max: string }[] = [
  { label: "Any experience", min: "", max: "" },
  { label: "0 – 1 year", min: "0", max: "1" },
  { label: "1 – 3 years", min: "1", max: "3" },
  { label: "3 – 5 years", min: "3", max: "5" },
  { label: "5+ years", min: "5", max: "" },
];

export function buildWriterQueryParams(query: WriterSearchQuery): string {
  const params = new URLSearchParams();
  const entries: [string, string | number | undefined][] = [
    ["search", query.search?.trim()],
    ["subject", query.subject?.trim()],
    ["language", query.language?.trim()],
    ["work_type", query.work_type?.trim()],
    ["min_experience", query.min_experience?.trim()],
    ["max_experience", query.max_experience?.trim()],
    ["availability", query.availability?.trim()],
    ["verified", query.verified?.trim()],
    ["qualification", query.qualification?.trim()],
    ["degree_course", query.degree_course?.trim()],
    ["sort", query.sort && query.sort !== "recent" ? query.sort : undefined],
    ["page", query.page && query.page > 1 ? query.page : undefined],
    ["page_size", query.page_size && query.page_size !== 12 ? query.page_size : undefined],
  ];

  for (const [key, value] of entries) {
    if (value !== undefined && value !== "") {
      params.set(key, String(value));
    }
  }
  return params.toString();
}

export function resolvePublicMediaUrl(relativeOrNull: string | null): string | null {
  if (!relativeOrNull) return null;
  if (relativeOrNull.startsWith("http://") || relativeOrNull.startsWith("https://")) {
    return relativeOrNull;
  }
  const origin = env.apiBaseUrl.replace(/\/api\/v1$/, "");
  return `${origin}${relativeOrNull}`;
}

export const writersApi = {
  list(query: WriterSearchQuery) {
    const qs = buildWriterQueryParams(query);
    return apiRequest<PublicWritersPage>(`/writers${qs ? `?${qs}` : ""}`, {
      baseUrl: env.apiBaseUrl,
    });
  },
  filters() {
    return apiRequest<WriterFilterOptions>("/writers/filters", {
      baseUrl: env.apiBaseUrl,
    });
  },
  detail(vendorId: string) {
    return apiRequest<PublicWriterDetail>(`/writers/${vendorId}`, {
      baseUrl: env.apiBaseUrl,
    });
  },
  getVisibility() {
    return apiRequest<VendorVisibilitySettings>("/vendor/profile/visibility", {
      baseUrl: env.apiBaseUrl,
    });
  },
  updateVisibility(payload: {
    is_publicly_visible?: boolean;
    public_sections?: Record<string, boolean>;
    portfolio_visibility?: { id: string; visibility: "PRIVATE" | "PUBLIC" }[];
    sample_visibility?: { id: string; visibility: "PRIVATE" | "PUBLIC" }[];
  }) {
    return apiRequest<VendorVisibilitySettings>("/vendor/profile/visibility", {
      baseUrl: env.apiBaseUrl,
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
};
