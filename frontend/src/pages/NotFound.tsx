
import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="panel flex min-h-96 flex-col items-center justify-center p-8 text-center">
      <span className="text-7xl font-semibold text-teal-400">
        404
      </span>

      <h1 className="mt-4 text-2xl font-semibold">
        Page not found
      </h1>

      <p className="mt-2 text-sm text-slate-400">
        This workspace route does not exist.
      </p>

      <Link
        to="/"
        className="mt-6 rounded-lg bg-teal-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-teal-300"
      >
        Return to overview
      </Link>
    </div>
  );
}
