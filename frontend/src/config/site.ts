import { env } from "@/lib/env";

export const siteConfig = {
  name: env.appName,
  tagline: "Academic services, built for the next generation.",
  description:
    "Phase 1 foundation for a youth-focused academic services marketplace connecting clients, verified vendors, and platform administrators.",
  links: {
    home: "/",
    login: "/login",
    register: "/register",
    client: "/client",
    vendor: "/vendor",
    admin: "/admin",
  },
} as const;
