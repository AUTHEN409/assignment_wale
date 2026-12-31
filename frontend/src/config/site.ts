import { env } from "@/lib/env";

export const siteConfig = {
  name: env.appName,
  tagline: "Academic services, built for the next generation.",
  description:
    "Indore-focused academic-support marketplace connecting students, verified writers, and administrators with manual payment verification.",
  links: {
    home: "/",
    login: "/login",
    register: "/register",
    client: "/client",
    vendor: "/vendor",
    admin: "/admin",
  },
} as const;
