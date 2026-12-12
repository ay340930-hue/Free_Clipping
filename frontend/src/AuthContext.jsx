
import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import { API_BASE } from "./config";

const DEVICE_ID_KEY = "freeclipping_device_id";

function getDeviceId() {
  try {
    let deviceId = window.localStorage.getItem(DEVICE_ID_KEY);
    if (!deviceId) {
      if (typeof window.crypto?.randomUUID === "function") {
        deviceId = window.crypto.randomUUID();
      } else {
        deviceId = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
      }
      window.localStorage.setItem(DEVICE_ID_KEY, deviceId);
    }
    return deviceId;
  } catch {
    return undefined;
  }
}

const AuthContext = createContext(null);

async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail ||
      data.message ||
      data.error ||
      `Request failed (${response.status})`
    );
  }

  return data;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // Check whether the user is already logged in
  async function checkAuth() {
    try {
      const data = await apiRequest("/api/auth/me");
      setUser(data.user || null);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    checkAuth();
  }, []);

  // Login
  async function login(email, password) {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        device_id: getDeviceId(),
      }),
    });

    // Use login response or verify session through /me
    if (data.user) {
      setUser(data.user);
    } else {
      const profile = await apiRequest("/api/auth/me");
      setUser(profile.user || null);
    }

    return data;
  }

  // Register
  async function register(name, email, password) {
    await apiRequest("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        name,
        email,
        password,
        device_id: getDeviceId(),
      }),
    });

    // Automatically log in after registration
    return login(email, password);
  }

  // Logout
  async function logout() {
    await apiRequest("/api/auth/logout", {
      method: "POST",
    });

    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        logout,
        checkAuth,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used inside AuthProvider"
    );
  }

  return context;
}
