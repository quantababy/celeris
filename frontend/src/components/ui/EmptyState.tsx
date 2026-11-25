
import { Database } from "lucide-react";

interface Props {
  title?: string;
  description?: string;
}

export default function EmptyState({
  title = "Awaiting analytical data",
  description = "Results will appear after the required pipeline stage has completed.",
}: Props) {
  return (
    <div className="flex min-h-[300px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/60 p-8 text-center">
      <div className="rounded-2xl bg-slate-800/70 p-5">
        <Database size={30} className="text-slate-500" />
      </div>

      <h3 className="mt-5 text-base font-semibold text-slate-200">
        {title}
      </h3>

      <p className="mt-2 max-w-sm text-sm leading-relaxed text-slate-500">
        {description}
      </p>
    </div>
  );
}
