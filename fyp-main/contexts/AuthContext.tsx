"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { usePathname, useRouter } from "next/navigation";

export type AuthUser = {
  name?: string;
  email: string;
  sessionToken?: string;
  onboardingRequired?: boolean;
  /** false until the emailed link is opened; accounts older than verification have no value. */
  emailVerified?: boolean;
  firstName?: string;
  lastName?: string;
  [key: string]: unknown;
};

type AuthContextValue = {
  user: AuthUser | null;
  isLoggedIn: boolean;
  setUser: (user: AuthUser | null) => void;
  logout: () => void;
  isLoading: boolean;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const STORAGE_KEY = "teachus_user";
const AUTH_SYNC_EVENT = "teachus:auth-sync";
const useIsomorphicLayoutEffect = typeof window !== "undefined" ? useLayoutEffect : useEffect;

function readStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUserState] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  /** Raw localStorage value last applied to `user`; avoids new object identity on focus/tab switch when nothing changed. */
  const lastSyncedUserRawRef = useRef<string | null | undefined>(undefined);

  const syncFromStorage = useCallback(() => {
    if (typeof window === "undefined") return;
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw === lastSyncedUserRawRef.current) return;
    lastSyncedUserRawRef.current = raw;
    setUserState(readStoredUser());
  }, []);

  // Hydrate auth state before paint on client to avoid logged-out flicker on navigation.
  useIsomorphicLayoutEffect(() => {
    syncFromStorage();
    setIsLoading(false);
  }, [syncFromStorage]);

  const setUser = useCallback((u: AuthUser | null) => {
    if (u) {
      const raw = JSON.stringify(u);
      localStorage.setItem(STORAGE_KEY, raw);
      lastSyncedUserRawRef.current = raw;
    } else {
      localStorage.removeItem(STORAGE_KEY);
      lastSyncedUserRawRef.current = null;
    }
    setUserState(u);
    window.dispatchEvent(new Event(AUTH_SYNC_EVENT));
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    lastSyncedUserRawRef.current = null;
    setUserState(null);
    window.dispatchEvent(new Event(AUTH_SYNC_EVENT));
  }, []);

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) syncFromStorage();
    };
    const onAuthSync = () => syncFromStorage();
    const onVisibility = () => {
      if (document.visibilityState === "visible") syncFromStorage();
    };
    const onFocus = () => syncFromStorage();
    const onPageShow = () => syncFromStorage();

    window.addEventListener("storage", onStorage);
    window.addEventListener(AUTH_SYNC_EVENT, onAuthSync);
    window.addEventListener("focus", onFocus);
    window.addEventListener("pageshow", onPageShow);
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener(AUTH_SYNC_EVENT, onAuthSync);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("pageshow", onPageShow);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [syncFromStorage]);

  const redirectToOnboarding = Boolean(user?.sessionToken && user.onboardingRequired && pathname !== "/onboarding");
  useEffect(() => {
    if (redirectToOnboarding) router.replace("/onboarding");
  }, [redirectToOnboarding, router]);

  const value: AuthContextValue = {
    user,
    isLoggedIn: !!user,
    setUser,
    logout,
    isLoading,
  };

  return (
    <AuthContext.Provider value={value}>{redirectToOnboarding ? null : children}</AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}

/** Display name for navbar (supports both login API shape and register/dashboard shape) */
export function getDisplayName(user: AuthUser): string {
  if (user.name) return user.name;
  if (user.firstName && user.lastName) return `${user.firstName} ${user.lastName}`.trim();
  if (user.firstName) return user.firstName;
  return user.email || "User";
}
