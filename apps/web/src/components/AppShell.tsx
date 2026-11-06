import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import type { ModelsPayload } from "../types";
import { useSession } from "../hooks/use-session";

const baseNavigation = [
  { to: "/scan", label: "New scan" },
  { to: "/history", label: "History" },
  { to: "/settings", label: "Settings" },
];

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const session = useSession();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const models = useQuery({ queryKey: ["models"], queryFn: () => api<ModelsPayload>("/api/models") });
  const logout = useMutation({
    mutationFn: () => api<void>("/api/auth/logout", { method: "POST" }),
    onSuccess: () => { queryClient.clear(); navigate("/login", { replace: true }); },
  });
  const user = session.data!.user;
  const navigation = user.role === "ADMIN" ? [...baseNavigation, { to: "/users", label: "Users" }] : baseNavigation;
  const activeModel = models.data?.models.find((model) => model.selected);

  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-white focus:p-3">Skip to main content</a>
      <header className="border-b border-orange-100 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <NavLink to="/scan" className="mr-auto text-lg font-bold text-stone-900">AI Security Check</NavLink>
          <button type="button" className="rounded-md border border-orange-800 px-3 py-2 text-orange-900 md:hidden" aria-expanded={mobileOpen} aria-controls="primary-navigation" onClick={() => setMobileOpen(!mobileOpen)}>{mobileOpen ? "Close menu" : "Menu"}</button>
          <nav id="primary-navigation" aria-label="Primary navigation" className={`${mobileOpen ? "flex" : "hidden"} w-full flex-col gap-1 md:flex md:w-auto md:flex-row md:items-center`}>
            {navigation.map((item) => <NavLink key={item.to} to={item.to} onClick={() => setMobileOpen(false)} className={({ isActive }) => `rounded-md px-3 py-2 text-sm font-semibold ${isActive ? "bg-orange-800 text-white" : "text-stone-700 hover:bg-orange-50"}`}>{item.label}</NavLink>)}
            <span className="px-3 py-2 text-sm text-stone-700">{user.username} · {user.role === "ADMIN" ? "Admin" : "User"}</span>
            <button type="button" onClick={() => logout.mutate()} disabled={logout.isPending} className="rounded-md border border-orange-800 px-3 py-2 text-sm font-semibold text-orange-900">Sign out</button>
          </nav>
          {activeModel && <span className="hidden max-w-48 truncate text-xs text-stone-600 lg:block" title={activeModel.label}>Active: {activeModel.label}</span>}
        </div>
      </header>
      <main id="main-content" className="mx-auto w-full max-w-7xl flex-1 px-4 py-7 sm:px-6 lg:px-8 lg:py-9"><Outlet /></main>
      <footer className="border-t border-orange-100 px-4 py-5 text-sm text-stone-600"><div className="mx-auto max-w-7xl">AI Security Check</div></footer>
    </div>
  );
}
