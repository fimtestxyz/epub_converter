"use client";

import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  Download,
  Eye,
  Trash2,
  FileText,
  ImageIcon,
  Clock,
} from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import { cn, formatDate } from "@/lib/utils";
import { fetchStatus, deleteJob, downloadUrl, type StatusResponse, type ConvertResponse } from "@/lib/api";
import { toast } from "sonner";

interface JobRowProps {
  jobId: string;
  initialFilename: string;
  onPreview: (jobId: string) => void;
  onRemove: (jobId: string) => void;
}

function JobRow({ jobId, initialFilename, onPreview, onRemove }: JobRowProps) {
  const queryClient = useQueryClient();

  const { data: job } = useQuery<StatusResponse>({
    queryKey: ["job", jobId],
    queryFn: () => fetchStatus(jobId),
    // Poll every 2 s while pending/processing, stop when done/failed
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "done" || status === "failed" ? false : 2000;
    },
  });

  // Show toast on terminal state change
  useEffect(() => {
    if (job?.status === "done") toast.success(`"${job.title ?? initialFilename}" conversion complete`);
    if (job?.status === "failed") toast.error(`Conversion failed: ${job.message}`);
  }, [job?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleDelete = async () => {
    try {
      await deleteJob(jobId);
      queryClient.removeQueries({ queryKey: ["job", jobId] });
      onRemove(jobId);
      toast.success("Job removed");
    } catch {
      toast.error("Failed to remove job");
    }
  };

  const isDone = job?.status === "done";
  const isFailed = job?.status === "failed";
  const isActive = !isDone && !isFailed;

  return (
    <div className={cn(
      "rounded-xl border bg-white p-4 shadow-sm transition-all",
      isFailed && "border-red-200 bg-red-50/40",
      isDone && "border-green-200",
    )}>
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <BookOpen className={cn("h-5 w-5 shrink-0", isDone ? "text-green-600" : "text-gray-400")} />
          <div className="min-w-0">
            <p className="truncate font-medium text-gray-900 text-sm">
              {job?.title ?? initialFilename}
            </p>
            {job?.author && (
              <p className="text-xs text-gray-500 truncate">{job.author}</p>
            )}
          </div>
        </div>
        <StatusBadge status={job?.status ?? "pending"} />
      </div>

      {/* Progress bar */}
      {isActive && (
        <div className="mt-3">
          <div className="h-1.5 w-full rounded-full bg-gray-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-blue-500 transition-all duration-500"
              style={{ width: `${job?.progress ?? 0}%` }}
            />
          </div>
          <p className="mt-1 text-xs text-gray-500">{job?.message ?? "Queued…"}</p>
        </div>
      )}

      {/* Metadata chips */}
      {isDone && (
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-gray-500">
          {job?.chapter_count != null && (
            <span className="flex items-center gap-1">
              <FileText className="h-3.5 w-3.5" />
              {job.chapter_count} chapters
            </span>
          )}
          {job?.image_count != null && (
            <span className="flex items-center gap-1">
              <ImageIcon className="h-3.5 w-3.5" />
              {job.image_count} images
            </span>
          )}
          {job?.updated_at && (
            <span className="flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              {formatDate(job.updated_at)}
            </span>
          )}
        </div>
      )}

      {/* Failed message */}
      {isFailed && (
        <p className="mt-2 text-xs text-red-600">{job?.message}</p>
      )}

      {/* Actions */}
      <div className="mt-3 flex items-center gap-2">
        {isDone && (
          <>
            <a
              href={downloadUrl(jobId)}
              download
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
            >
              <Download className="h-3.5 w-3.5" />
              Download .md
            </a>
            <button
              onClick={() => onPreview(jobId)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50 transition-colors"
            >
              <Eye className="h-3.5 w-3.5" />
              Preview
            </button>
          </>
        )}
        <button
          onClick={handleDelete}
          className="ml-auto inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-gray-400 hover:text-red-600 hover:bg-red-50 transition-colors"
          title="Remove job"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------

interface Props {
  jobs: ConvertResponse[];
  onPreview: (jobId: string) => void;
  onRemove: (jobId: string) => void;
}

export function ConversionDashboard({ jobs, onPreview, onRemove }: Props) {
  if (jobs.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-gray-200 py-14 text-center text-gray-400">
        <BookOpen className="h-8 w-8 mb-3 opacity-40" />
        <p className="text-sm">No conversions yet — upload an EPUB above</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {jobs.map((job) => (
        <JobRow
          key={job.job_id}
          jobId={job.job_id}
          initialFilename={job.filename}
          onPreview={onPreview}
          onRemove={onRemove}
        />
      ))}
    </div>
  );
}
