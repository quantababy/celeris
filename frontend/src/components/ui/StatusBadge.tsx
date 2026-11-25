
type Status = "success" | "warning" | "error" | "neutral";

interface Props {
  status: Status;
  label: string;
}

const variants: Record<Status, string> = {
  success: "bg-emerald-500/10 text-emerald-400",
  warning: "bg-amber-500/10 text-amber-400",
  error: "bg-red-500/10 text-red-400",
  neutral: "bg-slate-500/10 text-slate-400",
};

const dots: Record<Status, string> = {
  success: "bg-emerald-400",
  warning: "bg-amber-400",
  error: "bg-red-400",
  neutral: "bg-slate-400",
};

export default function StatusBadge({
  status,
  label,
}: Props) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full
        px-3 py-1.5 text-xs font-medium ${variants[status]}`}
    >
      <span className={`h-2 w-2 rounded-full ${dots[status]}`} />
      {label}
    </span>
  );
}
