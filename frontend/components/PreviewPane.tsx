"use client";

import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { X, Download, Loader2, AlertTriangle } from "lucide-react";
import { fetchMarkdownPreview, downloadUrl } from "@/lib/api";
import { cn } from "@/lib/utils";

interface Props {
  jobId: string;
  onClose: () => void;
}

export function PreviewPane({ jobId, onClose }: Props) {
  const overlayRef = useRef<HTMLDivElement>(null);

  const { data: markdown, isLoading, error } = useQuery<string>({
    queryKey: ["preview", jobId],
    queryFn: () => fetchMarkdownPreview(jobId),
    staleTime: Infinity,      // don't re-fetch once loaded
    retry: 1,
  });

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);

  // Close on backdrop click
  const handleBackdrop = (e: React.MouseEvent) => {
    if (e.target === overlayRef.current) onClose();
  };

  return (
    <div
      ref={overlayRef}
      onClick={handleBackdrop}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
    >
      <div className={cn(
        "relative flex flex-col w-full max-w-4xl h-[90vh]",
        "rounded-2xl bg-white shadow-2xl overflow-hidden",
      )}>
        {/* Toolbar */}
        <div className="flex items-center justify-between border-b px-5 py-3 shrink-0">
          <h2 className="text-sm font-semibold text-gray-800">Markdown Preview</h2>
          <div className="flex items-center gap-2">
            <a
              href={downloadUrl(jobId)}
              download
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
            >
              <Download className="h-3.5 w-3.5" />
              Download .md
            </a>
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-700 transition-colors"
              title="Close preview"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto px-8 py-6">
          {isLoading && (
            <div className="flex flex-col items-center justify-center h-full gap-3 text-gray-400">
              <Loader2 className="h-8 w-8 animate-spin" />
              <p className="text-sm">Loading preview…</p>
            </div>
          )}

          {error && (
            <div className="flex flex-col items-center justify-center h-full gap-3 text-red-500">
              <AlertTriangle className="h-8 w-8" />
              <p className="text-sm">Failed to load preview</p>
              <p className="text-xs text-gray-400">
                {error instanceof Error ? error.message : "Unknown error"}
              </p>
            </div>
          )}

          {markdown && (
            <article className="prose prose-sm prose-gray max-w-none">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {markdown}
              </ReactMarkdown>
            </article>
          )}
        </div>
      </div>
    </div>
  );
}
