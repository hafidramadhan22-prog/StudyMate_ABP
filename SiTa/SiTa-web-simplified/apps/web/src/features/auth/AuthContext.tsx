import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { User, UserRole } from "../../shared/types/domain";
import { authService } from "./auth.service";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  loadError: string | null;
  signInAs: (role: UserRole) => Promise<User>;
  signInWithEmail: (email: string) => Promise<User>;
  signOut: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refreshSession = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      setUser(await authService.getCurrentUser());
    } catch (caught) {
      setUser(null);
      setLoadError(
        caught instanceof Error
          ? caught.message
          : "Sesi belum dapat diperiksa. Periksa koneksi lalu coba lagi.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    void authService
      .getCurrentUser()
      .then((currentUser) => {
        if (mounted) setUser(currentUser);
      })
      .catch((caught: unknown) => {
        if (mounted) {
          setUser(null);
          setLoadError(
            caught instanceof Error
              ? caught.message
              : "Sesi belum dapat diperiksa. Periksa koneksi lalu coba lagi.",
          );
        }
      })
      .finally(() => {
        if (mounted) {
          setLoading(false);
        }
      });
    return () => {
      mounted = false;
    };
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      loadError,
      signInAs: async (role) => {
        const signedIn = await authService.signInAs(role);
        setUser(signedIn);
        return signedIn;
      },
      signInWithEmail: async (email) => {
        const signedIn = await authService.signInWithEmail(email);
        setUser(signedIn);
        return signedIn;
      },
      signOut: async () => {
        await authService.signOut();
        setUser(null);
      },
      refreshSession,
    }),
    [user, loading, loadError, refreshSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth harus digunakan di dalam AuthProvider.");
  return context;
}
