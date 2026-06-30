"use client";

import { useState, useRef, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";

export default function CreateDeck() {
  const [prompt, setPrompt] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const [slideCount, setSlideCount] = useState(10);
  const [generating, setGenerating] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const [details, setDetails] = useState({
    company: "",
    website: "",
    stage: "",
    raising: "",
  });

  const hasContent = prompt.length >= 20 || files.length > 0;

  const handleFiles = useCallback((newFiles: FileList | null) => {
    if (!newFiles) return;
    const accepted = Array.from(newFiles).filter(f => 
      f.type === "application/pdf" || 
      f.name.endsWith(".pptx") || 
      f.name.endsWith(".ppt") ||
      f.name.endsWith(".docx")
    );
    setFiles(prev => [...prev, ...accepted].slice(0, 3));
  }, []);

  const removeFile = (idx: number) => {
    setFiles(prev => prev.filter((_, i) => i !== idx));
  };

  return (
    <div
      className="min-h-screen flex flex-col items-center justify-center p-6 relative overflow-hidden"
      onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
      onDragLeave={(e) => { if (e.currentTarget === e.target) setDragOver(false); }}
      onDrop={(e) => { e.preventDefault(); setDragOver(false); handleFiles(e.dataTransfer.files); }}
    >
      {/* Full-page drop zone indicator */}
      <AnimatePresence>
        {dragOver && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-canvas/80 backdrop-blur-sm flex items-center justify-center"
          >
            <div className="border-2 border-dashed border-accent/50 rounded-2xl p-20 text-center">
              <p className="text-heading-2 text-accent">Drop your deck here</p>
              <p className="text-body text-text-muted mt-2">PPTX, PDF, or DOCX</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Ambient light */}
      <div className="fixed inset-0 pointer-events-none" aria-hidden="true">
        <div className="absolute top-[20%] left-[20%] w-[600px] h-[600px] rounded-full bg-accent/[0.02] blur-[150px]" />
        <div className="absolute bottom-[10%] right-[20%] w-[500px] h-[500px] rounded-full bg-violet-500/[0.015] blur-[130px]" />
      </div>

      <div className="relative z-10 w-full max-w-[680px]">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          className="mb-8"
        >
          <h1 className="text-[2rem] font-semibold text-text-primary tracking-tight leading-tight">
            Create your deck
          </h1>
          <p className="mt-2 text-body text-text-muted">
            Describe what you&apos;re building. Attach existing materials if you have them.
          </p>
        </motion.div>

        {/* Main composer */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="rounded-2xl bg-surface border border-border-subtle overflow-hidden focus-within:border-accent/20 transition-colors duration-300"
        >
          {/* Text input */}
          <textarea
            ref={textareaRef}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Tell us about your company — what you do, who it's for, what stage you're at, any traction or metrics you have..."
            rows={5}
            className="w-full px-5 pt-5 pb-3 bg-transparent text-text-primary text-body placeholder:text-text-muted/40 resize-none focus:outline-none leading-relaxed"
          />

          {/* Attached files */}
          <AnimatePresence>
            {files.length > 0 && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="px-5 pb-2 overflow-hidden"
              >
                <div className="flex flex-wrap gap-2">
                  {files.map((file, idx) => (
                    <div
                      key={`${file.name}-${idx}`}
                      className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-raised border border-border-subtle text-body-sm"
                    >
                      <svg className="w-3.5 h-3.5 text-accent" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                        <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
                      </svg>
                      <span className="text-text-secondary truncate max-w-[160px]">{file.name}</span>
                      <button
                        onClick={() => removeFile(idx)}
                        className="text-text-muted hover:text-text-primary transition-colors ml-1"
                      >
                        <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                        </svg>
                      </button>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Bottom toolbar */}
          <div className="px-4 py-3 border-t border-border-subtle flex items-center justify-between">
            <div className="flex items-center gap-1">
              {/* Attach file */}
              <button
                onClick={() => fileRef.current?.click()}
                className="p-2 rounded-lg text-text-muted hover:text-text-secondary hover:bg-surface-raised transition-all duration-200"
                title="Attach existing deck (PPTX, PDF)"
              >
                <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M18.375 12.739l-7.693 7.693a4.5 4.5 0 01-6.364-6.364l10.94-10.94A3 3 0 1119.5 7.372L8.552 18.32m.009-.01l-.01.01m5.699-9.941l-7.81 7.81a1.5 1.5 0 002.112 2.13" />
                </svg>
              </button>
              <input ref={fileRef} type="file" accept=".pptx,.pdf,.ppt,.docx" multiple className="hidden" onChange={(e) => handleFiles(e.target.files)} />

              {/* Toggle details panel */}
              <button
                onClick={() => setShowDetails(!showDetails)}
                className={`p-2 rounded-lg transition-all duration-200 ${
                  showDetails ? "text-accent bg-accent/10" : "text-text-muted hover:text-text-secondary hover:bg-surface-raised"
                }`}
                title="Add company details"
              >
                <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M10.5 6h9.75M10.5 6a1.5 1.5 0 11-3 0m3 0a1.5 1.5 0 10-3 0M3.75 6H7.5m3 12h9.75m-9.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-3.75 0H7.5m9-6h3.75m-3.75 0a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m-9.75 0h9.75" />
                </svg>
              </button>

              {/* Slide count */}
              <div className="ml-2 flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-surface-raised border border-border-subtle">
                <span className="text-caption text-text-muted">Slides</span>
                <select
                  value={slideCount}
                  onChange={(e) => setSlideCount(Number(e.target.value))}
                  className="bg-transparent text-body-sm text-text-secondary font-medium appearance-none cursor-pointer focus:outline-none"
                >
                  {[6, 8, 10, 12, 15].map(n => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Generate */}
            <button
              disabled={!hasContent || generating}
              onClick={() => setGenerating(true)}
              className="px-4 py-1.5 rounded-lg bg-text-primary text-text-inverse text-body-sm font-medium disabled:opacity-15 disabled:cursor-not-allowed hover:shadow-glow-sm transition-all duration-200"
            >
              {generating ? (
                <span className="flex items-center gap-2">
                  <svg className="w-3.5 h-3.5 animate-spin" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  Building...
                </span>
              ) : "Generate →"}
            </button>
          </div>
        </motion.div>

        {/* Expandable details panel */}
        <AnimatePresence>
          {showDetails && (
            <motion.div
              initial={{ height: 0, opacity: 0, marginTop: 0 }}
              animate={{ height: "auto", opacity: 1, marginTop: 12 }}
              exit={{ height: 0, opacity: 0, marginTop: 0 }}
              transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
              className="overflow-hidden"
            >
              <div className="rounded-xl bg-surface border border-border-subtle p-4">
                <p className="text-caption text-text-muted uppercase tracking-[0.1em] mb-3">
                  Optional — helps us be more specific
                </p>
                <div className="grid grid-cols-2 gap-3">
                  {[
                    { key: "company", placeholder: "Company name" },
                    { key: "website", placeholder: "Website URL" },
                    { key: "stage", placeholder: "Stage (Seed, Series A...)" },
                    { key: "raising", placeholder: "Raising amount" },
                  ].map((field) => (
                    <input
                      key={field.key}
                      type="text"
                      value={details[field.key as keyof typeof details]}
                      onChange={(e) => setDetails(prev => ({ ...prev, [field.key]: e.target.value }))}
                      placeholder={field.placeholder}
                      className="px-3 py-2 rounded-lg bg-surface-raised border border-border-subtle text-text-primary text-body-sm placeholder:text-text-muted/40 focus:outline-none focus:border-accent/25 transition-colors duration-200"
                    />
                  ))}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Subtle hint */}
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4, duration: 0.6 }}
          className="mt-5 text-center text-caption text-text-muted/40"
        >
          Drop files anywhere · Attach existing decks · Include metrics for better output
        </motion.p>
      </div>
    </div>
  );
}
