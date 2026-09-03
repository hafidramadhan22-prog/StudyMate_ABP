import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { App } from "../app/App";
import { AuthProvider } from "../features/auth/AuthContext";
import { mockAccounts } from "../mocks/fixtures";
import { MOCK_SESSION_KEY } from "../features/auth/auth.service";
import type { UserRole } from "../shared/types/domain";

export function renderApp(path: string, role?: UserRole, state?: unknown) {
  if (role) {
    const user = mockAccounts.find((account) => account.role === role);
    if (!user) throw new Error(`Akun mock ${role} tidak tersedia.`);
    window.localStorage.setItem(MOCK_SESSION_KEY, JSON.stringify(user));
  }
  return render(
    <MemoryRouter
      initialEntries={[state === undefined ? path : { pathname: path, state }]}
    >
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}
