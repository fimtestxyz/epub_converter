import { cn } from "@/lib/utils";
import type { JobStatus } from "@/lib/api";

const CONFIG: Record<JobStatus, { label: string; classes: string }> = {
  pending:    { label: "Pending",    classes: "bg-yellow-100 text-yellow-800 border-yellow-200" },
  processing: { label: "Processing", classes: "bg-blue-100   text-blue-800   border-blue-200 animate-pulse" },
  done:       { label: "Done",       classes: "bg-green-100  text-green-800  border-green-200" },
  failed:     { label: "Failed",     classes: "bg-red-100    text-red-800    border-red-200" },
};

export function StatusBadge({ status }: { status: JobStatus }) {
  const { label, classes } = CONFIG[status] ?? CONFIG.pending;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold",
        classes,
      )}
    >
      {label}
    </span>
  );
}
