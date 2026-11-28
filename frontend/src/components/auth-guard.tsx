"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { isAuthenticated, redirectToLogin, refreshSession } from "@/lib/auth";

const PUBLIC_PATHS = ["/login", "/register", "/splash", "/forgot-password", "/reset-password"];

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (PUBLIC_PATHS.includes(pathname)) {
      setReady(true);
      return;
    }
    if (!isAuthenticated()) {
      // Home page → show splash intro; other protected routes → login directly
      if (pathname === "/") router.replace("/splash");
      else redirectToLogin();
      return;
    }
    setReady(true);
    // Check with the server that the session is really accepted, and extend it.
    // Otherwise the user looks logged in while every generation is refused.
    refreshSession().then((valid) => { if (!valid) redirectToLogin(); });
  }, [pathname, router]);

  if (!ready) return null;
  return <>{children}</>;
}
