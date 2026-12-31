import { create } from 'zustand';
import { cloudpilotApi, LoginResponse } from '@/services/cloudpilotApi';
import { getAccessToken } from '@/services/api';

interface AuthUser {
  id: number;
  email: string;
  role: string;
}

interface AuthState {
  user: AuthUser | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isBootstrapping: boolean;
  loginLoading: boolean;
  csrfToken: string | null;
  login: (email: string, password: string) => Promise<boolean>;
  loginAsGuest: () => Promise<boolean>;
  initializeAuth: () => Promise<void>;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => {
  const signIn = async (requestTokens: () => Promise<LoginResponse>) => {
    set({ loginLoading: true });
    try {
      const tokens = await requestTokens();
      const user = await cloudpilotApi.me();
      set({ user, isAuthenticated: true, accessToken: tokens.access_token, csrfToken: tokens.csrf_token });
      return true;
    } catch {
      set({ accessToken: null, csrfToken: null, isAuthenticated: false, user: null });
      return false;
    } finally {
      set({ loginLoading: false });
    }
  };

  return {
    user: null,
    accessToken: null,
    isAuthenticated: false,
    isBootstrapping: true,
    loginLoading: false,
    csrfToken: null,
    login: (email, password) => signIn(() => cloudpilotApi.login(email, password)),
    loginAsGuest: () => signIn(() => cloudpilotApi.loginAsGuest()),
    initializeAuth: async () => {
      try {
        if (!getAccessToken()) {
          const refreshResponse = await cloudpilotApi.refresh();
          set({ csrfToken: refreshResponse.csrf_token, accessToken: refreshResponse.access_token });
        }
        const user = await cloudpilotApi.me();
        set((state) => ({
          user,
          isAuthenticated: true,
          isBootstrapping: false,
          accessToken: state.accessToken,
          csrfToken: state.csrfToken,
        }));
      } catch {
        cloudpilotApi.logoutLocal();
        set({ user: null, isAuthenticated: false, isBootstrapping: false, accessToken: null, csrfToken: null });
      }
    },
    logout: () => {
      void cloudpilotApi.logout();
      set({ user: null, isAuthenticated: false, isBootstrapping: false, accessToken: null, csrfToken: null });
    },
  };
});
