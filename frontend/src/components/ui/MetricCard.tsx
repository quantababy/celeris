
import type { LucideIcon } from "lucide-react";

interface Props {
  title: string;
  value: string | number;
  description?: string;
  icon: LucideIcon;
}

export default function MetricCard({
  title,
  value,
  description,
  icon: Icon,
}: Props) {
  return (
    <article className="panel p-5 transition-colors hover:border-slate-600">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm text-slate-400">
          {title}
        </span>

        <div className="rounded-xl bg-teal-400/10 p-2.5">
          <Icon size={19} className="text-teal-400" />
        </div>
      </div>

      <div className="mt-4 text-3xl font-semibold tracking-tight text-white">
        {value}
      </div>

      {description && (
        <p className="mt-2 text-xs leading-relaxed text-slate-500">
          {description}
        </p>
      )}
    </article>
  );
}
