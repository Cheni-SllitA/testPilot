import { useNavigate } from "react-router-dom";
import { logoutUser } from "../../services/authService";
import { ThemeToggle } from "../../context/ThemeContext";

export default function Navbar() {
  const navigate = useNavigate();

  const handleLogout = () => {
    logoutUser();
    navigate("/login");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/70 dark:border-white/5 bg-white/70 dark:bg-slate-950/70 glass">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3.5">
        <div className="flex items-center gap-3">
          {/* Brand mark */}
          <div className="brand-gradient flex h-10 w-10 items-center justify-center rounded-xl shadow-lg shadow-indigo-500/30">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="white"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-5 w-5"
            >
              <path d="M22 2 11 13" />
              <path d="M22 2 15 22l-4-9-9-4 20-7Z" />
            </svg>
          </div>

          <div>
            <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              TestPilot
            </h1>
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
              AI-powered browser testing
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <ThemeToggle />
          <button
            onClick={handleLogout}
            className="rounded-xl border border-slate-200 dark:border-white/10 bg-white/60 dark:bg-white/5 px-4 py-2 text-sm font-semibold text-slate-700 dark:text-slate-200 transition-colors hover:bg-slate-100 dark:hover:bg-white/10"
          >
            Logout
          </button>
        </div>
      </div>
    </header>
  );
}
