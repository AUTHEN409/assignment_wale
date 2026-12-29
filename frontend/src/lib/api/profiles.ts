import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type VendorStatus =
  | "DRAFT"
  | "INCOMPLETE"
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "VERIFIED"
  | "REJECTED"
  | "SUSPENDED";

export type WorkPreference =
  | "HANDWRITTEN_WORK"
  | "DIGITAL_TYPING"
  | "EDITING"
  | "FORMATTING"
  | "TUTORING"
  | "TRANSCRIPTION";

export type Proficiency = "BASIC" | "CONVERSATIONAL" | "FLUENT" | "NATIVE";
export type VisibilityScope = "PRIVATE" | "PUBLIC";
export type SampleType = "HANDWRITTEN" | "DIGITAL";

export interface CompletionSection {
  key: string;
  label: string;
  completed: boolean;
  href: string;
}

export interface ProfileCompletion {
  percentage: number;
  is_complete: boolean;
  sections: CompletionSection[];
  missing_sections: CompletionSection[];
}

export interface MediaFileResponse {
  id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  purpose: string;
  visibility: string;
  created_at: string;
}

export interface ClientProfile {
  id: string;
  user_id: string;
  display_name: string;
  photo_media_id: string | null;
  phone_number: string | null;
  preferred_language: string | null;
  preferred_communication_language: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  timezone: string | null;
  bio: string | null;
  completion_percentage: number;
  is_complete: boolean;
  created_at: string;
  updated_at: string;
}

export interface VendorEducation {
  id: string;
  vendor_profile_id: string;
  qualification: string;
  degree_course: string;
  institution: string;
  field_of_study: string;
  start_year: number;
  completion_year: number | null;
  currently_studying: boolean;
  created_at: string;
  updated_at: string;
}

export interface VendorSubject {
  id: string;
  subject: string;
  category: string | null;
}

export interface VendorLanguage {
  id: string;
  language: string;
  proficiency: Proficiency;
}

export interface VendorPortfolioItem {
  id: string;
  title: string;
  description: string | null;
  category: string | null;
  media_file_id: string | null;
  visibility: VisibilityScope;
  created_at: string;
  updated_at: string;
}

export interface VendorSample {
  id: string;
  title: string;
  description: string | null;
  sample_type: SampleType;
  language: string | null;
  subject: string | null;
  media_file_id: string | null;
  visibility: VisibilityScope;
  created_at: string;
}

export interface VendorAvailability {
  is_available: boolean;
  weekly_availability: Record<string, string>;
  preferred_working_hours: string | null;
  timezone: string | null;
  max_workload_preference: number | null;
}

export interface VendorVerificationLog {
  id: string;
  reviewer_user_id: string | null;
  action: string;
  previous_status: string;
  new_status: string;
  reason: string | null;
  created_at: string;
}

export interface VendorProfile {
  id: string;
  user_id: string;
  display_name: string;
  photo_media_id: string | null;
  headline: string | null;
  bio: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  preferred_language: string | null;
  total_experience_years: number | null;
  experience_description: string | null;
  work_history: string | null;
  work_preferences: WorkPreference[];
  is_available: boolean;
  weekly_availability: Record<string, string>;
  preferred_working_hours: string | null;
  timezone: string | null;
  max_workload_preference: number | null;
  status: VendorStatus;
  rejection_reason: string | null;
  submitted_at: string | null;
  verified_at: string | null;
  suspended_at: string | null;
  completion_percentage: number;
  is_complete: boolean;
  educations: VendorEducation[];
  subjects: VendorSubject[];
  languages: VendorLanguage[];
  portfolio_items: VendorPortfolioItem[];
  samples: VendorSample[];
  created_at: string;
  updated_at: string;
}

export interface VendorVerificationStatus {
  status: VendorStatus;
  rejection_reason: string | null;
  submitted_at: string | null;
  verified_at: string | null;
  suspended_at: string | null;
  completion_percentage: number;
  is_complete: boolean;
  logs: VendorVerificationLog[];
}

export const CONFIGURABLE_SUBJECTS = [
  "Mathematics",
  "Physics",
  "Chemistry",
  "Biology",
  "Computer Science",
  "English",
  "Hindi",
  "Economics",
  "Business Studies",
] as const;

export const WORK_PREFERENCE_OPTIONS: { value: WorkPreference; label: string }[] = [
  { value: "HANDWRITTEN_WORK", label: "Handwritten work" },
  { value: "DIGITAL_TYPING", label: "Digital typing" },
  { value: "EDITING", label: "Editing" },
  { value: "FORMATTING", label: "Formatting" },
  { value: "TUTORING", label: "Tutoring" },
  { value: "TRANSCRIPTION", label: "Transcription" },
];

export function getMediaContentUrl(mediaId: string): string {
  return `${env.apiBaseUrl}/media/${mediaId}/content`;
}

export const clientProfileApi = {
  get: () => apiRequest<ClientProfile>("/client/profile", { baseUrl: env.apiBaseUrl }),
  create: (payload: Partial<ClientProfile> & { display_name: string }) =>
    apiRequest<ClientProfile>("/client/profile", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (payload: Partial<ClientProfile>) =>
    apiRequest<ClientProfile>("/client/profile", {
      baseUrl: env.apiBaseUrl,
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  completion: () =>
    apiRequest<ProfileCompletion>("/client/profile/completion", { baseUrl: env.apiBaseUrl }),
  uploadPhoto: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiRequest<ClientProfile>("/client/profile/photo", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: form,
    });
  },
  removePhoto: () =>
    apiRequest<ClientProfile>("/client/profile/photo", {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
};

export const mediaApi = {
  upload: (file: File, purpose: "PROFILE_PHOTO" | "PORTFOLIO" | "SAMPLE", visibility: VisibilityScope = "PRIVATE") => {
    const form = new FormData();
    form.append("file", file);
    form.append("purpose", purpose);
    form.append("visibility", visibility);
    return apiRequest<MediaFileResponse>("/media/upload", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: form,
    });
  },
};

export const vendorProfileApi = {
  get: () => apiRequest<VendorProfile>("/vendor/profile", { baseUrl: env.apiBaseUrl }),
  create: (payload: Record<string, unknown>) =>
    apiRequest<VendorProfile>("/vendor/profile", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (payload: Record<string, unknown>) =>
    apiRequest<VendorProfile>("/vendor/profile", {
      baseUrl: env.apiBaseUrl,
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  completion: () =>
    apiRequest<ProfileCompletion>("/vendor/profile/completion", { baseUrl: env.apiBaseUrl }),
  uploadPhoto: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiRequest<VendorProfile>("/vendor/profile/photo", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: form,
    });
  },
  removePhoto: () =>
    apiRequest<VendorProfile>("/vendor/profile/photo", {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
  submitVerification: () =>
    apiRequest<VendorVerificationStatus>("/vendor/profile/submit-verification", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
    }),
  verificationStatus: () =>
    apiRequest<VendorVerificationStatus>("/vendor/profile/verification-status", {
      baseUrl: env.apiBaseUrl,
    }),
  replaceSubjects: (subjects: { subject: string; category?: string | null }[]) =>
    apiRequest<VendorSubject[]>("/vendor/profile/subjects", {
      baseUrl: env.apiBaseUrl,
      method: "PUT",
      body: JSON.stringify({ subjects }),
    }),
  replaceLanguages: (languages: { language: string; proficiency: Proficiency }[]) =>
    apiRequest<VendorLanguage[]>("/vendor/profile/languages", {
      baseUrl: env.apiBaseUrl,
      method: "PUT",
      body: JSON.stringify({ languages }),
    }),
  listEducation: () =>
    apiRequest<VendorEducation[]>("/vendor/profile/education", { baseUrl: env.apiBaseUrl }),
  createEducation: (payload: Omit<VendorEducation, "id" | "vendor_profile_id" | "created_at" | "updated_at">) =>
    apiRequest<VendorEducation>("/vendor/profile/education", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteEducation: (id: string) =>
    apiRequest<void>(`/vendor/profile/education/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
  listPortfolio: () =>
    apiRequest<VendorPortfolioItem[]>("/vendor/profile/portfolio", { baseUrl: env.apiBaseUrl }),
  createPortfolio: (payload: {
    title: string;
    description?: string | null;
    category?: string | null;
    media_file_id?: string | null;
    visibility: VisibilityScope;
  }) =>
    apiRequest<VendorPortfolioItem>("/vendor/profile/portfolio", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePortfolio: (id: string, payload: Partial<{ visibility: VisibilityScope; title: string }>) =>
    apiRequest<VendorPortfolioItem>(`/vendor/profile/portfolio/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deletePortfolio: (id: string) =>
    apiRequest<void>(`/vendor/profile/portfolio/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
  listSamples: () =>
    apiRequest<VendorSample[]>("/vendor/profile/samples", { baseUrl: env.apiBaseUrl }),
  createSample: (payload: {
    title: string;
    description?: string | null;
    sample_type: SampleType;
    language?: string | null;
    subject?: string | null;
    media_file_id?: string | null;
    visibility: VisibilityScope;
  }) =>
    apiRequest<VendorSample>("/vendor/profile/samples", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSample: (id: string) =>
    apiRequest<void>(`/vendor/profile/samples/${id}`, {
      baseUrl: env.apiBaseUrl,
      method: "DELETE",
    }),
  getAvailability: () =>
    apiRequest<VendorAvailability>("/vendor/profile/availability", { baseUrl: env.apiBaseUrl }),
  updateAvailability: (payload: VendorAvailability) =>
    apiRequest<VendorAvailability>("/vendor/profile/availability", {
      baseUrl: env.apiBaseUrl,
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
