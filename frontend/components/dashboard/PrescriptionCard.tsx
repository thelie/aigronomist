"use client";

import type { Prescription } from "@/lib/api";

interface Props {
  prescription: Prescription | null;
  onGenerate?: () => void;
  generating?: boolean;
}

export default function PrescriptionCard({ prescription, onGenerate, generating }: Props) {
  if (!prescription) {
    return (
      <div
        data-testid="prescription-card-empty"
        className="rounded-lg border bg-white p-4"
      >
        <p className="text-sm text-gray-400 mb-3">
          No prescription generated yet. Click below to generate one using AI.
        </p>
        <button
          data-testid="generate-prescription-btn"
          onClick={onGenerate}
          disabled={generating}
          className="rounded bg-green-600 px-4 py-2 text-sm text-white hover:bg-green-700 disabled:opacity-50"
        >
          {generating ? "Generating…" : "Generate Prescription"}
        </button>
      </div>
    );
  }

  return (
    <div data-testid="prescription-card" className="rounded-lg border bg-white p-4">
      <div className="flex items-center justify-between mb-3">
        <p className="text-xs text-gray-500">
          AI Prescription · {new Date(prescription.created_at).toLocaleDateString()}
        </p>
        <button
          data-testid="regenerate-prescription-btn"
          onClick={onGenerate}
          disabled={generating}
          className="text-xs text-green-600 hover:underline disabled:opacity-50"
        >
          {generating ? "Generating…" : "Regenerate"}
        </button>
      </div>
      <div
        data-testid="prescription-content"
        className="prose prose-sm max-w-none text-gray-700 overflow-auto max-h-64"
      >
        {/* Render markdown as plain text — real implementation would use a markdown renderer */}
        <pre className="whitespace-pre-wrap font-sans text-sm">{prescription.content_md}</pre>
      </div>
    </div>
  );
}
