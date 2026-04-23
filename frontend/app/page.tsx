"use client";

import { useState, useCallback } from "react";
import { BookMarked } from "lucide-react";
import { UploadZone } from "@/components/UploadZone";
import { ConversionDashboard } from "@/components/ConversionDashboard";
import { PreviewPane } from "@/components/PreviewPane";
import type { ConvertResponse } from "@/lib/api";

export default function HomePage() {
  const [jobs, setJobs] = useState<ConvertResponse[]>([]);
  const [previewJobId, setPreviewJobId] = useState<string | null>(null);

  const handleJobCreated = useCallback((job: ConvertResponse) => {
    setJobs((prev) => [job, ...prev]);
  }, []);

  const handleRemove = useCallback((jobId: string) => {
    setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    if (previewJobId === jobId) setPreviewJobId(null);
  }, [previewJobId]);

  return (
    <>
      {/* Header */}
      <header className="border-b bg-white shadow-sm">
        <div className="mx-auto max-w-4xl px-6 py-4 flex items-center gap-3">
          <BookMarked className="h-6 w-6 text-blue-600" />
          <div>
            <h1 className="text-lg font-bold leading-tight text-gray-900">
              EPUB → Markdown
            </h1>
            <p className="text-xs text-gray-500">
              PageIndex-compatible conversion with YAML frontmatter
            </p>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="mx-auto max-w-4xl px-6 py-10 space-y-8">
        {/* Upload zone */}
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">
            Upload
          </h2>
          <UploadZone onJobCreated={handleJobCreated} />
        </section>

        {/* Conversion dashboard */}
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-gray-500">
              Conversions
            </h2>
            {jobs.length > 0 && (
              <span className="text-xs text-gray-400">{jobs.length} job{jobs.length !== 1 ? "s" : ""}</span>
            )}
          </div>
          <ConversionDashboard
            jobs={jobs}
            onPreview={setPreviewJobId}
            onRemove={handleRemove}
          />
        </section>
      </main>

      {/* Markdown preview modal */}
      {previewJobId && (
        <PreviewPane
          jobId={previewJobId}
          onClose={() => setPreviewJobId(null)}
        />
      )}
    </>
  );
}
