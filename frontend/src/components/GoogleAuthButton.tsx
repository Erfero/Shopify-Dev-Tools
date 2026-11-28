"use client";

import { GoogleOAuthProvider, GoogleLogin, CredentialResponse } from "@react-oauth/google";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { postAuth } from "@/lib/api-fetch";
import { saveSession, updateActivity, nextPath, AuthResponse } from "@/lib/auth";

const GOOGLE_CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? "";

interface Props {
  onError?: (msg: string) => void;
  text?: "signin_with" | "signup_with" | "continue_with";
}

export function GoogleAuthButton({ onError, text = "signin_with" }: Props) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  if (!GOOGLE_CLIENT_ID) return null;

  async function handleSuccess(response: CredentialResponse) {
    if (!response.credential) return;
    setLoading(true);
    try {
      saveSession(await postAuth<AuthResponse>("google", { credential: response.credential }), true);
      updateActivity();
      router.replace(nextPath());
    } catch (err) {
      onError?.(err instanceof Error ? err.message : "Connexion Google échouée.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className={loading ? "opacity-50 pointer-events-none" : ""}>
      <GoogleOAuthProvider clientId={GOOGLE_CLIENT_ID}>
        <GoogleLogin
          onSuccess={handleSuccess}
          onError={() => onError?.("Connexion Google annulée ou échouée.")}
          text={text}
          shape="rectangular"
          theme="outline"
          size="large"
          width="100%"
        />
      </GoogleOAuthProvider>
    </div>
  );
}
