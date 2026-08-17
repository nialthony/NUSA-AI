import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, errText } from "@/lib/api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState({ community: "Komunitas", village: "", default_rt: "09", default_rw: "04", google_login: false });

  useEffect(() => {
    // Older demo builds stored bearer tokens in localStorage. Remove them so
    // production sessions use the HttpOnly cookie issued by the API.
    localStorage.removeItem("nusa_token");
    api.get("/config").then(({ data }) => setConfig(data)).catch(() => {});
    api
      .get("/auth/me")
      .then(({ data }) => setUser(data))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener("nusa:session-expired", onExpired);
    return () => window.removeEventListener("nusa:session-expired", onExpired);
  }, []);

  const completeLogin = (data) => {
    setUser(data.user);
    return { ok: true, user: data.user };
  };

  const login = async (email, password) => {
    try {
      const { data } = await api.post("/auth/login", { email, password });
      return completeLogin(data);
    } catch (e) {
      return { ok: false, error: errText(e) };
    }
  };

  const loginWithGoogle = useCallback(async (credential) => {
    try {
      const { data } = await api.post("/auth/google", { credential });
      return completeLogin(data);
    } catch (e) {
      return { ok: false, error: errText(e) };
    }
  }, []);

  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      localStorage.removeItem("nusa_token");
      setUser(null);
    }
  };

  return (
    <AuthCtx.Provider value={{ user, loading, config, login, loginWithGoogle, logout }}>
      {children}
    </AuthCtx.Provider>
  );
}

export const useAuth = () => useContext(AuthCtx);

export const homeFor = (role) =>
  role === "admin" ? "/admin" : role === "superadmin" ? "/superadmin" : "/resident";
