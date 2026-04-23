"use client";

import { useCallback, useState } from "react";
import { useDropzone, type FileRejection } from "react-dropzone";
import { UploadCloud, FileText, AlertCircle, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { uploadEpub, type ConvertResponse } from "@/lib/api";
import { toast } from "sonner";

interface Props {
  onJobCreated: (job: ConvertResponse) => void;
}

export function UploadZone({ onJobCreated }: Props) {
  const [uploading, setUploading] = useState(false);
  const [dragError, setDragError] = useState<string | null>(null);

  const onDrop = useCallback(
    async (acceptedFiles: File[], rejectedFiles: FileRejection[]) => {
      setDragError(null);

      if (rejectedFiles.length > 0) {
        const msg = rejectedFiles[0].errors[0]?.message ?? "Invalid file";
        setDragError(msg);
        toast.error(`Upload rejected: ${msg}`);
        return;
      }

      const file = acceptedFiles[0];
      if (!file) return;

      setUploading(true);
      try {
        const job = await uploadEpub(file);
        onJobCreated(job);
        toast.success(`"${file.name}" queued for conversion`);
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : "Upload failed";
        setDragError(message);
        toast.error(message);
      } finally {
        setUploading(false);
      }
    },
    [onJobCreated],
  );

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: { "application/epub+zip": [".epub"] },
    maxFiles: 1,
    maxSize: 100 * 1024 * 1024, // 100 MB
    disabled: uploading,
  });

  const borderColor = isDragReject || dragError
    ? "border-red-400 bg-red-50"
    : isDragActive
    ? "border-blue-400 bg-blue-50"
    : "border-gray-300 bg-gray-50 hover:border-blue-400 hover:bg-blue-50";

  return (
    <div
      {...getRootProps()}
      className={cn(
        "relative flex flex-col items-center justify-center rounded-2xl border-2 border-dashed",
        "cursor-pointer transition-all duration-200 select-none p-12",
        borderColor,
        uploading && "opacity-60 cursor-not-allowed",
      )}
    >
      <input {...getInputProps()} />

      {uploading ? (
        <>
          <Loader2 className="h-12 w-12 text-blue-500 animate-spin mb-4" />
          <p className="text-sm font-medium text-blue-700">Uploading…</p>
        </>
      ) : isDragReject || dragError ? (
        <>
          <AlertCircle className="h-12 w-12 text-red-400 mb-4" />
          <p className="text-sm font-medium text-red-600">
            {dragError ?? "Only .epub files are accepted"}
          </p>
        </>
      ) : isDragActive ? (
        <>
          <UploadCloud className="h-12 w-12 text-blue-500 mb-4 animate-bounce" />
          <p className="text-sm font-medium text-blue-700">Drop to upload</p>
        </>
      ) : (
        <>
          <FileText className="h-12 w-12 text-gray-400 mb-4" />
          <p className="text-base font-semibold text-gray-700">
            Drop your EPUB here
          </p>
          <p className="text-sm text-gray-500 mt-1">
            or <span className="text-blue-600 underline underline-offset-2">browse</span> to select a file
          </p>
          <p className="text-xs text-gray-400 mt-3">.epub · max 100 MB</p>
        </>
      )}
    </div>
  );
}
