import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, errorMessages, onSignedOut, setCsrf } from "./api";
import type { Me, UserInfo } from "./types";

interface AuthValue {
  me: Me | null;
  user: UserInfo | null;
  failed: string;
  notice: string;
  apply: (payload: Partial<Me>) => void;
  refresh: () => void;
  logout: (reason?: string) => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider 밖에서 useAuth 를 썼습니다.");
  return value;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState("");
  const [notice, setNotice] = useState("");
  const lastActive = useRef(Date.now());

  const apply = useCallback((payload: Partial<Me>) => {
    setCsrf(payload.user ? (payload.csrf ?? "") : "");
    setNotice("");
    setMe((prev) => ({
      site_name: "",
      site_notice: "",
      require_2fa: false,
      public_site: false,
      allow_signup: false,
      public_apply: false,
      user: null,
      step: null,
      ...prev,
      ...payload,
    }));
    lastActive.current = Date.now();
  }, []);

  const refresh = useCallback(() => {
    setFailed("");
    api<Me>("/api/auth/me", { keepSession: true })
      .then(apply)
      .catch((e) => setFailed(errorMessages(e)[0]));
  }, [apply]);

  useEffect(refresh, [refresh]);

  const signOutLocally = useCallback((reason: string) => {
    setCsrf("");
    setMe((prev) => (prev ? { ...prev, user: null, step: null, csrf: undefined, todo: undefined } : prev));
    setNotice(reason);
  }, []);

  useEffect(() => {
    onSignedOut(() => signOutLocally("로그인이 만료되었습니다."));
    return () => onSignedOut(null);
  }, [signOutLocally]);

  const logout = useCallback(
    async (reason = "") => {
      try {
        await api("/api/auth/logout", { method: "POST", keepSession: true });
      } catch {
      }
      signOutLocally(reason);
    },
    [signOutLocally],
  );

  const signedIn = Boolean(me?.user);
  const idleMinutes = me?.idle_minutes ?? 30;
  useEffect(() => {
    if (!signedIn) return;
    const touch = () => {
      lastActive.current = Date.now();
    };
    const events = ["pointerdown", "keydown", "scroll"] as const;
    events.forEach((name) => window.addEventListener(name, touch, { passive: true }));
    const timer = setInterval(() => {
      if (Date.now() - lastActive.current > idleMinutes * 60_000) {
        void logout(`${idleMinutes}분간 사용하지 않아 로그아웃되었습니다.`);
      }
    }, 20_000);
    return () => {
      events.forEach((name) => window.removeEventListener(name, touch));
      clearInterval(timer);
    };
  }, [signedIn, idleMinutes, logout]);

  const value = useMemo(
    () => ({ me, user: me?.user ?? null, failed, notice, apply, refresh, logout }),
    [me, failed, notice, apply, refresh, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
