"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { authApi } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";
import { Button } from "@/components/ui/button";

interface GoogleSignInButtonProps {
  onError: (message: string) => void;
  disabled?: boolean;
}

export function GoogleSignInButton({ onError, disabled }: GoogleSignInButtonProps) {
  const [loading, setLoading] = React.useState(false);

  const handleClick = async () => {
    setLoading(true);
    try {
      const { authorization_url } = await authApi.startGoogleOAuth();
      window.location.href = authorization_url;
    } catch (error) {
      if (error instanceof ApiClientError) {
        onError(error.message);
      } else {
        onError("Unable to start Google sign-in right now.");
      }
      setLoading(false);
    }
  };

  return (
    <Button
      type="button"
      variant="outline"
      className="w-full"
      onClick={() => void handleClick()}
      disabled={disabled || loading}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
      ) : (
        <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
          <path
            fill="currentColor"
            d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27 3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12c0 5.05 4.13 10 10.22 10 5.35 0 9.25-3.67 9.25-9.09 0-1.15-.15-1.81-.15-1.81Z"
          />
        </svg>
      )}
      Continue with Google
    </Button>
  );
}
