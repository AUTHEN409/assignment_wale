import Link from "next/link";
import { Sparkles } from "lucide-react";

import { siteConfig } from "@/config/site";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  href?: string;
  className?: string;
  showBadge?: boolean;
}

export function BrandLogo({ href = "/", className, showBadge = false }: BrandLogoProps) {
  const content = (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy-900 text-accent shadow-sm ring-1 ring-primary/40 dark:bg-primary dark:text-primary-foreground">
        <Sparkles className="h-4 w-4" aria-hidden="true" />
      </span>
      <span className="text-base font-extrabold tracking-tight text-foreground">
        {siteConfig.name}
      </span>
      {showBadge ? (
        <span className="rounded bg-accent px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-accent-foreground">
          v0.1
        </span>
      ) : null}
    </span>
  );

  if (!href) return content;

  return (
    <Link href={href} className="focus-ring rounded-md">
      {content}
    </Link>
  );
}
